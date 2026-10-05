from django.db.models import Q
from django.db.models.functions import Length
from django.utils.text import slugify
from django.http import FileResponse
from rest_framework import generics, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db import transaction
from django.shortcuts import get_object_or_404
from institution.models import Institution, get_current_institution
from .models import Classroom, Laboratory, TimeSlot, TimetableColumn, TimetableEntry, TimetableImportBatch
from .serializers import (
    ClassroomSerializer, LaboratorySerializer, TimeSlotSerializer, TimetableColumnSerializer,
    TimetableEntryListSerializer, TimetableEntryCreateUpdateSerializer,
    TimetableImportAttachmentSerializer, TimetableImportBatchSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal, IsSuperAdminOrHODOrPrincipal
from config.authentication import InstitutionAwareJWTAuthentication, QueryParamsJWTAuthentication
from audit.utils import create_audit_log
from enrollment.models import ElectiveSelection

class ClassroomListCreateView(generics.ListCreateAPIView):
    serializer_class = ClassroomSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['building', 'room_type', 'is_active']
    search_fields = ['room_number', 'building']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        queryset = Classroom.objects.all()
        min_capacity = self.request.query_params.get('min_capacity')
        if min_capacity:
            queryset = queryset.filter(capacity__gte=min_capacity)
        return queryset

    def perform_create(self, serializer):
        room = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='classroom',
            description=f"Created classroom {room.room_number}",
            request=self.request,
            new_value=serializer.data
        )

class ClassroomDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Classroom.objects.all()
    serializer_class = ClassroomSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        if self.request.query_params.get('permanent') == 'true':
            room_number = instance.room_number
            instance.delete()
            create_audit_log(
                user=self.request.user,
                action='DELETE',
                module='classroom',
                description=f"Permanently deleted classroom {room_number}",
                request=self.request
            )
            return

        instance.is_active = False
        instance.save()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='classroom',
            description=f"Soft deleted classroom {instance.room_number}",
            request=self.request
        )

class LaboratoryListCreateView(generics.ListCreateAPIView):
    queryset = Laboratory.objects.all()
    serializer_class = LaboratorySerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['building', 'is_active']
    search_fields = ['lab_code', 'name']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        queryset = Laboratory.objects.all()
        return queryset

    def perform_create(self, serializer):
        lab = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='laboratory',
            description=f"Created laboratory {lab.lab_code}",
            request=self.request,
            new_value=serializer.data
        )

class LaboratoryDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Laboratory.objects.all()
    serializer_class = LaboratorySerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()
        create_audit_log(
             user=self.request.user,
             action='DELETE',
             module='laboratory',
             description=f"Soft deleted laboratory {instance.lab_code}",
             request=self.request
        )

class TimeSlotListCreateView(generics.ListCreateAPIView):
    queryset = TimeSlot.objects.all()
    serializer_class = TimeSlotSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHODOrPrincipal()]
        return [permissions.IsAuthenticated()]

class TimeSlotDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = TimeSlot.objects.all()
    serializer_class = TimeSlotSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHODOrPrincipal()]
        return [permissions.IsAuthenticated()]

def ensure_default_columns():
    """Seed Monday-Saturday columns once per institution.

    Called before any read of the timetable columns so a fresh institution
    gets the standard day headers without a manual setup step.
    """
    institution = get_current_institution()
    if institution is None:
        return
    if TimetableColumn.objects.filter(institution=institution).exists():
        return
    TimetableColumn.objects.bulk_create([
        TimetableColumn(institution=institution, name=label, day_code=code, column_number=index + 1)
        for index, (code, label) in enumerate(TimetableEntry.DAY_CHOICES)
    ])

