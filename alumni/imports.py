"""
Excel bulk-import endpoints for Approved Alumni.

GET  /api/alumni/admin/alumni/import/template/  -> downloadable .xlsx template
POST /api/alumni/admin/alumni/import/           -> validate (?preview=true) or import alumni

The core identity columns mirror the public Alumni Registration form. Institution
is not a column: it comes from the logged-in admin account, and the downloaded
workbook is stamped with that institution so it cannot be reused for another one.
Professional and social details are added later from the alumni profile page.
"""

from django.db import transaction
from openpyxl import load_workbook
from rest_framework import serializers, status
from rest_framework.response import Response

from institution.models import get_current_institution
from utils.imports import BaseExcelImportView
from utils.xlsx import (
    XLSXTemplateField,
    generate_template_xlsx,
    parse_date,
    xlsx_response,
)

from .permissions import IsSuperAdminOrAlumniAdmin
from .serializers import AlumniApplicantRegistrationSerializer
from .services import AlumniService


ALUMNI_TEMPLATE_FIELDS = [
    XLSXTemplateField("First Name", "first_name", required=True),
    XLSXTemplateField("Last Name", "last_name", required=True),
    XLSXTemplateField("Student ID (optional)", "submitted_student_id"),
    XLSXTemplateField("Department", "department"),
    XLSXTemplateField("Program", "program"),
    XLSXTemplateField("Academic Year", "academic_year", example="2025-2026"),
    XLSXTemplateField("Email", "email", required=True),
    XLSXTemplateField(
        "Date of Birth (initial password)",
        "date_of_birth",
        required=True,
        example="05-04-2004",
    ),
    XLSXTemplateField("Phone", "phone"),
]

TEMPLATE_NOTE = (
    "Institution: {institution}. Fill one alumnus per row. Required columns: "
    "First Name, Last Name, Email, Date of Birth (initial password). Use DD-MM-YYYY "
    "for the date of birth (for example, 05-04-2004); it becomes the initial password "
    "in DDMMYYYY format (05042004). Phone must be exactly 10 digits with no +91. "
    "Academic Year is optional; enter a label such as 2025-2026 (2025-26 is accepted "
    "and normalized). When it is blank and the Student ID matches an existing student, "
    "that student's academic year is used. Imported alumni are approved and active "
    "immediately, so ask them to change their password after first login. Profile photos, "
    "company, designation, city and social links are not imported - add them later from "
    "the alumni profile page."
)


