from django.db.models import Q

from django.db.models.functions import Length

from django.utils.text import slugify

from django.http import FileResponse

import logging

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

from academic.models import Section



logger = logging.getLogger(__name__)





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

        entry_ids = request.data.get('entry_ids', request.data.get('ids', []))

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

        

        # Only sections that actually transitioned from draft to published are

        # notified. Re-publishing entries that are already published is a no-op

        # for messaging; otherwise clicking publish again would resend the

        # timetable to every student in the section.

        newly_published_qs = entries.filter(is_published=False)

        newly_published_count = newly_published_qs.count()

        affected_section_ids = list(

            newly_published_qs.values_list('section_id', flat=True).distinct()

        )

        entries.update(is_published=True)

        

        create_audit_log(

            user=user,

            action='UPDATE',

            module='timetable',

            description=f"Published {newly_published_count} timetable entries",

            request=request

        )



        # Resolve the portal link now (not inside the callback) so the

        # on-commit hook never touches a request object that may already be

        # closed by the time the transaction commits.

        link = _timetable_link(request)



        # Auto-send the published timetable to each affected section's students

        # once the transaction has committed (side effects must not fire for a

        # rolled-back publish).

        def _send_published():

            for section_id in affected_section_ids:

                section = Section.objects.filter(id=section_id).first()

                if section is None:

                    continue

                try:

                    _notify_section_students(section, user, link=link)

                except Exception:

                    logger.exception("Timetable notify failed for section %s", section_id)



        transaction.on_commit(_send_published)

        

        return Response({"message": f"Successfully published {newly_published_count} entries"}, status=status.HTTP_200_OK)





def _section_label(section):

    """Human label for a section, e.g. 'CSE-Year 2-Section A'."""

    try:

        program = section.course_year.program

        program_name = program.short_name or program.name

        year_number = section.course_year.year_number

        if year_number:

            return f"{program_name}-Year {year_number}-Section {section.name}"

        return f"{program_name}-Section {section.name}"

    except Exception:

        return f"Section {getattr(section, 'name', '')}"





def _section_published_entries(section_id):

    return TimetableEntry.objects.filter(

        section_id=section_id, is_published=True

    ).select_related(

        'course_subject__subject', 'faculty', 'classroom', 'laboratory', 'time_slot'

    ).order_by('time_slot__slot_number')





def _timetable_link(request=None):

    """Absolute URL of the student-facing timetable page.



    Prefers the configured SITE_URL (works for cron-driven sends too) and falls

    back to the current request host. Returns "" when neither is available so

    the message simply omits the link line.

    """

    from utils.email import _absolute_url



    link = _absolute_url('/timetable/view/')

    if link:

        return link

    if request is not None:

        try:

            return request.build_absolute_uri('/timetable/view/')

        except Exception:

            return ''

    return ''





def _section_timetable_text(section, url=None):

    day_names = dict(TimetableEntry.DAY_CHOICES)

    rows = []

    for entry in _section_published_entries(section.id):

        if not entry.time_slot:

            continue

        room = None

        if entry.classroom:

            room = entry.classroom.room_number

        elif entry.laboratory:

            room = entry.laboratory.lab_code

        rows.append({

            'day': day_names.get(entry.day, entry.day),

            'start_time': entry.time_slot.start_time.strftime('%H:%M') if entry.time_slot.start_time else '',

            'end_time': entry.time_slot.end_time.strftime('%H:%M') if entry.time_slot.end_time else '',

            'subject': entry.course_subject.subject.name if entry.course_subject and entry.course_subject.subject else '',

            'faculty': entry.faculty.get_full_name() if entry.faculty else '',

            'room': room,

        })

    from utils.messages import timetable_text

    return timetable_text(_section_label(section), rows, url=url)





def _section_source_document(section_id):

    """Return (file_bytes, filename) for a section's newest import source file,

    preferring an image over a PDF, or None."""

    try:

        batches = list(

            _batches_with_attachments(_section_import_attachments(section_id)).order_by('-id')

        )

    except Exception:

        return None

    for field_name in ('image', 'pdf'):

        for batch in batches:

            field = getattr(batch, field_name, None)

            if not field:

                continue

            try:

                with field.open('rb') as fh:

                    data = fh.read()

                return data, field.name.rsplit('/', 1)[-1]

            except Exception:

                continue

    return None





def send_timetable_whatsapp(notification):
    """Template-first WhatsApp send for a timetable notification.

    The approved ``timetable_published`` template has an IMAGE header, so the
    template only goes out when the notification's stored attachment is an
    image (uploaded once for the header). With a PDF attachment (or no
    attachment at all) the template cannot render, so we fall back to the
    free-form fan-out, which attaches the PDF or sends the day-wise text body.
    Returns the send result dict; never raises.
    """
    try:
        from utils.whatsapp import (
            send_notification_via_whatsapp, _upload_media, _media_kind,
            _load_attachment,
        )
        from utils.whatsapp_templates import TIMETABLE_PUBLISHED

        # Titles look like "Timetable: PCMB-Year 1-Section A".
        label = (notification.title or "").split("Timetable:")[-1].strip() or "timetable"

        header_media_id = None
        stored = _load_attachment(notification)
        if stored:
            data, filename = stored
            kind, mime = _media_kind(filename)
            if kind == "image":
                upload = _upload_media(data, filename, mime)
                if upload.get("success"):
                    header_media_id = upload["media_id"]

        return send_notification_via_whatsapp(
            notification, force=True,
            template_name=TIMETABLE_PUBLISHED if header_media_id else None,
            template_params=[label, 'Today'] if header_media_id else None,
            template_kwargs={"header_media_id": header_media_id} if header_media_id else None,
        )
    except Exception:
        logger.exception("Timetable WhatsApp failed for notification %s", notification.pk)
        return {"sent": 0, "success": False}


