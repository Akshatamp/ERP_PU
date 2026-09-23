"""
Excel bulk-import endpoints for Students.

GET  /api/student/students/import/template/  -> downloadable .xlsx template
POST /api/student/students/import/           -> validate (?preview=true) or import students
"""

from django.db import transaction

from accounts.permissions import IsSuperAdminOrAdminStaff
from academic.models import AcademicYear, CourseSubject, CourseYear, Department, Program, Section, normalize_year_label
from student.models import Student
from student.serializers import StudentCreateSerializer
from student.services import EnrollmentService, register_student_subjects
from utils.imports import BaseExcelImportView
from utils.xlsx import XLSXTemplateField, parse_date

STUDENT_TEMPLATE_FIELDS = [
    XLSXTemplateField("First Name", "first_name", required=True),
    XLSXTemplateField("Last Name", "last_name", required=True),
    XLSXTemplateField("Email", "email", required=True),
    XLSXTemplateField("Student ID", "student_id"),
    XLSXTemplateField("Roll Number", "roll_number"),
    XLSXTemplateField("Department Code", "department_code", required=True),
    XLSXTemplateField("Program Code", "program_code", required=True),
    XLSXTemplateField("Academic Year", "academic_year", required=True, example="2025-2026"),
    XLSXTemplateField("Year Number", "year_number", required=True, choices=[1, 2], example="1"),
    XLSXTemplateField("Section Name", "section_name", example="A"),
    XLSXTemplateField("Elective Subject Code", "elective_subject_code", required=True, example="KAN"),
    XLSXTemplateField("Date of Birth", "date_of_birth", required=True, example="2005-06-15"),
    XLSXTemplateField("Gender", "gender", required=True, choices=["male", "female", "other"]),
    XLSXTemplateField("Admission Type", "admission_type", choices=["regular", "management", "migration"]),
    XLSXTemplateField("Admission Date", "admission_date", example="2025-08-01"),
    XLSXTemplateField("Category", "category", choices=["general", "obc", "sc", "st", "ews", "other"]),
    XLSXTemplateField("Nationality", "nationality"),
    XLSXTemplateField("Religion", "religion"),
    XLSXTemplateField("Blood Group", "blood_group"),
    XLSXTemplateField("Phone", "phone"),
    XLSXTemplateField("Address", "address"),
    XLSXTemplateField("Permanent Address", "permanent_address"),
    XLSXTemplateField("Emergency Contact Name", "emergency_contact_name"),
    XLSXTemplateField("Emergency Contact Phone", "emergency_contact_phone"),
    XLSXTemplateField("Father Name", "father_name"),
    XLSXTemplateField("Mother Name", "mother_name"),
    XLSXTemplateField("Father Phone", "father_phone"),
    XLSXTemplateField("Mother Phone", "mother_phone"),
    XLSXTemplateField("Father Email", "father_email"),
]

TEMPLATE_NOTE = ("Fill one student per row. Required columns: First Name, Last Name, Email, "
                 "Department Code, Program Code, Academic Year, Year Number, Elective Subject Code, "
                 "Date of Birth, Gender.")