class TimetableColumnListCreateView(generics.ListCreateAPIView):
    serializer_class = TimetableColumnSerializer

    def get_queryset(self):
        ensure_default_columns()
        return TimetableColumn.objects.all().order_by('column_number')

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHODOrPrincipal()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        institution = get_current_institution() or Institution.objects.first()
        existing = list(TimetableColumn.objects.filter(institution=institution))
        # Derive a unique day_code from the display name ("Extra Lab" -> "extra-lab")
        base = slugify(serializer.validated_data.get('name', '')) or 'column'
        day_code = base
        suffix = 2
        taken = {col.day_code for col in existing}
        while day_code in taken:
            day_code = f"{base}-{suffix}"
            suffix += 1
        next_number = max((col.column_number for col in existing), default=0) + 1
        serializer.save(institution=institution, day_code=day_code, column_number=next_number)

class TimetableColumnDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TimetableColumnSerializer

    def get_queryset(self):
        return TimetableColumn.objects.all()

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHODOrPrincipal()]
        return [permissions.IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        entries = TimetableEntry.objects.filter(
            institution=instance.institution, day=instance.day_code
        ).count()
        if entries:
            return Response(
                {"error": f"Cannot delete column '{instance.name}': {entries} timetable entr{'y' if entries == 1 else 'ies'} use it. Delete those entries first."},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().destroy(request, *args, **kwargs)

class TimetableEntryListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['course_year', 'section', 'faculty', 'day', 'time_slot', 'academic_year', 'is_published']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return TimetableEntryCreateUpdateSerializer
        return TimetableEntryListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = TimetableEntry.objects.select_related(
            'course_subject__subject',
            'faculty',
            'section',
            'classroom',
            'laboratory',
            'time_slot',
            'course_year__program',
            'academic_year'
        )

        if user.role.name in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
            return queryset

        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(course_year__program__department=dept)
            return queryset.none()

        if user.role.name == 'faculty':
            # See their own entries + entries for sections where they teach
            return queryset.filter(Q(faculty=user) | Q(section__faculty_allocations__faculty=user)).distinct()

        if user.role.name == 'student':
            # See only their section's published entries for their registered subjects
            student_profile = getattr(user, 'student_profile', None)
            if student_profile:
                registered_subject_ids = student_profile.subject_registrations.values_list('course_subject_id', flat=True)
                return queryset.filter(
                    section=student_profile.current_section,
                    is_published=True,
                    course_subject_id__in=registered_subject_ids
                )

        return TimetableEntry.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        # Only HOD (for their department) or super_admin
        if user.role.name == 'hod':
            course_year = serializer.validated_data.get('course_year')
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department

            # Check if course_year exists and belongs to HOD's department
            if not course_year:
                raise permissions.exceptions.PermissionDenied("Course year is required.")
            if not hasattr(course_year, 'program') or not course_year.program:
                raise permissions.exceptions.PermissionDenied("Invalid course year.")
            if not hasattr(course_year.program, 'department') or course_year.program.department != dept:
                raise permissions.exceptions.PermissionDenied("You can only create timetable entries for your department.")
        elif user.role.name not in ['super_admin', 'platform_admin']:
            raise permissions.exceptions.PermissionDenied("You do not have permission to create timetable entries.")

        entry = serializer.save(created_by=user)
        create_audit_log(
            user=user,
            action='CREATE',
            module='timetable',
            description=f"Created timetable entry for {entry.course_subject}",
            request=self.request,
            new_value=serializer.data
        )

class TimetableEntryDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = TimetableEntry.objects.select_related(
        'course_subject__subject',
        'faculty',
        'section',
        'classroom',
        'laboratory',
        'time_slot',
        'course_year__program',
        'academic_year'
    )
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return TimetableEntryCreateUpdateSerializer
        return TimetableEntryListSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        # Implementation of access rules... (similar to List view)
        return obj

    def update(self, request, *args, **kwargs):
        user = request.user
        instance = self.get_object()

        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if instance.course_year.program.department != dept:
                return Response({"error": "You can only update entries for your department"}, status=status.HTTP_403_FORBIDDEN)
        elif user.role.name not in ['super_admin', 'platform_admin']:
            return Response({"error": "You do not have permission to update entries"}, status=status.HTTP_403_FORBIDDEN)
            
        old_value = TimetableEntryListSerializer(instance).data
        response = super().update(request, *args, **kwargs)
        
        create_audit_log(
            user=user,
            action='UPDATE',
            module='timetable',
            description=f"Updated timetable entry {instance.id}",
            request=request,
            old_value=old_value,
            new_value=response.data
        )
        return response

    def destroy(self, request, *args, **kwargs):
        user = request.user
        instance = self.get_object()
        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if instance.course_year.program.department != dept:
                return Response({"error": "You can only delete entries for your department"}, status=status.HTTP_403_FORBIDDEN)
        elif user.role.name not in ['super_admin', 'platform_admin']:
            return Response({"error": "You do not have permission to delete entries"}, status=status.HTTP_403_FORBIDDEN)
            
        create_audit_log(
            user=user,
            action='DELETE',
            module='timetable',
            description=f"Deleted timetable entry {instance.id}",
            request=request
        )
        return super().destroy(request, *args, **kwargs)

class TimetablePublishView(APIView):
    """
    POST: takes list of timetable entry IDs. Sets is_published=True for all.
    """
    permission_classes = [IsSuperAdmin | IsHOD]

    @transaction.atomic
    def post(self, request):
        entry_ids = request.data.get('entry_ids', [])
        if not entry_ids:
            return Response({"error": "entry_ids list is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        entries = TimetableEntry.objects.filter(id__in=entry_ids)
        user = request.user

        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            # Check if all entries belong to their department
            if entries.filter(~Q(course_year__program__department=dept)).exists():
                return Response({"error": "You can only publish entries for your department"}, status=status.HTTP_403_FORBIDDEN)
        
        entries.update(is_published=True)
        
        create_audit_log(
            user=user,
            action='UPDATE',
            module='timetable',
            description=f"Published {entries.count()} timetable entries",
            request=request
        )
        
        return Response({"message": f"Successfully published {entries.count()} entries"}, status=status.HTTP_200_OK)

class TimetableViewBySection(APIView):
    """
    GET: organized timetable grouped by day for a section.

    Also returns the source image/PDF of any Excel import that populated the
    section, under the reserved ``attachments`` key. Students only ever receive
    documents for their own section.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        section_id = request.query_params.get('section_id')
        academic_year_id = request.query_params.get('academic_year_id')

        if not section_id or not academic_year_id:
            return Response({"error": "section_id and academic_year_id are required"}, status=status.HTTP_400_BAD_REQUEST)

        entries = TimetableEntry.objects.filter(
            section_id=section_id,
            academic_year_id=academic_year_id,
            is_published=True
        ).select_related('course_subject__subject', 'faculty', 'classroom', 'laboratory', 'time_slot')

        # Per-student filtering: a student only sees entries for their registered
        # subjects, so at the elective slot they see only their own language entry.
        student = None
        if request.user.role.name == 'student' and hasattr(request.user, 'student_profile') and request.user.student_profile:
            student = request.user.student_profile
        elif request.query_params.get('student_id'):
            from student.models import Student
            student = get_object_or_404(Student, pk=request.query_params.get('student_id'))

        if student:
            # A student's subjects are the non-elective subjects on their
            # section's published timetable plus their approved elective.
            subject_ids = set()
            if student.current_section:
                te_qs = TimetableEntry.objects.filter(
                    section=student.current_section,
                    is_published=True,
                    course_subject__is_elective=False,
                )
                if academic_year_id:
                    te_qs = te_qs.filter(academic_year_id=academic_year_id)
                subject_ids.update(te_qs.values_list('course_subject_id', flat=True).distinct())
            subject_ids.update(
                ElectiveSelection.objects.filter(
                    student=student, is_approved=True
                ).values_list('chosen_elective_subject_id', flat=True)
            )
            entries = entries.filter(course_subject_id__in=subject_ids)

        ensure_default_columns()
        columns = list(TimetableColumn.objects.filter(is_active=True).order_by('column_number'))
        day_pairs = [(col.day_code, col.name) for col in columns] or list(TimetableEntry.DAY_CHOICES)
        data = {}
        for day_code, day_name in day_pairs:
            day_entries = entries.filter(day=day_code).order_by('time_slot__slot_number')
            data[day_code] = [
                {
                    "id": e.id,
                    "slot": f"{e.time_slot.start_time.strftime('%H:%M')}-{e.time_slot.end_time.strftime('%H:%M')}",
                    "subject": e.course_subject.subject.name,
                    "subject_code": e.course_subject.subject.code,
                    "faculty": e.faculty.get_full_name(),
                    "room": e.classroom.room_number if e.classroom else (e.laboratory.lab_code if e.laboratory else None)
                }
                for e in day_entries
            ]

        # Reserved key alongside the day codes: source documents uploaded with
        # the Excel import that populated this section.
        #
        # The grid above is readable by any signed-in user, but the batch list
        # and file endpoints both hold students to their own section, so the
        # documents must not become a way around that: a student asking for
        # someone else's section gets the timetable and no documents.
        attachments_for = section_id
        if request.user.role.name == 'student':
            acting = getattr(request.user, 'student_profile', None)
            if acting is None or str(acting.current_section_id) != str(section_id):
                attachments_for = None
        data['attachments'] = TimetableImportAttachmentSerializer(
            _section_import_attachments(attachments_for, academic_year_id), many=True
        ).data

        return Response(data)


class TimetableViewByFaculty(APIView):
    """
    GET: organized timetable grouped by day for a faculty.

    Also returns the source image/PDF of any Excel import that populated the
    section, under the reserved ``attachments`` key, but only when the optional
    section filter names one.
    """
    def get(self, request, *args, **kwargs):
        faculty_id = request.query_params.get('faculty_id')
        academic_year_id = request.query_params.get('academic_year_id')
        section_id = request.query_params.get('section_id')

        if not faculty_id or not academic_year_id:
            return Response({"error": "faculty_id and academic_year_id are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            faculty_id = int(faculty_id)
            academic_year_id = int(academic_year_id)
        except (ValueError, TypeError):
            return Response({"error": "Invalid faculty_id or academic_year_id"}, status=status.HTTP_400_BAD_REQUEST)

        entries = TimetableEntry.objects.filter(
            faculty_id=faculty_id,
            academic_year_id=academic_year_id,
            is_published=True
        ).select_related('course_subject__subject', 'section', 'classroom', 'laboratory', 'time_slot')

        if section_id:
            try:
                section_id = int(section_id)
                entries = entries.filter(section_id=section_id)
            except (TypeError, ValueError):
                section_id = None

        ensure_default_columns()
        columns = list(TimetableColumn.objects.filter(is_active=True).order_by('column_number'))
        day_pairs = [(col.day_code, col.name) for col in columns] or list(TimetableEntry.DAY_CHOICES)
        data = {}
        for day_code, day_name in day_pairs:
            day_entries = entries.filter(day=day_code).order_by('time_slot__slot_number')
            data[day_code] = [
                {
                    "id": e.id,
                    "slot": f"{e.time_slot.start_time.strftime('%H:%M')}-{e.time_slot.end_time.strftime('%H:%M')}",
                    "subject": e.course_subject.subject.name,
                    "subject_code": e.course_subject.subject.code,
                    "section": e.section.name,
                    "room": e.classroom.room_number if e.classroom else (e.laboratory.lab_code if e.laboratory else None)
                }
                for e in day_entries
            ]

        # Source documents are per section, so they are only meaningful once the
        # optional section filter names one. Without it a faculty member's
        # timetable spans many sections and no single set of documents would be
        # right to show.
        if section_id:
            data['attachments'] = TimetableImportAttachmentSerializer(
                _section_import_attachments(section_id, academic_year_id), many=True
            ).data
        else:
            data['attachments'] = []

        return Response(data)


IMPORT_BATCH_FILE_KINDS = {'image': 'image', 'pdf': 'pdf'}
IMPORT_BATCH_STAFF_ROLES = {'super_admin', 'platform_admin', 'hod', 'faculty'}


def _scoped_import_batches(queryset=None):
    """Import batches for the acting institution, prefetched for serialization."""
    qs = TimetableImportBatch.objects.all() if queryset is None else queryset
    institution = get_current_institution()
    if institution is not None:
        qs = qs.filter(institution=institution)
    return qs.select_related('academic_year', 'created_by').prefetch_related('sections')


def _batches_with_attachments(queryset):
    """Narrow a batch queryset to rows that actually carry a source file.

    A blank FileField stores '' rather than NULL, so match on length.
    """
    return queryset.annotate(
        image_len=Length('image'), pdf_len=Length('pdf'),
    ).filter(Q(image_len__gt=0) | Q(pdf_len__gt=0)).distinct()


def _section_import_attachments(section_id, academic_year_id):
    """Source documents attached to imports that populated a given section."""
    if not section_id or not academic_year_id:
        return TimetableImportBatch.objects.none()

    return _batches_with_attachments(_scoped_import_batches().filter(
        sections__id=section_id, academic_year_id=academic_year_id,
    ))


class TimetableImportBatchListView(APIView):
    """List import batches that carry a source image or PDF."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        is_staff = request.user.role.name in IMPORT_BATCH_STAFF_ROLES
        section_id = request.query_params.get('section_id')
        academic_year_id = request.query_params.get('academic_year_id')

        batches = _scoped_import_batches()
        if section_id and academic_year_id:
            batches = batches.filter(sections__id=section_id, academic_year_id=academic_year_id)

        if not is_staff:
            student = getattr(request.user, 'student_profile', None)
            if student is None or str(student.current_section_id) != str(section_id):
                return Response(
                    {"detail": "You can only view timetable attachments for your own section."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        # A blank FileField stores '' rather than NULL, so match on length.
        batches = _batches_with_attachments(batches)

        serializer_class = (
            TimetableImportBatchSerializer if is_staff else TimetableImportAttachmentSerializer
        )
        return Response(serializer_class(batches, many=True).data)


class TimetableImportBatchDestroyView(APIView):
    """Delete an import batch and the files it owns."""

    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk, *args, **kwargs):
        if request.user.role.name not in IMPORT_BATCH_STAFF_ROLES:
            return Response({"detail": "Not allowed."}, status=status.HTTP_403_FORBIDDEN)

        batch = get_object_or_404(_scoped_import_batches(), pk=pk)
        batch.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TimetableImportBatchFileView(APIView):
    """Stream an attachment through an authenticated endpoint.

    Media is otherwise served straight off disk, so a raw ``field.url`` would
    hand the file to anyone who learns the path. Staff may open any batch in
    their institution; everyone else must name a section the batch covers, and
    students only ever see their own section.
    """

    permission_classes = [permissions.IsAuthenticated]
    authentication_classes = [InstitutionAwareJWTAuthentication, QueryParamsJWTAuthentication]

    def get(self, request, pk, kind, *args, **kwargs):
        field = IMPORT_BATCH_FILE_KINDS.get(kind)
        if field is None:
            return Response({"detail": "Unknown attachment."}, status=status.HTTP_404_NOT_FOUND)

        batch = get_object_or_404(_scoped_import_batches(), pk=pk)
        attachment = getattr(batch, field, None)
        if not attachment:
            return Response({"detail": "This import has no such attachment."}, status=status.HTTP_404_NOT_FOUND)

        if request.user.role.name not in IMPORT_BATCH_STAFF_ROLES:
            section_id = request.query_params.get('section_id')
            if not section_id or not batch.sections.filter(pk=section_id).exists():
                return Response(
                    {"detail": "You can only view timetable attachments for your own section."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            student = getattr(request.user, 'student_profile', None)
            if student is not None and str(student.current_section_id) != str(section_id):
                return Response(
                    {"detail": "You can only view timetable attachments for your own section."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        try:
            handle = attachment.open('rb')
        except OSError:
            return Response({"detail": "The stored file is missing."}, status=status.HTTP_404_NOT_FOUND)

        response = FileResponse(handle, content_type='application/pdf' if field == 'pdf' else None)
        disposition = 'attachment' if request.query_params.get('download') in ('1', 'true', 'yes') else 'inline'
        response['Content-Disposition'] = f'{disposition}; filename="{attachment.name.rsplit("/", 1)[-1]}"'
        return response