def _notify_section_students(section, sent_by, link=None):

    """Create one timetable notification for a section's students and fan it out.



    The message carries the day-wise timetable as text plus the section's

    imported source image/PDF (when one exists) attached to the Notification so

    a later force re-send (button) carries the same file. When ``link`` is

    given it is appended to the body and used as the email CTA button.

    Returns a result dict; never raises.

    """

    from notification.models import Notification

    from utils.notify import send_email_auto

    from django.core.files.base import ContentFile

    from django.utils import timezone


    students = section.students.filter(user__role__name='student', is_active=True).exclude(user_id=None)

    # Only notify when there are published timetable entries for this section
    published_entries = TimetableEntry.objects.filter(
        section=section, is_published=True
    )
    if not published_entries.exists():
        return {"success": False, "error": "No published timetable entries for this section."}

    target_user_ids = list(students.values_list('user_id', flat=True).distinct())

    if not target_user_ids:

        return {"success": False, "error": "No students to notify for this section."}



    label = _section_label(section)

    message = _section_timetable_text(section, url=link)



    notification = Notification.objects.create(
        title=f'Timetable: {label}',
        message=message,
        notification_type='timetable',
        priority='medium',
        sent_by=sent_by,
        target_users=target_user_ids,
        target_roles=['super_admin', 'admin_staff'],
        whatsapp_audience='target_users_only',
        sent_at=timezone.now(),
    )



    attachment_sent = False

    document = _section_source_document(section.id)

    if document:

        try:

            data, filename = document

            notification.attachment.save(filename, ContentFile(data), save=True)

            attachment_sent = True

        except Exception:

            logger.exception("Failed to attach timetable document for notification %s", notification.pk)



    try:

        email_context = {"cta_url": link, "cta_label": "View Timetable"} if link else {}

        send_email_auto(notification, context=email_context)

    except Exception:

        logger.exception("Timetable email failed for notification %s", notification.pk)



    whatsapp_result = {"sent": 0, "success": False}

    try:

        whatsapp_result = send_timetable_whatsapp(notification)

    except Exception:

        logger.exception("Timetable WhatsApp failed for notification %s", notification.pk)



    return {

        "success": True,

        "notification_id": notification.pk,

        "students": len(target_user_ids),

        "attachment": attachment_sent,

        "whatsapp": {

            "sent": whatsapp_result.get("sent", 0),

            "success": whatsapp_result.get("success", False),

        },

    }





class TimetableSectionNotifyView(APIView):

    """POST: send a section's published timetable over WhatsApp (+ email).



    Body: ``{section_id}``. Used by the "Send Timetable WhatsApp" button and

    covers sections with no phone-reachable students gracefully.

    """

    permission_classes = [IsSuperAdmin | IsHOD]



    def post(self, request):

        section_id = request.data.get('section_id')

        if not section_id:

            return Response({"error": "section_id is required"}, status=status.HTTP_400_BAD_REQUEST)



        section = get_object_or_404(Section, id=section_id)

        user = request.user



        if user.role.name == 'hod':

            dept = None

            if hasattr(user, 'employee_profile') and user.employee_profile:

                dept = user.employee_profile.department

            if not dept and hasattr(user, 'headed_department'):

                dept = user.headed_department




            return Response(

                {"error": "This section has no published timetable entries to send."},

                status=status.HTTP_400_BAD_REQUEST,

            )



        result = _notify_section_students(section, user, link=_timetable_link(request))

        create_audit_log(

            user=user,

            action='CREATE',

            module='timetable',

            description=f"Sent timetable WhatsApp for {_section_label(section)}",

            request=request,

        )

        if not result.get("success"):

            return Response(result, status=status.HTTP_400_BAD_REQUEST)

        return Response(result, status=status.HTTP_200_OK)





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

            _section_import_attachments(attachments_for), many=True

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

                _section_import_attachments(section_id), many=True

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





def _section_import_attachments(section_id):

    """Source documents attached to imports that populated a given section.



    Matched on the section alone. A section belongs to exactly one academic

    year (Section -> CourseYear -> AcademicYear), so the section is already a

    year-precise key, while the caller's academic year is whatever the viewer

    has selected or carries on their profile - which can disagree with the

    section's own year (e.g. a student profile rolled forward to the current

    year). Requiring both made the attachment list silently empty.

    """

    if not section_id:

        return TimetableImportBatch.objects.none()



    return _batches_with_attachments(_scoped_import_batches().filter(

        sections__id=section_id,

    ))





class TimetableImportBatchListView(APIView):

    """List import batches that carry a source image or PDF."""



    permission_classes = [permissions.IsAuthenticated]



    def get(self, request, *args, **kwargs):

        is_staff = request.user.role.name in IMPORT_BATCH_STAFF_ROLES

        section_id = request.query_params.get('section_id')

        academic_year_id = request.query_params.get('academic_year_id')



        batches = _scoped_import_batches()

        if section_id:

            # The section is year-precise on its own, so it is not combined

            # with the requested year: a mismatched year must not hide the

            # section's documents (see _section_import_attachments).

            batches = batches.filter(sections__id=section_id)

        elif academic_year_id:

            batches = batches.filter(academic_year_id=academic_year_id)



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
