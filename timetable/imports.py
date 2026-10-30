"""
Excel bulk-import endpoints for Timetable Entries.

GET  /api/timetable/timetable-entries/import/template/  -> downloadable .xlsx template
POST /api/timetable/timetable-entries/import/           -> validate (?preview=true) or import entries

Rows that reference a missing active Faculty Subject Allocation are skipped with an error.

A submission may also carry a source ``image`` and/or ``pdf``. They are validated on every
request but only written on a successful commit, where they are recorded on a
TimetableImportBatch covering the sections that were created.

The workbook itself is optional for this importer: sending only an image and/or PDF stores
them against the academic year and section named in the request, which is how a circular is
published on its own. Those two fields are ignored when a workbook is also present, because
the batch then takes its section and year from the rows that were created.
"""

from django.db import transaction
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated

from accounts.models import CustomUser
from academic.models import (
    AcademicYear, CourseSubject, CourseYear, FacultySubjectAllocation, Program, Section,
    normalize_year_label,
)
from timetable.models import Classroom, Laboratory, TimeSlot, TimetableImportBatch
from timetable.serializers import (
    TimetableEntryCreateUpdateSerializer, validate_import_image, validate_import_pdf,
)
from utils.imports import BaseExcelImportView
from utils.xlsx import XLSXTemplateField, parse_bool

