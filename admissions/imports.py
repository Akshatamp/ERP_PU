"""
Excel bulk-import endpoints for Admission Applications.

GET  /api/admissions/applications/import/template/  -> downloadable .xlsx template
POST /api/admissions/applications/import/           -> validate (?preview=true) or import applications
"""

from django.db import transaction

from accounts.permissions import IsSuperAdminOrAdminStaff
from academic.models import CourseSubject, Program
from admissions.models import AdmissionCycle
from admissions.serializers import AdmissionApplicationCreateSerializer
from institution.models import get_current_institution
from utils.imports import BaseExcelImportView
from utils.xlsx import XLSXTemplateField, parse_date

APPLICATION_TEMPLATE_FIELDS = [
    XLSXTemplateField("Cycle Name", "cycle_name", required=True),
    XLSXTemplateField("First Name", "first_name", required=True),
    XLSXTemplateField("Middle Name", "middle_name"),
    XLSXTemplateField("Last Name", "last_name", required=True),
    XLSXTemplateField("Email", "email", required=True),
    XLSXTemplateField("Phone", "phone", required=True),
    XLSXTemplateField("Date of Birth", "date_of_birth", required=True, example="2005-06-15"),
    XLSXTemplateField("Gender", "gender", required=True, choices=["male", "female", "other"]),
    XLSXTemplateField("Category", "category", required=True,
                      choices=["general", "obc", "sc", "st", "ews", "other"]),
    XLSXTemplateField("Program Code", "program_preference_1", required=True),
    XLSXTemplateField("Elective Subject Code", "elective_subject_code", required=True),
    XLSXTemplateField("Previous School", "previous_school"),
    XLSXTemplateField("Previous Board", "previous_board", choices=["state", "cbse", "icse", "other"]),
    XLSXTemplateField("Previous Qualification", "previous_qualification"),
    XLSXTemplateField("Previous Percentage", "previous_percentage"),
    XLSXTemplateField("Remarks", "remarks"),
]

TEMPLATE_NOTE = ("Fill one admission application per row. Required columns: Cycle Name, First Name, "
                 "Last Name, Email, Phone, Date of Birth, Gender, Category, Program Code, "
                 "Elective Subject Code. Applications can only be added to active or upcoming cycles.")


class AdmissionApplicationImportView(BaseExcelImportView):
    permission_classes = [IsSuperAdminOrAdminStaff]
    template_fields = APPLICATION_TEMPLATE_FIELDS
    template_filename = "admission_applications_import_template.xlsx"
    template_sheet_title = "Admission Applications Import"
    template_note = TEMPLATE_NOTE 

    def process_rows(self, rows, report, request, save):
        seen_emails = set()
        institution = get_current_institution() or getattr(request.user, 'institution', None)

        for row in rows:
            row_no = row.pop('_row')
            payload, errors = self.build_payload(row)

            email = row.get('email')
            if email:
                norm_email = str(email).strip().lower()
                if norm_email in seen_emails:
                    errors.append(f"Duplicate email '{email}' within the file")
                seen_emails.add(norm_email)

            if errors:
                report.add_error(row_no, '; '.join(errors))
                continue

            # Mark request as import to skip duplicate validation
            request.is_import = True
            serializer = AdmissionApplicationCreateSerializer(
                data=payload,
                context={'request': request},
            )
            if not serializer.is_valid():
                report.add_error(row_no, self.flatten_serializer_errors(serializer.errors))
                continue

            if save:
                try:
                    with transaction.atomic():
                        serializer.save(institution=institution)
                except Exception as exc:
                    report.add_error(row_no, str(exc))
                    continue
            report.add_ok(row_no, created=True)

    def build_payload(self, row):
        errors = []
        for field in self.template_fields:
            message = field.validate(row.get(field.key))
            if message:
                errors.append(message)

        cycle_name = row.get('cycle_name')
        cycle = None
        if cycle_name:
            cycles = AdmissionCycle.objects.filter(name=str(cycle_name).strip())
            count = cycles.count()
            if count == 0:
                errors.append(f"Admission cycle '{cycle_name}' not found")
            elif count > 1:
                errors.append(f"Multiple admission cycles named '{cycle_name}' found. Use a unique cycle name.")
            else:
                cycle = cycles.first()

        program_1 = None
        prog1_code = row.get('program_preference_1')
        if prog1_code:
            program_1 = Program.objects.filter(code=str(prog1_code).strip()).first()
            if not program_1:
                errors.append(f"Program '{prog1_code}' not found")

        program_2 = None
        prog2_code = row.get('program_preference_2')
        if prog2_code:
            program_2 = Program.objects.filter(code=str(prog2_code).strip()).first()
            if not program_2:
                errors.append(f"Program '{prog2_code}' not found")

        elective = None
        elective_code = row.get('elective_subject_code')
        if elective_code:
            elective = CourseSubject.objects.filter(
                subject__code=str(elective_code).strip(),
                is_elective=True,
            ).select_related('subject').first()
            if not elective:
                errors.append(f"Elective subject '{elective_code}' not found or is not an elective")

        date_of_birth = None
        try:
            date_of_birth = parse_date(row.get('date_of_birth'), 'Date of Birth')
        except ValueError as exc:
            errors.append(str(exc))

        previous_percentage = None
        percentage_text = row.get('previous_percentage')
        if percentage_text:
            try:
                previous_percentage = float(str(percentage_text).strip())
            except ValueError:
                errors.append("Previous Percentage must be a number")

        if errors:
            return None, errors

        payload = {
            'admission_cycle': cycle.id,
            'first_name': str(row.get('first_name')).strip(),
            'last_name': str(row.get('last_name')).strip(),
            'email': str(row.get('email')).strip(),
            'phone': str(row.get('phone')).strip(),
            'date_of_birth': date_of_birth,
            'gender': str(row.get('gender')).strip().lower(),
            'category': str(row.get('category')).strip().lower(),
            'program_preference_1': program_1.id,
            'chosen_elective_subjects': [elective.id] if elective else [],
        }

        middle_name = row.get('middle_name')
        if middle_name:
            payload['middle_name'] = str(middle_name).strip()
        if program_2:
            payload['program_preference_2'] = program_2.id
        previous_school = row.get('previous_school')
        if previous_school:
            payload['previous_school'] = str(previous_school).strip()
        previous_board = row.get('previous_board')
        if previous_board:
            payload['previous_board'] = str(previous_board).strip().lower()
        previous_qualification = row.get('previous_qualification')
        if previous_qualification:
            payload['previous_qualification'] = str(previous_qualification).strip()
        if previous_percentage is not None:
            payload['previous_percentage'] = previous_percentage
        remarks = row.get('remarks')
        if remarks:
            payload['remarks'] = str(remarks).strip()

        return payload, []