class StudentImportView(BaseExcelImportView):
    permission_classes = [IsSuperAdminOrAdminStaff]
    template_fields = STUDENT_TEMPLATE_FIELDS
    template_filename = "students_import_template.xlsx"
    template_sheet_title = "Students Import"
    template_note = TEMPLATE_NOTE

    def process_rows(self, rows, report, request, save):
        seen_emails = set()
        seen_student_ids = set()

        for row in rows:
            row_no = row.pop('_row')
            payload, errors, lookups = self.build_payload(row)

            email = row.get('email')
            if email:
                norm_email = str(email).strip().lower()
                if norm_email in seen_emails:
                    errors.append(f"Duplicate email '{email}' within the file")
                seen_emails.add(norm_email)

            student_id = row.get('student_id')
            if student_id:
                norm_id = str(student_id).strip()
                if norm_id in seen_student_ids:
                    errors.append(f"Duplicate Student ID '{student_id}' within the file")
                seen_student_ids.add(norm_id)

            if errors:
                report.add_error(row_no, '; '.join(errors))
                continue

            if save:
                if not student_id:
                    payload['student_id'] = EnrollmentService().generate_student_id(
                        lookups['program'], lookups['academic_year']
                    )

            serializer = StudentCreateSerializer(data=payload)
            if not serializer.is_valid():
                report.add_error(row_no, self.flatten_serializer_errors(serializer.errors))
                continue

            if save:
                try:
                    with transaction.atomic():
                        student = serializer.save(created_by=request.user)
                        register_student_subjects(student, elective_course_subject=lookups.get('elective'))
                except Exception as exc:
                    report.add_error(row_no, str(exc))
                    continue
            report.add_ok(row_no, created=True)

    def build_payload(self, row):
        """Validate and resolve a spreadsheet row into a StudentCreateSerializer payload."""
        errors = []
        for field in self.template_fields:
            message = field.validate(row.get(field.key))
            if message:
                errors.append(message)

        dept_code = row.get('department_code')
        prog_code = row.get('program_code')
        year_text = row.get('academic_year')
        year_number = None
        section_name = row.get('section_name')

        department = None
        if dept_code:
            department = Department.objects.filter(code=str(dept_code).strip()).first()
            if not department:
                errors.append(f"Department '{dept_code}' not found")

        program = None
        if prog_code:
            programs = Program.objects.all()
            if department:
                programs = programs.filter(department=department)
            program = programs.filter(code=str(prog_code).strip()).first()
            if not program:
                errors.append(f"Program '{prog_code}' not found")

        academic_year = None
        if year_text:
            academic_year = AcademicYear.objects.filter(
                year=normalize_year_label(str(year_text).strip())
            ).first()
            if not academic_year:
                errors.append(f"Academic Year '{year_text}' not found")

        course_year = None
        if year_text and year_number is None:
            try:
                year_number = int(str(row.get('year_number')).strip())
            except (ValueError, TypeError):
                errors.append("Year Number must be a number")
            if year_number is not None:
                if program:
                    cy_qs = CourseYear.objects.filter(program=program, year_number=year_number)
                    if academic_year:
                        cy_qs = cy_qs.filter(academic_year=academic_year)
                    course_year = cy_qs.first()
                    if not course_year:
                        errors.append(f"Year {year_number} not found for program '{prog_code}'")
                else:
                    errors.append("Year Number requires a valid Program Code")

        section = None
        if section_name:
            if course_year:
                section = Section.objects.filter(
                    course_year=course_year,
                    name=str(section_name).strip(),
                ).first()
                if not section:
                    errors.append(f"Section '{section_name}' not found for the given course year")
            else:
                errors.append("Section provided without a resolvable course year")

        elective = None
        elective_code = row.get('elective_subject_code')
        if elective_code:
            if course_year:
                elective = CourseSubject.objects.filter(
                    course_year=course_year,
                    subject__code=str(elective_code).strip(),
                    is_elective=True,
                ).first()
                if not elective:
                    errors.append(
                        f"Elective subject '{elective_code}' not found for the given course year"
                    )
            else:
                errors.append("Elective Subject Code requires a valid Program Code and Year Number")

        date_of_birth = None
        try:
            date_of_birth = parse_date(row.get('date_of_birth'), 'Date of Birth')
        except ValueError as exc:
            errors.append(str(exc))

        admission_date = None
        try:
            admission_date = parse_date(row.get('admission_date'), 'Admission Date')
        except ValueError as exc:
            errors.append(str(exc))

        if errors:
            return None, errors, {'program': program, 'academic_year': academic_year, 'elective': None}

        user_data = {
            'email': str(row.get('email')).strip(),
            'first_name': str(row.get('first_name')).strip(),
            'last_name': str(row.get('last_name')).strip(),
        }

        payload = {
            'user_data': user_data,
            'department': department.id,
            'program': program.id,
            'current_year': course_year.id,
            'academic_year': academic_year.id,
            'date_of_birth': date_of_birth,
            'gender': str(row.get('gender')).strip().lower(),
        }

        student_id = row.get('student_id')
        if student_id:
            payload['student_id'] = str(student_id).strip()
        roll_number = row.get('roll_number')
        if roll_number:
            payload['roll_number'] = str(roll_number).strip()
        if section:
            payload['current_section'] = section.id
        if admission_date:
            payload['admission_date'] = admission_date
        admission_type = row.get('admission_type')
        if admission_type:
            payload['admission_type'] = str(admission_type).strip().lower()
        category = row.get('category')
        if category:
            payload['category'] = str(category).strip().lower()
        nationality = row.get('nationality')
        payload['nationality'] = str(nationality).strip() if nationality else 'Indian'

        for key in ('religion', 'blood_group', 'phone', 'address', 'permanent_address',
                    'emergency_contact_name', 'emergency_contact_phone'):
            value = row.get(key)
            if value:
                payload[key] = str(value).strip()

        parent_info_data = {}
        for key in ('father_name', 'mother_name', 'father_phone', 'mother_phone', 'father_email'):
            value = row.get(key)
            if value:
                parent_info_data[key] = str(value).strip()
        if parent_info_data:
            payload['parent_info_data'] = parent_info_data

        return payload, [], {'program': program, 'academic_year': academic_year, 'elective': elective}