class AlumniImportView(BaseExcelImportView):
    """Bulk-create approved alumni from the Approved Alumni page."""

    permission_classes = [IsSuperAdminOrAlumniAdmin]
    template_fields = ALUMNI_TEMPLATE_FIELDS
    template_filename = "alumni_approved_import_template.xlsx"
    template_sheet_title = "Approved Alumni Import"
    template_note = TEMPLATE_NOTE

    def get(self, request, *args, **kwargs):
        institution = self.get_institution(request)
        workbook = generate_template_xlsx(
            self.template_fields,
            sheet_title=self.template_sheet_title,
            note=self.template_note.format(institution=institution.name),
        )

        # Stamp the workbook with the institution that downloaded it. The
        # institution-aware import uses this to reject a template downloaded
        # under a different institution.
        instructions = workbook.create_sheet("Instructions")
        instructions["A1"] = "Institution"
        instructions["B1"] = institution.name
        instructions["A2"] = "Institution Short Name"
        instructions["B2"] = institution.short_name
        instructions["A3"] = "Institution ID"
        instructions["B3"] = institution.id
        instructions["A4"] = "Note"
        instructions["B4"] = (
            "This template belongs to the institution above. Download a new "
            "template if you need to import for another institution."
        )
        instructions.column_dimensions["A"].width = 26
        instructions.column_dimensions["B"].width = 80

        return xlsx_response(workbook, self.template_filename)

    def post(self, request, *args, **kwargs):
        upload = request.FILES.get('file')
        if upload is not None:
            institution = self.get_institution(request)
            mismatch = self.template_institution_mismatch(upload, institution)
            if mismatch:
                return Response(
                    {'detail': mismatch},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return super().post(request, *args, **kwargs)

    @staticmethod
    def get_institution(request):
        """Resolve the institution the current admin is importing into."""
        institution = get_current_institution() or getattr(request.user, 'institution', None)
        if institution is None:
            raise serializers.ValidationError(
                'Your account is not linked to an institution. Ask an administrator '
                'to assign one before importing alumni.'
            )
        if not institution.is_active:
            raise serializers.ValidationError('Your institution is not active.')
        return institution

    @staticmethod
    def template_institution_mismatch(upload, institution):
        """Return an error message when a workbook belongs to another institution."""
        workbook = None
        message = (
            'This template was generated for another institution. Download a new '
            'template from your institution before importing.'
        )
        try:
            upload.seek(0)
            workbook = load_workbook(upload, read_only=True, data_only=True)
            if 'Instructions' not in workbook.sheetnames:
                return None

            sheet = workbook['Instructions']
            stamped_id = sheet['B3'].value
            if stamped_id not in (None, ''):
                try:
                    if int(stamped_id) != institution.id:
                        return message
                except (TypeError, ValueError):
                    stamped_short = str(sheet['B2'].value or '').strip()
                    if stamped_short and stamped_short.lower() != institution.short_name.lower():
                        return message
            return None
        except Exception:
            # Let parse_xlsx report invalid workbooks with the standard error.
            return None
        finally:
            if workbook is not None:
                workbook.close()
            upload.seek(0)

    def process_rows(self, rows, report, request, save):
        institution = self.get_institution(request)
        seen_emails = set()
        seen_student_ids = set()

        for row in rows:
            row_no = row.pop('_row')
            payload, errors = self.build_payload(row, institution)

            email = self.text(row, 'email').lower()
            if email:
                if email in seen_emails:
                    errors.append(f"Duplicate email '{email}' within the file")
                seen_emails.add(email)

            student_id = self.text(row, 'submitted_student_id')
            if student_id:
                normalized_id = student_id.lower()
                if normalized_id in seen_student_ids:
                    errors.append(
                        f"Duplicate Student ID '{student_id}' within the file"
                    )
                seen_student_ids.add(normalized_id)

            if errors:
                report.add_error(row_no, '; '.join(errors))
                continue

            serializer = AlumniApplicantRegistrationSerializer(data=payload)
            if not serializer.is_valid():
                report.add_error(
                    row_no,
                    self.flatten_serializer_errors(serializer.errors),
                )
                continue

            if save:
                try:
                    with transaction.atomic():
                        AlumniService.import_approved_alumni(
                            request,
                            serializer.validated_data,
                            institution,
                        )
                except (ValueError, serializers.ValidationError) as exc:
                    report.add_error(row_no, self.exception_message(exc))
                    continue
                except Exception as exc:
                    report.add_error(row_no, str(exc))
                    continue

            report.add_ok(row_no, created=True)

    def build_payload(self, row, institution):
        """Validate a spreadsheet row into an AlumniApplicantRegistrationSerializer payload."""
        errors = []
        for field in self.template_fields:
            message = field.validate(row.get(field.key))
            if message:
                errors.append(message)

        raw_dob = row.get('date_of_birth')
        date_of_birth = None
        try:
            date_of_birth = parse_date(raw_dob, 'Date of Birth (initial password)')
        except ValueError:
            errors.append(
                f"Date of Birth (initial password) '{raw_dob}' is not a valid date. "
                'Use DD-MM-YYYY (for example, 05-04-2004).'
            )

        if errors:
            return None, errors

        return {
            'institution': institution.id,
            'first_name': self.text(row, 'first_name'),
            'last_name': self.text(row, 'last_name'),
            'submitted_student_id': self.text(row, 'submitted_student_id'),
            'department': self.text(row, 'department'),
            'program': self.text(row, 'program'),
            'academic_year': self.text(row, 'academic_year'),
            'email': self.text(row, 'email'),
            'date_of_birth': date_of_birth.isoformat(),
            'phone': self.text(row, 'phone'),
        }, []

    @staticmethod
    def text(row, key):
        return str(row.get(key) or '').strip()

    @staticmethod
    def exception_message(exc):
        if isinstance(exc, serializers.ValidationError):
            detail = exc.detail
            if isinstance(detail, dict):
                return BaseExcelImportView.flatten_serializer_errors(detail)
            if isinstance(detail, (list, tuple)):
                return '; '.join(str(item) for item in detail)
            return str(detail)
        return str(exc)
