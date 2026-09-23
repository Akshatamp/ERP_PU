"""
Excel bulk-import endpoints for Subject Masters and Course Subjects.

GET  .../import/template/ -> downloadable .xlsx template
POST .../import/          -> validate (?preview=true) or import rows from an uploaded file
"""

from django.db import IntegrityError

from accounts.permissions import IsSuperAdminOrAdminStaff, IsSuperAdminOrHODOrAdminStaff
from academic.models import CourseSubject, CourseYear, Program, SubjectMaster
from utils.imports import BaseExcelImportView
from utils.xlsx import XLSXTemplateField, parse_bool

SUBJECT_MASTER_FIELDS = [
    XLSXTemplateField("Code", "code", required=True, example="ENG"),
    XLSXTemplateField("Name", "name", required=True),
    XLSXTemplateField("Short Name", "short_name"),
    XLSXTemplateField("Description", "description"),
    XLSXTemplateField("Credit", "credit", example="1"),
    XLSXTemplateField("Subject Type", "subject_type", choices=["theory", "practical"]),
    XLSXTemplateField("Active", "is_active", choices=["yes", "no"]),
]

COURSE_SUBJECT_FIELDS = [
    XLSXTemplateField("Program Code", "program_code", required=True),
    XLSXTemplateField("Year Number", "year_number", required=True, choices=[1, 2]),
    XLSXTemplateField("Subject Code", "subject_code", required=True),
    XLSXTemplateField("Elective", "is_elective", choices=["yes", "no"]),
    XLSXTemplateField("Practical", "is_practical", choices=["yes", "no"]),
    XLSXTemplateField("Lecture Hours Per Week", "lecture_hours_per_week", example="3"),
    XLSXTemplateField("Practical Hours Per Week", "practical_hours_per_week", example="0"),
]


class SubjectMasterImportView(BaseExcelImportView):
    permission_classes = [IsSuperAdminOrHODOrAdminStaff]
    template_fields = SUBJECT_MASTER_FIELDS
    template_filename = "subject_masters_import_template.xlsx"
    template_sheet_title = "Subject Masters Import"
    template_note = ("Code and Name are required. Rows whose Code already exists are skipped.")

    def process_rows(self, rows, report, request, save):
        for row in rows:
            row_no = row.pop('_row')
            payload, errors = self.build_payload(row)
            if errors:
                report.add_error(row_no, '; '.join(errors))
                continue

            existing = SubjectMaster.objects.filter(code=payload['code']).first()
            if existing:
                if save:
                    report.add_ok(row_no, created=False)
                else:
                    report.add_ok(row_no, created=False)
                continue

            if not save:
                report.add_ok(row_no, created=True)
                continue

            try:
                SubjectMaster.objects.create(**payload)
            except IntegrityError as exc:
                report.add_error(row_no, f"Could not create subject: {exc}")
                continue
            report.add_ok(row_no, created=True)

    def build_payload(self, row):
        errors = []
        for field in self.template_fields:
            message = field.validate(row.get(field.key))
            if message:
                errors.append(message)

        code = str(row.get('code')).strip()
        payload = {
            'code': code,
            'name': str(row.get('name')).strip(),
        }
        short_name = row.get('short_name')
        if short_name:
            payload['short_name'] = str(short_name).strip()
        description = row.get('description')
        if description:
            payload['description'] = str(description).strip()

        credit = row.get('credit')
        if credit:
            try:
                payload['credit'] = int(float(str(credit).strip()))
            except (ValueError, TypeError):
                errors.append("Credit must be a number")

        subject_type = row.get('subject_type')
        if subject_type:
            payload['subject_type'] = str(subject_type).strip().lower()

        is_active = row.get('is_active')
        if is_active:
            try:
                payload['is_active'] = parse_bool(is_active, 'Active')
            except ValueError as exc:
                errors.append(str(exc))

        if errors:
            return None, errors
        return payload, []


class CourseSubjectImportView(BaseExcelImportView):
    permission_classes = [IsSuperAdminOrAdminStaff]
    template_fields = COURSE_SUBJECT_FIELDS
    template_filename = "course_subjects_import_template.xlsx"
    template_sheet_title = "Course Subjects Import"
    template_note = ("Links a subject to a program's course year. Program Code, Year Number and "
                     "Subject Code are required. Existing links are skipped.")

    def process_rows(self, rows, report, request, save):
        for row in rows:
            row_no = row.pop('_row')
            payload, errors = self.build_payload(row)
            if errors:
                report.add_error(row_no, '; '.join(errors))
                continue

            existing = CourseSubject.objects.filter(
                course_year_id=payload['course_year'],
                subject_id=payload['subject'],
            ).first()
            if existing:
                report.add_ok(row_no, created=False)
                continue

            if not save:
                report.add_ok(row_no, created=True)
                continue

            try:
                created_subject = CourseSubject.objects.create(
                    course_year_id=payload['course_year'],
                    subject_id=payload['subject'],
                    is_elective=payload['is_elective'],
                    is_practical=payload['is_practical'],
                    lecture_hours_per_week=payload['lecture_hours_per_week'],
                    practical_hours_per_week=payload['practical_hours_per_week'],
                )
                # Year 2 keeps Year 1's subject mapping - mirror imported
                # Year-1 rows to the program's Year 2
                from .services import mirror_course_subject_to_year2
                mirror_course_subject_to_year2(created_subject)
            except IntegrityError as exc:
                report.add_error(row_no, f"Could not create course subject: {exc}")
                continue
            report.add_ok(row_no, created=True)

    def build_payload(self, row):
        errors = []
        for field in self.template_fields:
            message = field.validate(row.get(field.key))
            if message:
                errors.append(message)

        prog_code = str(row.get('program_code')).strip()
        year_number = row.get('year_number')
        try:
            year_number = int(str(year_number).strip())
        except (ValueError, TypeError):
            errors.append("Year Number must be a number")

        subject_code = str(row.get('subject_code')).strip()

        program = Program.objects.filter(code=prog_code).first()
        course_year = None
        if program and year_number is not None:
            cy_qs = CourseYear.objects.filter(program=program, year_number=year_number)
            course_year = (
                cy_qs.filter(academic_year__is_current=True).first()
                or cy_qs.first()
            )
            if not course_year:
                errors.append(f"Year {year_number} not found for program '{prog_code}'")
        elif not program:
            errors.append(f"Program '{prog_code}' not found")

        subject = SubjectMaster.objects.filter(code=subject_code).first()
        if not subject:
            errors.append(f"Subject '{subject_code}' not found")

        if errors:
            return None, errors

        payload = {
            'course_year': course_year.id,
            'subject': subject.id,
            'is_elective': False,
            'is_practical': False,
            'lecture_hours_per_week': 3,
            'practical_hours_per_week': 0,
        }

        for key, label in (('is_elective', 'Elective'), ('is_practical', 'Practical')):
            value = row.get(key)
            if value:
                try:
                    payload[key] = parse_bool(value, label)
                except ValueError as exc:
                    errors.append(str(exc))

        lecture_hours = row.get('lecture_hours_per_week')
        if lecture_hours:
            try:
                payload['lecture_hours_per_week'] = int(float(str(lecture_hours).strip()))
            except (ValueError, TypeError):
                errors.append("Lecture Hours Per Week must be a number")

        practical_hours = row.get('practical_hours_per_week')
        if practical_hours:
            try:
                payload['practical_hours_per_week'] = int(float(str(practical_hours).strip()))
            except (ValueError, TypeError):
                errors.append("Practical Hours Per Week must be a number")

        if errors:
            return None, errors
        return payload, []