TIMETABLE_TEMPLATE_FIELDS = [
    XLSXTemplateField("Program Code", "program_code", required=True),
    XLSXTemplateField("Year Number", "year_number", required=True, choices=[1, 2]),
    XLSXTemplateField("Section Name", "section_name", required=True),
    XLSXTemplateField("Faculty Email", "faculty_email", required=True),
    XLSXTemplateField("Subject Code", "subject_code", required=True),
    XLSXTemplateField("Day", "day", required=True,
                      choices=["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]),
    XLSXTemplateField("Slot Number", "slot_number", required=True),
    XLSXTemplateField("Classroom", "classroom"),
    XLSXTemplateField("Laboratory", "laboratory"),
    XLSXTemplateField("Academic Year", "academic_year", required=True),
    XLSXTemplateField("Published", "is_published", choices=["yes", "no"]),
]

TEMPLATE_NOTE = ("One timetable entry per row. Required columns: Program Code, Year Number, Section "
                 "Name, Faculty Email, Subject Code, Day, Slot Number, Academic Year. Each row must "
                 "match an existing active faculty-subject allocation for that section and year; rows "
                 "without one are skipped with an error.")


def hod_department(user):
    """The department an HOD heads, or None when it cannot be determined."""
    profile = getattr(user, 'employee_profile', None)
    department = getattr(profile, 'department', None) if profile else None
    if not department:
        department = getattr(user, 'headed_department', None)
    return department


class TimetableImportPermission(IsAuthenticated):
    """Only super/platform admins, or HODs (department checked per row), may import timetables."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return request.user.role.name in ('super_admin', 'platform_admin', 'hod')


class TimetableEntryImportView(BaseExcelImportView):
    permission_classes = [TimetableImportPermission]
    template_fields = TIMETABLE_TEMPLATE_FIELDS
    template_filename = "timetable_import_template.xlsx"
    template_sheet_title = "Timetable Import"
    template_note = TEMPLATE_NOTE
    attachment_fields = {
        'image': validate_import_image,
        'pdf': validate_import_pdf,
    }
    allow_document_only = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.created_section_ids = set()
        self.created_academic_year_ids = set()

    def process_rows(self, rows, report, request, save):
        for row in rows:
            row_no = row.pop('_row')
            payload, errors = self.build_payload(row, request)
            if errors:
                report.add_error(row_no, '; '.join(errors))
                continue

            serializer = TimetableEntryCreateUpdateSerializer(
                data={
                    'faculty_subject_allocation': payload['allocation'].id,
                    'section': payload['section'].id,
                    'course_year': payload['course_year'].id,
                    'day': payload['day'],
                    'time_slot': payload['time_slot'].id,
                    'classroom': payload['classroom'].id if payload['classroom'] else None,
                    'laboratory': payload['laboratory'].id if payload['laboratory'] else None,
                    'academic_year': payload['academic_year'].id,
                    'is_published': payload['is_published'],
                },
                context={'request': request},
            )
            if not serializer.is_valid():
                report.add_error(row_no, self.flatten_serializer_errors(serializer.errors))
                continue

            if save:
                try:
                    with transaction.atomic():
                        serializer.save(created_by=request.user)
                except Exception as exc:
                    report.add_error(row_no, str(exc))
                    continue
                self.created_section_ids.add(payload['section'].id)
                self.created_academic_year_ids.add(payload['academic_year'].id)
            report.add_ok(row_no, created=True)

    def after_commit(self, rows, report, request, attachments, upload):
        """Store the optional source image/PDF against the rows just imported.

        A batch is only recorded when an attachment was actually supplied, so
        plain Excel imports leave no extra rows and the View Timetable
        attachment card only lists imports that carry a source document.

        When nothing was imported there are no created rows to take a section
        and year from, so the request may name them explicitly (the same
        ``section_id``/``academic_year_id`` fields a document-only upload
        uses) and the document is stored against that target. Without either
        the file cannot be shown anywhere: the base view reports
        ``attachment_stored: false`` so the client can say so instead of
        dropping the upload silently.
        """
        if not attachments:
            return None

        if not report.created:
            try:
                section, academic_year = self.resolve_document_target(request)
            except serializers.ValidationError:
                return None

            return self.store_batch(
                request=request,
                attachments=attachments,
                academic_year=academic_year,
                sections=[section],
                source_filename=self.attachment_label(attachments),
                total_rows=report.total,
                created_count=0,
                skipped_count=report.skipped,
                error_count=len(report.errors),
            )

        academic_year = AcademicYear.objects.filter(
            pk__in=self.created_academic_year_ids
        ).first()
        if academic_year is None:
            return None

        return self.store_batch(
            request=request,
            attachments=attachments,
            academic_year=academic_year,
            sections=Section.objects.filter(pk__in=self.created_section_ids),
            source_filename=getattr(upload, 'name', '') or '',
            total_rows=report.total,
            created_count=report.created,
            skipped_count=report.skipped,
            error_count=len(report.errors),
        )

    def after_document_commit(self, attachments, request):
        """Store a source document that arrived without a workbook.

        The caller names the academic year and section; the year is taken from
        the section so the two can never disagree, and the batch is reachable
        from that section's View Timetable page.
        """
        if not attachments:
            return None

        section, academic_year = self.resolve_document_target(request)

        return self.store_batch(
            request=request,
            attachments=attachments,
            academic_year=academic_year,
            sections=[section],
            source_filename=self.attachment_label(attachments),
            total_rows=0,
            created_count=0,
            skipped_count=0,
            error_count=0,
        )

    def resolve_document_target(self, request):
        academic_year_id = request.data.get('academic_year_id')
        section_id = request.data.get('section_id')
        if not academic_year_id:
            raise serializers.ValidationError("Select the academic year for this source document.")
        if not section_id:
            raise serializers.ValidationError("Select the section this source document belongs to.")

        section = Section.objects.filter(pk=section_id, is_active=True).select_related(
            'course_year__academic_year', 'course_year__program',
        ).first()
        if section is None:
            raise serializers.ValidationError("The selected section does not exist.")

        academic_year = section.course_year.academic_year
        if academic_year is None:
            raise serializers.ValidationError("The selected section has no academic year.")
        if str(academic_year.pk) != str(academic_year_id):
            raise serializers.ValidationError(
                "The selected section does not belong to the selected academic year."
            )

        if request.user.role.name == 'hod':
            department = hod_department(request.user)
            if not department or section.course_year.program.department_id != department.id:
                raise serializers.ValidationError(
                    "You can only attach timetable source documents for your department"
                )

        return section, academic_year

    @staticmethod
    def attachment_label(attachments):
        names = [
            attachments[field].name for field in ('image', 'pdf')
            if attachments.get(field) is not None and attachments[field].name
        ]
        return ' + '.join(names)

    def store_batch(self, request, attachments, academic_year, sections,
                    source_filename, total_rows, created_count, skipped_count, error_count):
        batch = TimetableImportBatch(
            academic_year=academic_year,
            source_filename=source_filename,
            total_rows=total_rows,
            created_count=created_count,
            skipped_count=skipped_count,
            error_count=error_count,
            created_by=request.user,
        )
        batch.save()
        batch.sections.set(sections)

        image = attachments.get('image')
        if image is not None:
            batch.image.save(image.name, image, save=False)
        pdf = attachments.get('pdf')
        if pdf is not None:
            batch.pdf.save(pdf.name, pdf, save=False)
        batch.save()

        return batch

    def build_payload(self, row, request):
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

        program = Program.objects.filter(code=prog_code).first()

        academic_year = None
        ay_text = row.get('academic_year')
        if ay_text:
            # AcademicYear.save() normalizes labels to YYYY-YYYY, so accept both
            # '2025-26' and '2025-2026' from the workbook.
            ay_label = str(ay_text).strip()
            academic_year = AcademicYear.objects.filter(
                year__in={ay_label, normalize_year_label(ay_label) or ay_label}
            ).first()
            if not academic_year:
                errors.append(f"Academic Year '{ay_text}' not found")

        course_year = None
        if program and year_number is not None:
            cy_qs = CourseYear.objects.filter(program=program, year_number=year_number)
            if academic_year:
                cy_qs = cy_qs.filter(academic_year=academic_year)
            course_year = cy_qs.first()
            if not course_year:
                errors.append(f"Year {year_number} not found for program '{prog_code}'")
        elif not program:
            errors.append(f"Program '{prog_code}' not found")

        if request.user.role.name == 'hod':
            department = hod_department(request.user)
            if course_year and (not department or course_year.program.department != department):
                errors.append("You can only import timetable entries for your department")

        section = None
        section_name = row.get('section_name')
        if course_year and section_name:
            section = Section.objects.filter(
                course_year=course_year, name=str(section_name).strip()
            ).first()
            if not section:
                errors.append(f"Section '{section_name}' not found for the given course year")

        subject_code = row.get('subject_code')
        course_subject = None
        if subject_code and course_year:
            course_subject = CourseSubject.objects.filter(
                course_year=course_year,
                subject__code=str(subject_code).strip(),
            ).first()
            if not course_subject:
                errors.append(f"Subject '{subject_code}' not found for the given course year")

        faculty = None
        faculty_email = row.get('faculty_email')
        if faculty_email:
            faculty = CustomUser.objects.filter(
                email=str(faculty_email).strip(),
                role__name='faculty',
            ).first()
            if not faculty:
                errors.append(f"No faculty user found for email '{faculty_email}'")

        time_slot = None
        slot_number = row.get('slot_number')
        if slot_number is not None:
            try:
                slot_number = int(str(slot_number).strip())
            except (ValueError, TypeError):
                errors.append("Slot Number must be a number")
            if slot_number is not None:
                time_slot = TimeSlot.objects.filter(slot_number=slot_number).first()
                if not time_slot:
                    errors.append(f"Time slot {slot_number} not found")

        classroom = None
        classroom_no = row.get('classroom')
        if classroom_no:
            classroom = Classroom.objects.filter(room_number=str(classroom_no).strip()).first()
            if not classroom:
                errors.append(f"Classroom '{classroom_no}' not found")

        laboratory = None
        lab_code = row.get('laboratory')
        if lab_code:
            laboratory = Laboratory.objects.filter(lab_code=str(lab_code).strip()).first()
            if not laboratory:
                errors.append(f"Laboratory '{lab_code}' not found")

        allocation = None
        if not errors and faculty and course_subject and section and academic_year:
            allocation = FacultySubjectAllocation.objects.filter(
                faculty=faculty,
                course_subject=course_subject,
                section=section,
                academic_year=academic_year,
                is_active=True,
            ).first()
            if not allocation:
                errors.append(
                    f"No active faculty-subject allocation found for {faculty.email} -> "
                    f"{subject_code} in section {section.name} ({academic_year.year})"
                )

        if errors:
            return None, errors

        is_published = False
        published = row.get('is_published')
        if published:
            try:
                is_published = parse_bool(published, 'Published')
            except ValueError as exc:
                errors.append(str(exc))
                return None, errors

        payload = {
            'allocation': allocation,
            'course_year': course_year,
            'section': section,
            'academic_year': academic_year,
            'time_slot': time_slot,
            'day': str(row.get('day')).strip().lower(),
            'classroom': classroom,
            'laboratory': laboratory,
            'is_published': is_published,
        }
        return payload, []
