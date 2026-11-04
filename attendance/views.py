from rest_framework import generics, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Count, Q, Case, When, IntegerField, F, Sum
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from django.core.paginator import Paginator
import logging

logger = logging.getLogger(__name__)
from .models import Attendance, AttendanceRecord, FacultyDailyAttendance
from .serializers import (
    AttendanceListSerializer, AttendanceDetailSerializer, AttendanceCreateSerializer,
    AttendanceUpdateSerializer, AttendanceSubmitSerializer, AttendanceApproveSerializer,
    StudentAttendanceSummarySerializer, AttendanceRecordSerializer,
    FacultyDailyAttendanceSerializer, FacultyDailyAttendanceMarkSerializer
)
from accounts.models import CustomUser
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal
from audit.utils import create_audit_log
from institution.models import get_current_institution
from student.models import Student
from academic.models import AcademicYear, CourseSubject, Section, Department, FacultySubjectAllocation, SubjectMaster
from utils import whatsapp_templates


def scope_students_for_faculty(user, students_query):
    """
    Restrict a Student queryset so a faculty only sees students they teach:
    - Students in sections of their non-elective (core) allocations, plus
    - Students registered for their elective subjects in the allocated sections
      (e.g. only the Hindi-enrolled students for a language faculty).
    """
    allocations = FacultySubjectAllocation.objects.filter(
        faculty=user, is_active=True
    ).select_related('course_subject')

    core_section_ids = set()
    elective_section_ids = set()
    elective_course_subject_ids = set()
    for alloc in allocations:
        if not alloc.section_id:
            continue
        if alloc.course_subject and alloc.course_subject.is_elective:
            elective_section_ids.add(alloc.section_id)
            elective_course_subject_ids.add(alloc.course_subject_id)
        else:
            core_section_ids.add(alloc.section_id)

    if elective_course_subject_ids:
        criteria = []
        if core_section_ids:
            criteria.append(Q(current_section_id__in=core_section_ids))
        criteria.append(
            Q(
                current_section_id__in=elective_section_ids,
                subject_registrations__course_subject_id__in=elective_course_subject_ids
            )
        )
        query = criteria[0]
        for c in criteria[1:]:
            query = query | c
        return students_query.filter(query).distinct()
    elif core_section_ids:
        return students_query.filter(current_section_id__in=core_section_ids)
    return students_query.none()


def faculty_allocation_session_filter(user):
    """A `Q` matching attendance sessions a faculty may view/edit: every
    session in one of their allocated sections for a subject they are
    allocated, plus section-wide sessions (no `course_subject`) in those
    sections. This lets a session recorded by a super admin on the web show up
    for the faculty (and vice versa) in both the app and the website."""
    allocations = FacultySubjectAllocation.objects.filter(
        faculty=user, is_active=True, section__isnull=False
    ).values_list('section_id', 'course_subject_id')

    section_ids = set()
    pair_q = None
    for section_id, course_subject_id in allocations:
        section_ids.add(section_id)
        if course_subject_id:
            this = Q(section_id=section_id, course_subject_id=course_subject_id)
            pair_q = this if pair_q is None else pair_q | this

    criteria = pair_q if pair_q is not None else Q(pk__in=[])
    if section_ids:
        criteria = criteria | Q(
            section_id__in=section_ids, course_subject__isnull=True
        )
    return criteria


def _send_email_for_notification(notification):
    """Best-effort auto-send of a notification over email. Never raises."""
    from utils.notify import send_email_auto
    return send_email_auto(notification)


def guardian_name(student):
    """Best-effort guardian display name for the parent-facing attendance_alert
    template ({{1}})."""

    info = getattr(student, "parent_info", None)
    if info is not None:
        for field in ("guardian_name", "father_name", "mother_name"):
            value = (getattr(info, field, "") or "").strip()
            if value:
                return value
    return "Parent"


def notify_attendance_submitted(attendance, request_user):
    """Send notifications (in-app + email) when attendance is recorded.

    Students whose records are marked absent/late/medical_leave/leave and the
    responsible staff (super admins, admin staff, principal, and the marking
    faculty) each get a notification. Attendance is only notified once (see
    ``Attendance.notified_at``), so re-saving an already-notified session does
    not duplicate messages. WhatsApp is deliberately NOT auto-sent here: the
    absent-attendance WhatsApp is button-driven (see the "Notify Absentees"
    action in the attendance UI). Failures never bubble up to the request.
    Returns the student-facing notification (or None) for the button.
    """
    student_notification = None
    try:
        from notification.models import Notification

        affected_records = attendance.records.filter(
            status__in=['absent', 'late', 'medical_leave', 'leave']
        ).exclude(student__user_id=None).select_related('student__user')

        affected_user_ids = list(
            affected_records.values_list('student__user_id', flat=True).distinct()
        )
        if not affected_user_ids:
            return None

        subject_label = "Daily Attendance"
        if attendance.course_subject and attendance.course_subject.subject_id:
            subject_label = attendance.course_subject.subject.name

        section_label = attendance.section.name
        abs_date = attendance.date

        # 1) Student-facing notification
        student_notification = Notification.objects.create(
            title=f"Attendance Alert: {subject_label}",
            message=(
                f"You were marked absent or late for {subject_label} on {abs_date}. "
                "If this is incorrect, please contact your faculty."
            ),
            notification_type='attendance',
            priority='high',
            sent_by=request_user,
            target_users=affected_user_ids,
            sent_at=timezone.now(),
        )
        _send_email_for_notification(student_notification)

        attendance.notified_at = timezone.now()
        attendance.save(update_fields=['notified_at'])

        # 2) Staff-facing notification
        staff_ids = list(
            CustomUser.objects.filter(
                role__name__in=['super_admin', 'admin_staff', 'principal'],
                is_active=True,
            ).values_list('id', flat=True)
        )
        if attendance.faculty_id and attendance.faculty_id not in staff_ids:
            staff_ids.append(attendance.faculty_id)
        if not staff_ids:
            return student_notification

        staff_notification = Notification.objects.create(
            title=f"Attendance Submitted: {subject_label}",
            message=(
                f"{section_label} - {abs_date}: {len(affected_user_ids)} student(s) "
                "marked absent."
            ),
            notification_type='attendance',
            priority='medium',
            sent_by=request_user,
            target_users=staff_ids,
            sent_at=timezone.now(),
        )
        _send_email_for_notification(staff_notification)
    except Exception:
        logger.exception("Attendance notification failed for session %s", attendance.pk)
    return student_notification


def resolve_student_academic_year_id(student, fallback_year_id=None):
    """
    Default academic year for a student's attendance: the year their section's
    course year belongs to (that is where their attendance is recorded),
    falling back to a provided year or any current year.
    """
    section = getattr(student, 'current_section', None)
    if section and section.course_year_id and section.course_year.academic_year_id:
        return section.course_year.academic_year_id
    if fallback_year_id:
        return fallback_year_id
    current_year = AcademicYear.objects.filter(is_current=True).first()
    return current_year.id if current_year else None

class AttendanceListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['faculty', 'section', 'status', 'academic_year', 'date', 'course_subject']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return AttendanceCreateSerializer
        return AttendanceListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Attendance.objects.all().annotate(
            total_students=Count('records'),
            total_present=Count('records', filter=Q(records__status='present'))
        ).select_related('faculty', 'course_subject__subject', 'section', 'academic_year')

        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            return queryset
        if user.role.name == 'faculty':
            # Faculty see their own sessions plus every session in a section
            # and subject they are allocated to (so attendance recorded by a
            # super admin on the web reflects in the app and vice versa).
            return queryset.filter(
                Q(faculty=user) | faculty_allocation_session_filter(user)
            )
        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(section__course_year__program__department=dept)
            return queryset.none()
        if user.role.name == 'student':
            student_profile = getattr(user, 'student_profile', None)
            if student_profile:
                return queryset.filter(section=student_profile.current_section, status__in=['submitted', 'approved'])
        return Attendance.objects.none()

    def perform_create(self, serializer):
        attendance = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='attendance',
            description=f"Recorded attendance for {attendance.course_subject} - {attendance.date}",
            request=self.request,
            new_value=serializer.data
        )
        # The UI records attendance and saves it as a draft in one POST
        # (no separate submit step) - notify affected students/staff on the
        # first save, unless attendance was created with all students present.
        self._last_student_notification = None
        if not attendance.notified_at:
            self._last_student_notification = notify_attendance_submitted(attendance, self.request.user)
        return attendance

    def create(self, request, *args, **kwargs):
        """Create attendance and expose the student alert notification id for
        the button-driven absent-attendance WhatsApp send."""
        response = super().create(request, *args, **kwargs)
        notification_id = getattr(self, '_last_student_notification', None)
        if notification_id is not None:
            response.data['notification_id'] = notification_id.pk
        return response

class AttendanceDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Attendance.objects.select_related('faculty', 'course_subject__subject', 'section', 'academic_year')
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return AttendanceUpdateSerializer
        return AttendanceDetailSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            return obj
        if user.role.name == 'faculty':
            if obj.faculty == user:
                return obj
            if Attendance.objects.filter(pk=obj.pk).filter(
                faculty_allocation_session_filter(user)
            ).exists():
                return obj
            self.permission_denied(self.request)
        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept and obj.section.course_year.program.department == dept:
                return obj
            self.permission_denied(self.request)
        student_profile = getattr(user, 'student_profile', None)
        if user.role.name == 'student' and student_profile and obj.section == student_profile.current_section:
            return obj
        self.permission_denied(self.request)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        role_name = request.user.role.name

        # Students may never edit attendance.
        if role_name == 'student':
            return Response(
                {"error": "You do not have permission to edit attendance."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Draft and submitted attendance are editable by the creator faculty
        # and by administrative roles (the view already scopes get_object).
        # Approved attendance is locked except for faculty (their own or an
        # allocated session, already scoped above) and super admins.
        if role_name not in ['super_admin', 'admin_staff', 'principal', 'hod', 'faculty']:
            return Response(
                {"error": "You do not have permission to edit attendance."},
                status=status.HTTP_403_FORBIDDEN,
            )
        # Any role that reached this point (get_object already scoped faculty
        # to their own sessions or their allocated sections/subjects) may edit
        # attendance in ANY status - draft, submitted or approved.
        # Submitting via a PATCH carrying status='submitted' is allowed too.

        response = super().update(request, *args, **kwargs)

        # The UI saves (and edits) record statuses via PATCH without a
        # separate submit step - notify affected students/staff on the first
        # change, so a session is only ever notified once.
        instance.refresh_from_db()
        notification = None
        if not instance.notified_at:
            notification = notify_attendance_submitted(instance, request.user)
        if notification is not None and isinstance(response.data, dict):
            response.data['notification_id'] = notification.pk
        return response

    def delete(self, request, *args, **kwargs):
        instance = self.get_object()
        role_name = request.user.role.name
        if role_name == 'student':
            return Response(
                {"error": "You do not have permission to delete attendance."},
                status=status.HTTP_403_FORBIDDEN,
            )
        # Faculty may only delete sessions they created; viewing/editing an
        # allocated-section session does not grant deletion.
        if role_name == 'faculty' and instance.faculty != request.user:
            return Response(
                {"error": "Only the creator can delete this attendance."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if instance.status not in ['draft', 'submitted'] and role_name != 'super_admin':
            return Response({"error": "Only draft or submitted attendance can be deleted."}, status=status.HTTP_400_BAD_REQUEST)
        return super().delete(request, *args, **kwargs)

class AttendanceSubmitView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        attendance = get_object_or_404(Attendance, pk=pk)
        if attendance.faculty != request.user and request.user.role.name != 'super_admin':
            allocated = request.user.role.name == 'faculty' and Attendance.objects.filter(
                pk=attendance.pk
            ).filter(faculty_allocation_session_filter(request.user)).exists()
            if not allocated:
                return Response({"error": "Only the creator can submit this attendance."}, status=status.HTTP_403_FORBIDDEN)
        
        was_draft = attendance.status == 'draft'
        serializer = AttendanceSubmitSerializer(attendance, data={}, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        notification = None
        if was_draft and not attendance.notified_at:
            notification = notify_attendance_submitted(attendance, request.user)
        
        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='attendance',
            description=f"Submitted attendance for session {pk}",
            request=request
        )
        return Response({
            "message": "Attendance submitted successfully.",
            "notification_id": notification.pk if notification else None,
        })

class AttendanceNotifyAbsentView(APIView):
    """Teacher-triggered WhatsApp absence alerts for the selected students.

    The mark-attendance UI pre-checks every student recorded as absent/late/
    leave; the teacher can adjust the selection and then press "Notify
    Absentees". Only users that actually have an absent-ish record on this
    session can be notified. One personalized notification per selected student
    (in-app + WhatsApp) is created, and the session is stamped ``notified_at``.
    """
    permission_classes = [permissions.IsAuthenticated]
    NOTIFIABLE_STATUSES = ('absent', 'late', 'medical_leave', 'leave')

    def post(self, request, pk):
        attendance = get_object_or_404(Attendance, pk=pk)
        role_name = getattr(request.user.role, 'name', None)
        allowed = (
            attendance.faculty_id == request.user.id
            or role_name in ('super_admin', 'admin_staff', 'principal', 'hod')
        )
        if not allowed and role_name == 'faculty':
            allowed = Attendance.objects.filter(pk=attendance.pk).filter(
                faculty_allocation_session_filter(request.user)
            ).exists()
        if not allowed:
            return Response(
                {"error": "You cannot notify students for this attendance session."},
                status=status.HTTP_403_FORBIDDEN,
            )

        raw_ids = request.data.get('student_ids')
        if raw_ids is None:
            raw_ids = request.data.get('user_ids')
        if not isinstance(raw_ids, list):
            return Response(
                {"error": "student_ids must be a list of student ids"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            requested_ids = {int(value) for value in raw_ids}
        except (TypeError, ValueError):
            return Response(
                {"error": "student_ids must contain numeric ids"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not requested_ids:
            return Response(
                {"error": "Select at least one student to notify."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        records = (
            attendance.records.filter(status__in=self.NOTIFIABLE_STATUSES)
            .exclude(student__user_id=None)
            .select_related('student__user')
        )
        by_user = {}
        for record in records:
            if record.student_id in requested_ids:
                by_user.setdefault(record.student_id, record)

        if not by_user:
            return Response(
                {"error": "None of the selected students are marked absent, late "
                          "or on leave for this session."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from utils.messages import attendance_absent_message
        from utils.notify import create_student_notification, run_parallel

        subject_label = "Daily Attendance"
        if attendance.course_subject and attendance.course_subject.subject_id:
            subject_label = attendance.course_subject.subject.name
        date_label = attendance.date.strftime('%d %b %Y')
        status_labels = {
            'absent': 'absent',
            'late': 'late',
            'medical_leave': 'on medical leave',
            'leave': 'on leave',
        }

        institution = get_current_institution()
        sent_by = request.user

        def make_job(record):
            def job():
                student = record.student
                if not student.user_id:
                    return {'skipped': True}
                student_name = (
                    f"{student.user.first_name or ''} {student.user.last_name or ''}".strip()
                    or student.student_id
                )
                message = attendance_absent_message(
                    student_name,
                    subject_label,
                    date_label,
                    status_labels.get(record.status, record.status),
                )
                notification = create_student_notification(
                    student,
                    title=f"Attendance Alert: {subject_label}",
                    message=message,
                    notification_type='attendance',
                    sent_by=sent_by,
                    priority='high',
                    whatsapp=True,
                    email=False,
                    force=True,
                    whatsapp_template_name=whatsapp_templates.ATTENDANCE_ALERT,
                    # attendance_alert body: "Dear {{1}}, your ward {{2}} was
                    # marked {{3}} for {{4}} on {{5}}."
                    whatsapp_template_params=[
                        guardian_name(student),
                        student_name,
                        status_labels.get(record.status, record.status),
                        subject_label,
                        date_label,
                    ],
                )
                if not notification:
                    return {'skipped': True}
                return {'notification_id': notification.pk}
            return job

        notification_ids = []
        failed = 0
        for result in run_parallel(
            institution, [make_job(record) for record in by_user.values()]
        ):
            if not result or result.get('skipped'):
                failed += 1
            else:
                notification_ids.append(result['notification_id'])

        if notification_ids:
            attendance.notified_at = timezone.now()
            attendance.save(update_fields=['notified_at'])

        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='attendance',
            description=(
                f"Sent absence WhatsApp alerts for session {pk} to "
                f"{len(notification_ids)} student(s)."
            ),
            request=request,
        )

        return Response({
            "success": True,
            "count": len(notification_ids),
            "skipped": failed + max(0, len(requested_ids) - len(by_user)),
            "notification_ids": notification_ids,
        })


class AttendanceApproveView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]  # Principal can approve attendance

    def post(self, request, pk):
        attendance = get_object_or_404(Attendance, pk=pk)
        if request.user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(request.user, 'employee_profile') and request.user.employee_profile:
                dept = request.user.employee_profile.department
            if not dept and hasattr(request.user, 'headed_department'):
                dept = request.user.headed_department
            if attendance.section.course_year.program.department != dept:
                return Response({"error": "You can only approve attendance for your department."}, status=status.HTTP_403_FORBIDDEN)
            
        serializer = AttendanceApproveSerializer(
            attendance, data=request.data, partial=True, context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        create_audit_log(
            user=request.user,
            action='APPROVE',
            module='attendance',
            description=f"Approved attendance for session {pk}",
            request=request
        )
        return Response({"message": "Attendance approved successfully."})

class AttendanceByDateView(APIView):
    def get(self, request):
        date = request.query_params.get('date')
        section_id = request.query_params.get('section_id')

        if not all([date, section_id]):
            return Response({"error": "date and section_id are required"}, status=status.HTTP_400_BAD_REQUEST)

        attendance = Attendance.objects.filter(date=date, section_id=section_id).first()
        if not attendance:
            return Response({"error": "No attendance found for this criteria"}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        records = attendance.records.all()

        if user.role.name == 'student':
            records = records.filter(student__user=user)

        serializer = AttendanceRecordSerializer(records, many=True)
        return Response(serializer.data)

class StudentAttendanceSummaryView(APIView):
    def get(self, request):
        academic_year_id = request.query_params.get('academic_year_id')
        student_id = request.query_params.get('student_id')
        subject_id = request.query_params.get('course_subject_id')

        # NEW: Date/Month filters
        month = request.query_params.get('month')
        year = request.query_params.get('year')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        # Resolve the student first (needed for per-student year resolution)
        user = request.user
        if not student_id:
            if user.role.name == 'student':
                # A student login without a linked Student row gets a clean
                # 400, not a 500 (RelatedObjectDoesNotExist).
                student = getattr(user, 'student_profile', None)
                if student is None:
                    return Response(
                        {"error": "No student profile is linked to this account"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            else:
                return Response({"error": "student_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            student = get_object_or_404(Student, pk=student_id)

        if not academic_year_id and user.role.name != 'student':
            # Staff reports default to the student's section year, falling
            # back to the current academic year. Student reports include all
            # tagged years unless the student explicitly selects one.
            fallback_year = AcademicYear.objects.filter(is_current=True).first()
            academic_year_id = resolve_student_academic_year_id(
                student, fallback_year.id if fallback_year else None
            )
            if not academic_year_id:
                return Response({"error": "No academic year found"}, status=status.HTTP_400_BAD_REQUEST)

        # Permission check
        if user.role.name == 'student' and student != getattr(user, 'student_profile', None):
             return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

        # Query attendance
        queryset = AttendanceRecord.objects.filter(student=student)
        if academic_year_id:
            queryset = queryset.filter(attendance__academic_year_id=academic_year_id)

        # NEW: Apply date/month filters
        if month and year:
            queryset = queryset.filter(attendance__date__month=month, attendance__date__year=year)
        if date_from:
            queryset = queryset.filter(attendance__date__gte=date_from)
        if date_to:
            queryset = queryset.filter(attendance__date__lte=date_to)

        selected_subject_id = None
        if subject_id:
            # Filter by the SUBJECT of the selected course subject so the
            # filter is twin-agnostic: the same Subject may exist as
            # multiple CourseSubject rows (one per course year) and
            # attendance may be tagged against any of them.
            selected_subject_id = CourseSubject.objects.filter(
                id=subject_id
            ).values_list('subject_id', flat=True).first()
            if selected_subject_id:
                queryset = queryset.filter(attendance__course_subject__subject_id=selected_subject_id)
            else:
                queryset = queryset.filter(attendance__course_subject_id=subject_id)

        summary = queryset.values(
            'attendance__course_subject__subject_id',
            'attendance__course_subject__subject__code',
            'attendance__course_subject__subject__name'
        ).annotate(
            total_classes=Count('id'),
            present_count=Count('id', filter=Q(status='present')),
            absent_count=Count('id', filter=Q(status='absent')),
            leave_count=Count('id', filter=Q(status__in=['leave', 'medical_leave'])),
        )

        # Aggregate map keyed by SUBJECT id - the same Subject can exist as
        # multiple CourseSubject rows (per course year) and attendance may be
        # tagged against any twin, so registered subjects match their
        # attendance at subject level. Untagged section-wide sessions
        # (subject None) are not surfaced.
        agg_map = {
            item['attendance__course_subject__subject_id']: item
            for item in summary
            if item['attendance__course_subject__subject_id'] is not None
        }

        def build_row(subject_id, code, name, is_elective, agg):
            total = agg['total_classes'] if agg else 0
            present = agg['present_count'] if agg else 0
            percentage = (present / total * 100) if total > 0 else None
            return {
                "subject_id": subject_id,
                "subject_code": code,
                "subject_name": name,
                "is_elective": is_elective,
                "total_classes": total,
                "present_count": present,
                "absent_count": agg['absent_count'] if agg else 0,
                "leave_count": agg['leave_count'] if agg else 0,
                "percentage": round(percentage, 2) if percentage is not None else None
            }

        # Merge in the student's registered subjects (mirrors My Subjects)
        # so every enrolled subject appears even with zero attendance
        from student.services import get_registered_subjects

        registered = get_registered_subjects(student)

        results = []
        if subject_id:
            # Single-subject view: only the requested subject's row
            for sub in registered:
                if str(sub['course_subject']) == str(subject_id):
                    results.append(build_row(
                        sub['subject_id'], sub['subject_code'],
                        sub['subject_name'], sub['is_elective'],
                        agg_map.get(sub['subject_id'])
                    ))
                    break
            else:
                # Selected course subject is not in the registered list -
                # surface its aggregated attendance directly (if any)
                agg = agg_map.get(selected_subject_id)
                if agg:
                    results.append(build_row(
                        selected_subject_id,
                        agg['attendance__course_subject__subject__code'],
                        agg['attendance__course_subject__subject__name'],
                        False, agg
                    ))
        else:
            for sub in registered:
                results.append(build_row(
                    sub['subject_id'], sub['subject_code'],
                    sub['subject_name'], sub['is_elective'],
                    agg_map.pop(sub['subject_id'], None)
                ))

            # Tagged attendance for subjects the student is not (yet)
            # registered for - surfaced so no attendance data is hidden.
            # Matched at subject level so twins never duplicate a row.
            if agg_map:
                leftover_subjects = SubjectMaster.objects.filter(
                    id__in=list(agg_map.keys())
                )
                for subj in leftover_subjects:
                    agg = agg_map.get(subj.id)
                    if agg:
                        results.append(build_row(
                            subj.id, subj.code, subj.name,
                            False, agg
                        ))

        overall_present = sum(r['present_count'] for r in results)
        overall_total = sum(r['total_classes'] for r in results)

        overall_percentage = (overall_present / overall_total * 100) if overall_total > 0 else 0
        
        return Response({
            "student_id": student.student_id,
            "student_name": student.user.get_full_name(),
            "subjects": results,
            "overall_percentage": round(overall_percentage, 2)
        })

def build_defaulter_entries(user, params):
    """Return ``(entries, threshold)`` for students below the attendance threshold.

    Shared by the defaulter list and the teacher-triggered defaulter WhatsApp
    alerts so both use exactly the same filters and percentage maths. ``params``
    can be ``request.query_params`` or ``request.data``.
    """
    # Get parameters with flexible naming
    academic_year_id = params.get('academic_year_id') or params.get('academic_year')
    academic_year_explicit = bool(academic_year_id)
    program_id = params.get('program')
    semester_id = params.get('course_year')
    section_id = params.get('section_id') or params.get('section')
    subject_id = params.get('course_subject_id') or params.get('subject')
    try:
        threshold = float(params.get('threshold', 75))
    except (TypeError, ValueError):
        threshold = 75.0

    # Default to current academic year if not provided
    if not academic_year_id:
        # Multiple institutions may each flag their own current year -
        # prefer one in the requester's institution, else any current year
        current_year = None
        if user.institution_id:
            current_year = AcademicYear.objects.filter(
                is_current=True, institution_id=user.institution_id
            ).first()
        if not current_year:
            current_year = AcademicYear.objects.filter(is_current=True).first()
        if current_year:
            academic_year_id = current_year.id
        else:
            # If no current year exists, use the latest academic year
            latest_year = AcademicYear.objects.order_by('-year').first()
            if latest_year:
                academic_year_id = latest_year.id

    # Build base query for students
    students_query = Student.objects.filter(is_active=True)

    # Apply filters
    if program_id:
        students_query = students_query.filter(current_section__course_year__program_id=program_id)
    if semester_id:
        students_query = students_query.filter(current_section__course_year_id=semester_id)
    if section_id:
        students_query = students_query.filter(current_section_id=section_id)

    # Apply language (elective) filter by subject code, e.g. HIN/KAN/SAN
    language = params.get('language')
    if language:
        students_query = students_query.filter(
            subject_registrations__course_subject__is_elective=True,
            subject_registrations__course_subject__subject__code=language,
        )

    # Faculty only see defaulters from their allocated sections/subjects
    if user.role and user.role.name == 'faculty':
        students_query = scope_students_for_faculty(user, students_query)

    students = students_query.select_related('user', 'current_section', 'current_section__course_year').distinct()

    defaulters = []
    for student in students:
        # When no year was explicitly requested, default to the student's
        # own section year (that is where their attendance is recorded)
        student_ay_id = academic_year_id if academic_year_explicit else resolve_student_academic_year_id(
            student, academic_year_id
        )

        # Get attendance records for this student in the academic year
        queryset = AttendanceRecord.objects.filter(
            student=student,
            attendance__academic_year_id=student_ay_id
        ) if student_ay_id else AttendanceRecord.objects.filter(student=student)

        # Apply subject filter if provided
        if subject_id:
            queryset = queryset.filter(attendance__course_subject__subject_id=subject_id)

        # Calculate attendance stats
        total = queryset.count()
        present = queryset.filter(status='present').count()
        absent = queryset.filter(status='absent').count()

        percentage = (present / total * 100) if total > 0 else 0

        # Only include if below threshold
        if percentage < threshold:
            # Format section name as Program-Year I-Section A
            section_name = None
            if student.current_section:
                section = student.current_section
                if hasattr(section, 'course_year') and section.course_year and section.course_year.program:
                    program = section.course_year.program.short_name or section.course_year.program.name
                    year_label = f"Year {section.course_year.year_number}" if section.course_year.year_number else ""
                    section_name = f"{program}-{year_label}-Section {section.name}" if year_label else f"{program}-Section {section.name}"
                else:
                    section_name = section.name

            defaulter_entry = {
                "id": student.id,
                "user_id": student.user_id,
                "student_id": student.student_id,
                "first_name": student.user.first_name,
                "last_name": student.user.last_name,
                "section_name": section_name,
                "total_classes": total,
                "present": present,
                "absent": absent,
                "percentage": round(percentage, 2),
            }

            # Add subject info if filtering by subject
            if subject_id:
                subject_name = queryset.values('attendance__course_subject__subject__name').first()
                if subject_name:
                    defaulter_entry["subject_name"] = subject_name.get('attendance__course_subject__subject__name', '')

            defaulters.append(defaulter_entry)

    return defaulters, threshold


class AttendanceDefaulterListView(APIView):
    def get(self, request):
        defaulters, _threshold = build_defaulter_entries(request.user, request.query_params)

        # Return paginated response format
        from django.core.paginator import Paginator
        try:
            page = int(request.query_params.get('page', 1))
        except (TypeError, ValueError):
            page = 1
        try:
            page_size = int(request.query_params.get('page_size', 25))
        except (TypeError, ValueError):
            page_size = 25

        paginator = Paginator(defaulters, page_size)
        page_data = paginator.get_page(page)

        result_list = list(page_data)

        return Response({
            "results": result_list,
            "page": page,
            "total_pages": paginator.num_pages,
            "count": len(defaulters)
        })


class AttendanceDefaulterNotifyView(APIView):
    """Send WhatsApp defaulter alerts to the students a teacher selects.

    The POST body carries the same filters as the defaulter list plus an
    explicit ``student_ids`` list (the checkboxes in the UI). Percentages and
    scope are recomputed server-side with :func:`build_defaulter_entries`, so a
    crafted request can never message a student who is above the threshold or
    outside the caller's faculty scope. One personalized notification is created
    per selected student (in-app + WhatsApp), matching the approved message set.
    """
    permission_classes = [IsSuperAdmin | IsHOD | IsAdminStaff | IsPrincipal | IsFaculty]

    def post(self, request):
        from utils.messages import attendance_defaulter_message
        from utils.notify import create_student_notification, run_parallel

        raw_ids = request.data.get('student_ids')
        if not isinstance(raw_ids, list):
            return Response(
                {'error': 'student_ids must be a list of student ids'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            selected_ids = {int(value) for value in raw_ids}
        except (TypeError, ValueError):
            return Response(
                {'error': 'student_ids must contain numeric ids'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not selected_ids:
            return Response(
                {'error': 'Select at least one student to notify.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        entries, threshold = build_defaulter_entries(request.user, request.data)
        selected_entries = [e for e in entries if e['id'] in selected_ids]
        if not selected_entries:
            return Response(
                {'error': 'None of the selected students are below the threshold '
                          'or within your scope.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        students = Student.objects.filter(
            id__in=[e['id'] for e in selected_entries]
        ).select_related('user')
        students_by_id = {student.id: student for student in students}

        subject_id = request.data.get('course_subject_id') or request.data.get('subject')
        subject_label = None
        if subject_id:
            subject_label = (
                SubjectMaster.objects.filter(id=subject_id)
                .values_list('name', flat=True)
                .first()
            )

        institution = get_current_institution()
        sent_by = request.user

        def make_job(entry):
            def job():
                student = students_by_id.get(entry['id'])
                if not student or not student.user_id:
                    return {'skipped': True}
                student_name = (
                    f"{student.user.first_name or ''} {student.user.last_name or ''}".strip()
                    or student.student_id
                )
                message = attendance_defaulter_message(
                    student_name,
                    entry['percentage'],
                    threshold,
                    subject_label=subject_label,
                    section_label=entry.get('section_name'),
                )
                notification = create_student_notification(
                    student,
                    title='Attendance Defaulter Alert',
                    message=message,
                    notification_type='attendance',
                    sent_by=sent_by,
                    priority='high',
                    whatsapp=True,
                    email=False,
                    whatsapp_template_name=whatsapp_templates.ATTENDANCE_DEFAULTER,
                    # attendance_defaulter body: "Dear {{1}}, your attendance
                    # is {{2}} as of {{3}}, which is below the minimum
                    # requirement of {{4}}."
                    whatsapp_template_params=[
                        student_name,
                        f"{entry.get('percentage', 0)}%",
                        str(timezone.now().date()),
                        f"{threshold}%",
                    ],
                )
                if not notification:
                    return {'skipped': True}
                return {'notification_id': notification.pk}
            return job

        notification_ids = []
        skipped = 0
        for result in run_parallel(institution, [make_job(e) for e in selected_entries]):
            if not result or result.get('skipped'):
                skipped += 1
            else:
                notification_ids.append(result['notification_id'])

        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='attendance',
            description=(
                f"Sent defaulter WhatsApp alerts to {len(notification_ids)} student(s) "
                f"below {threshold}% attendance."
            ),
            request=request,
        )

        return Response({
            'success': True,
            'count': len(notification_ids),
            'skipped': skipped,
            'threshold': threshold,
            'notification_ids': notification_ids,
        })

class AllStudentsAttendanceSummaryView(APIView):
    """
    Returns attendance summary for all students.
    For principal/super_admin/admin_staff: returns all students with optional filters.
    For faculty/hod: returns students from their accessible sections.
    """
    def get(self, request):
        user = request.user
        academic_year_id = request.query_params.get('academic_year_id')
        section_id = request.query_params.get('section_id')
        search_query = request.query_params.get('search', '')
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 50))

        # NEW: Date/Month filters
        month = request.query_params.get('month')
        year = request.query_params.get('year')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        # Build student queryset
        students_query = Student.objects.filter(is_active=True).select_related(
            'user', 'current_section', 'current_section__course_year__program__department'
        )

        # Apply search filter
        if search_query:
            students_query = students_query.filter(
                Q(user__first_name__icontains=search_query) |
                Q(user__last_name__icontains=search_query) |
                Q(student_id__icontains=search_query) |
                Q(user__email__icontains=search_query)
            )

        # Apply language (elective) filter by subject code, e.g. HIN/KAN/SAN
        language = request.query_params.get('language')
        if language:
            students_query = students_query.filter(
                subject_registrations__course_subject__is_elective=True,
                subject_registrations__course_subject__subject__code=language,
            ).distinct()

        # The Academic Year is the primary filter - it scopes the roster to
        # students whose section belongs to that academic year
        if academic_year_id:
            students_query = students_query.filter(
                current_section__course_year__academic_year_id=academic_year_id
            )

        # Department / Program filters
        department_id = request.query_params.get('department_id')
        program_id = request.query_params.get('program_id')
        if department_id:
            students_query = students_query.filter(
                current_section__course_year__program__department_id=department_id
            )
        if program_id:
            students_query = students_query.filter(
                current_section__course_year__program_id=program_id
            )
        if section_id:
            students_query = students_query.filter(current_section_id=section_id)

        # Apply role-based filtering
        if user.role.name == 'student':
            students_query = students_query.filter(user=user)
        elif user.role.name == 'faculty':
            # Faculty only see students they teach (section for core subjects,
            # registered students for electives)
            students_query = scope_students_for_faculty(user, students_query)
        elif user.role.name == 'hod':
            # HOD can see students in their department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                students_query = students_query.filter(
                    current_section__course_year__program__department=dept
                )
            else:
                students_query = students_query.none()

        # Paginate students
        paginator = Paginator(students_query, page_size)
        page_obj = paginator.get_page(page)
        students = list(page_obj.object_list)

        # If no academic year specified, get current academic year (used as a
        # fallback when a student has no section year to resolve from)
        academic_year_fallback_id = academic_year_id
        if not academic_year_fallback_id:
            current_year = AcademicYear.objects.filter(is_current=True).first()
            if current_year:
                academic_year_fallback_id = current_year.id

        # Build results
        results = []
        for student in students:
            # Default each student's year to their own section's academic year
            student_ay_id = academic_year_id or resolve_student_academic_year_id(
                student, academic_year_fallback_id
            )

            # Get attendance records for this student
            records_query = AttendanceRecord.objects.filter(
                student=student
            )

            if student_ay_id:
                records_query = records_query.filter(attendance__academic_year_id=student_ay_id)

            # NEW: Apply date/month filters
            if month and year:
                records_query = records_query.filter(attendance__date__month=month, attendance__date__year=year)
            if date_from:
                records_query = records_query.filter(attendance__date__gte=date_from)
            if date_to:
                records_query = records_query.filter(attendance__date__lte=date_to)

            # Calculate overall stats
            total_records = records_query.count()
            present_count = records_query.filter(status='present').count()
            absent_count = records_query.filter(status='absent').count()
            leave_count = records_query.filter(status__in=['leave', 'medical_leave']).count()

            overall_percentage = (present_count / total_records * 100) if total_records > 0 else 0

            # Get section info - Format as Program-Year I-Section A
            section_name = None
            program_name = None
            semester_name = None
            if student.current_section:
                section = student.current_section
                if hasattr(section, 'course_year') and section.course_year:
                    program = section.course_year.program
                    semester = section.course_year
                    if program:
                        program_name = program.name
                    if semester:
                        semester_name = f"Year {semester.year_number or ''}"
                    # Format full section name
                    section_name = f"{program.short_name or program.name}-{semester_name}-Section {section.name}" if program and semester_name else section.name
                else:
                    section_name = section.name

            results.append({
                'id': student.id,
                'student_id': student.student_id,
                'first_name': student.user.first_name,
                'last_name': student.user.last_name,
                'current_section_name': section_name,
                'program_name': program_name,
                'current_year_name': semester_name,
                'total_classes': total_records,
                'present_count': present_count,
                'absent_count': absent_count,
                'leave_count': leave_count,
                'overall_percentage': round(overall_percentage, 2),
                'status': 'Safe' if overall_percentage >= 75 else 'Defaulter'
            })

        # Sort by percentage (ascending - defaulters first)
        results.sort(key=lambda x: x['overall_percentage'])

        return Response({
            'results': results,
            'page': page,
            'total_pages': paginator.num_pages,
            'count': paginator.count,
            'academic_year_id': academic_year_id
        })

class MonthWiseAttendanceView(APIView):
    def get(self, request):
        student_id = request.query_params.get('student_id')
        raw_month = request.query_params.get('month')
        raw_year = request.query_params.get('year')
        academic_year_id = request.query_params.get('academic_year_id')

        if not all([student_id, raw_month, raw_year]):
            return Response({"error": "student_id, month, and year are required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            year = int(raw_year)
            month = int(raw_month)
        except (TypeError, ValueError):
            return Response({"error": "month and year must be integers"}, status=status.HTTP_400_BAD_REQUEST)
        if not (1 <= month <= 12) or not (1900 <= year <= 2100):
            return Response({"error": "invalid month or year"}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        student = get_object_or_404(Student, pk=student_id)

        if user.role.name == 'student' and student != getattr(user, 'student_profile', None):
             return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

        # Build the query with optional academic year filter
        records_query = AttendanceRecord.objects.filter(
            student=student,
            attendance__date__year=year,
            attendance__date__month=month
        )

        # The selected calendar month and year identify the student's
        # attendance dates. A student's section year can differ from the
        # academic year stored on an attendance session, so only apply that
        # filter when it was explicitly requested.
        if academic_year_id:
            records_query = records_query.filter(attendance__academic_year_id=academic_year_id)
        elif user.role.name != 'student':
            student_ay_id = resolve_student_academic_year_id(student)
            if student_ay_id:
                records_query = records_query.filter(attendance__academic_year_id=student_ay_id)

        records = records_query.values('attendance__date', 'status')

        data = {str(r['attendance__date']): r['status'] for r in records}
        return Response(data)

class FacultyAttendanceSummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        academic_year_id = request.query_params.get('academic_year_id')
        department_id = request.query_params.get('department_id')

        faculty_users = CustomUser.objects.filter(
            role__name='faculty', is_active=True
        ).select_related('employee_profile__department', 'employee_profile__designation')

        # Scope to the current institution (platform admin with no
        # institution context sees all institutions)
        current_institution = get_current_institution()
        if current_institution:
            faculty_users = faculty_users.filter(institution=current_institution)

        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                faculty_users = faculty_users.filter(employee_profile__department=dept)
            else:
                faculty_users = faculty_users.none()
        elif user.role.name == 'principal' and department_id:
            faculty_users = faculty_users.filter(employee_profile__department_id=department_id)
        elif user.role.name not in ['super_admin', 'hod', 'principal']:
            return Response({"error": "Access denied. HOD or Principal role required."}, status=status.HTTP_403_FORBIDDEN)

        academic_year = None
        if academic_year_id:
            academic_year = AcademicYear.objects.filter(id=academic_year_id).first()
        else:
            academic_year = AcademicYear.objects.filter(is_current=True).first()

        results = []
        for faculty in faculty_users:
            sessions_query = Attendance.objects.filter(faculty=faculty)
            if academic_year:
                sessions_query = sessions_query.filter(academic_year=academic_year)

            total_sessions = sessions_query.count()
            records_query = AttendanceRecord.objects.filter(attendance__in=sessions_query)

            total_records = records_query.count()
            present_count = records_query.filter(status__in=['present', 'late']).count()
            absent_count = records_query.filter(status='absent').count()
            leave_count = records_query.filter(status__in=['leave', 'medical_leave']).count()

            avg_attendance = round((present_count / total_records * 100), 2) if total_records > 0 else 0

            dept_name = 'N/A'
            dept_code = 'N/A'
            designation = 'N/A'
            if hasattr(faculty, 'employee_profile') and faculty.employee_profile:
                if faculty.employee_profile.department:
                    dept_name = faculty.employee_profile.department.name
                    dept_code = faculty.employee_profile.department.code
                if faculty.employee_profile.designation:
                    designation = faculty.employee_profile.designation.title

            results.append({
                'faculty_id': faculty.id,
                'faculty_name': faculty.get_full_name() or faculty.username,
                'email': faculty.email,
                'department': dept_name,
                'department_code': dept_code,
                'designation': designation,
                'total_sessions': total_sessions,
                'total_records': total_records,
                'present_count': present_count,
                'absent_count': absent_count,
                'leave_count': leave_count,
                'avg_attendance': avg_attendance,
                'status': 'Good' if avg_attendance >= 75 else 'Warning' if avg_attendance >= 50 else 'Critical'
            })

        results.sort(key=lambda x: x['avg_attendance'])

        return Response({
            'results': results,
            'academic_year_id': academic_year.id if academic_year else None,
            'total_faculty': len(results)
        })


class FacultyMarkDailyAttendanceView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsFaculty]

    def get(self, request):
        today = timezone.now().date()
        current_year = AcademicYear.objects.filter(is_current=True).first()

        existing = FacultyDailyAttendance.objects.filter(
            faculty=request.user,
            date=today
        ).first()

        if existing:
            serializer = FacultyDailyAttendanceSerializer(existing)
            return Response(serializer.data)

        return Response({
            'date': today.isoformat(),
            'status': 'not_marked',
            'academic_year': current_year.id if current_year else None,
            'academic_year_year': current_year.year if current_year else None
        })

    def post(self, request):
        # Get date from request or use today
        attendance_date_str = request.data.get('date')
        if attendance_date_str:
            try:
                attendance_date = timezone.datetime.strptime(attendance_date_str, '%Y-%m-%d').date()
            except ValueError:
                return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            attendance_date = timezone.now().date()

        # Validate that the date is today's date only
        today = timezone.now().date()
        if attendance_date != today:
            return Response({'error': 'You can only mark attendance for today\'s date'}, status=status.HTTP_400_BAD_REQUEST)

        attendance_status = request.data.get('status', 'present')
        time_in = request.data.get('time_in')
        time_out = request.data.get('time_out')
        remarks = request.data.get('remarks', '')

        # Get academic year for the attendance date
        current_year = AcademicYear.objects.filter(is_current=True).first()
        if not current_year:
            return Response({'error': 'No active academic year'}, status=status.HTTP_400_BAD_REQUEST)

        attendance, created = FacultyDailyAttendance.objects.update_or_create(
            faculty=request.user,
            date=attendance_date,
            defaults={
                'status': attendance_status,
                'academic_year': current_year,
                'marked_by': request.user,
                'time_in': time_in,
                'time_out': time_out,
                'remarks': remarks
            }
        )

        serializer = FacultyDailyAttendanceSerializer(attendance)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )


class FacultyDailyAttendanceListView(generics.ListAPIView):
    """
    API endpoint for faculty to view their daily attendance history
    """
    permission_classes = [permissions.IsAuthenticated, IsFaculty]
    serializer_class = FacultyDailyAttendanceSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['date', 'academic_year', 'status']

    def get_queryset(self):
        queryset = FacultyDailyAttendance.objects.filter(
            faculty=self.request.user
        ).select_related('academic_year', 'marked_by')

        # Date range filtering
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')

        if date_from:
            queryset = queryset.filter(date__gte=date_from)
        if date_to:
            queryset = queryset.filter(date__lte=date_to)

        return queryset.order_by('-date')


class DailyAttendanceSummaryView(APIView):
    """
    Returns daily attendance summary for all students.
    Shows attendance status for a specific date along with overall attendance data.
    """
    def get(self, request):
        date = request.query_params.get('date')
        section_id = request.query_params.get('section_id')
        academic_year_id = request.query_params.get('academic_year_id')
        department_id = request.query_params.get('department_id')
        program_id = request.query_params.get('program_id')
        if not date:
            return Response({"error": "date parameter is required (format: YYYY-MM-DD)"}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user

        # Build base student query
        students_query = Student.objects.filter(is_active=True).select_related(
            'user', 'current_section', 'current_section__course_year__program'
        )

        # Apply section filter if provided
        if section_id:
            students_query = students_query.filter(current_section_id=section_id)

        # The Academic Year is the primary filter - it scopes the roster to
        # students whose section belongs to that academic year
        if academic_year_id:
            students_query = students_query.filter(
                current_section__course_year__academic_year_id=academic_year_id
            )

        # Department / Program filters
        if department_id:
            students_query = students_query.filter(
                current_section__course_year__program__department_id=department_id
            )
        if program_id:
            students_query = students_query.filter(
                current_section__course_year__program_id=program_id
            )

        # Apply language (elective) filter by subject code, e.g. HIN/KAN/SAN
        language = request.query_params.get('language')
        if language:
            students_query = students_query.filter(
                subject_registrations__course_subject__is_elective=True,
                subject_registrations__course_subject__subject__code=language,
            ).distinct()

        # Role-based filtering
        if user.role.name == 'student':
            students_query = students_query.filter(user=user)
        elif user.role.name == 'faculty':
            # Faculty only see students they teach (section for core subjects,
            # registered students for electives)
            students_query = scope_students_for_faculty(user, students_query)
        elif user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                students_query = students_query.filter(
                    current_section__course_year__program__department=dept
                )
            else:
                students_query = students_query.none()

        students = students_query.order_by('student_id')

        # Staff reports default to the globally current academic year.
        # Student calendars are selected by calendar month/year; applying the
        # global default can hide their entries when the section/session is
        # tagged with a different academic-year record.
        if not academic_year_id and user.role.name != 'student':
            current_year = AcademicYear.objects.filter(is_current=True).first()
            if current_year:
                academic_year_id = current_year.id

        # A student can have several subject sessions the same day (one per
        # subject). The report shows a SINGLE status per student - the one that
        # was most recently updated (a faculty edit to `absent` therefore wins
        # over an older session), instead of collapsing them with `.first()`.
        day_records = (
            AttendanceRecord.objects.filter(
                student_id__in=students.values('id'),
                attendance__date=date,
            ).order_by('student_id', '-updated_at')
        )
        latest_status_by_student = {}
        for record in day_records:
            if record.student_id not in latest_status_by_student:
                latest_status_by_student[record.student_id] = record.status

        # Build results
        results = []
        for student in students:
            daily_status = latest_status_by_student.get(student.id, 'not_marked')

            # Get overall attendance stats for the academic year
            overall_records = AttendanceRecord.objects.filter(student=student)
            student_ay_id = academic_year_id
            if not student_ay_id and user.role.name != 'student':
                student_ay_id = resolve_student_academic_year_id(student)
            if student_ay_id:
                overall_records = overall_records.filter(attendance__academic_year_id=student_ay_id)

            total_classes = overall_records.count()
            present_count = overall_records.filter(status='present').count()
            absent_count = overall_records.filter(status='absent').count()
            leave_count = overall_records.filter(status__in=['leave', 'medical_leave']).count()

            overall_percentage = (present_count / total_classes * 100) if total_classes > 0 else 0

            # Format section name as Program-Year I-Section A
            section_name = None
            if student.current_section:
                section = student.current_section
                if section.course_year and section.course_year.program:
                    program = section.course_year.program.short_name or section.course_year.program.name
                    year_label = f"Year {section.course_year.year_number}" if section.course_year.year_number else ""
                    section_name = f"{program}-{year_label}-Section {section.name}" if year_label else f"{program}-Section {section.name}"
                else:
                    section_name = section.name

            results.append({
                'id': student.id,
                'student_id': student.student_id,
                'roll_number': student.roll_number or student.student_id,
                'first_name': student.user.first_name,
                'last_name': student.user.last_name,
                'section_name': section_name,
                'program_name': student.current_section.course_year.program.short_name if student.current_section and student.current_section.course_year else None,
                'daily_status': daily_status,
                'overall_total_classes': total_classes,
                'overall_present': present_count,
                'overall_absent': absent_count,
                'overall_leave': leave_count,
                'overall_percentage': round(overall_percentage, 2)
            })

        # Counters for the summary cards, based on each student's single
        # displayed status ("not_marked" = no session that day).
        stats = {
            'total': len(results),
            'present': 0,
            'absent': 0,
            'leave': 0,
            'late': 0,
            'not_marked': 0,
        }
        for row in results:
            status_value = row['daily_status']
            if status_value == 'present':
                stats['present'] += 1
            elif status_value == 'absent':
                stats['absent'] += 1
            elif status_value in ('leave', 'medical_leave'):
                stats['leave'] += 1
            elif status_value == 'late':
                stats['late'] += 1
            else:
                stats['not_marked'] += 1

        return Response({
            'date': date,
            'results': results,
            'stats': stats,
            'total_students': len(results),
            'academic_year_id': academic_year_id
        })


def collapse_students_by_phone(students):
    """Drop students whose WhatsApp inbox already appeared earlier in ``students``.

    A student without their own mobile falls back to a parent's number, so
    several accounts can share one inbox. Sending each of them a personalized
    report would deliver the same phone N near-identical messages in one run,
    so only the first student per phone is kept. The order of ``students`` is
    preserved.
    """
    from utils.whatsapp import get_user_phone, normalize_phone

    seen = set()
    unique = []
    for student in students:
        user = getattr(student, 'user', None)
        phone = get_user_phone(user) if user is not None else None
        if phone:
            key = normalize_phone(phone) or str(phone).strip()
            if key in seen:
                continue
            seen.add(key)
        unique.append(student)
    return unique


def _month_stats_for_student(student, year, month, academic_year_id):
    """Return the attendance stats for one student over a calendar month.

    Shared by the monthly report and the attendance WhatsApp notify flow so the
    numbers always agree. ``percentage`` is rounded to 2 dp. Returns a dict with
    total_classes / present / absent / leave / percentage.
    """
    import calendar

    num_days = calendar.monthrange(year, month)[1]
    month_start = f"{year}-{month:02d}-01"
    month_end = f"{year}-{month:02d}-{num_days:02d}"

    records = AttendanceRecord.objects.filter(
        student=student,
        attendance__date__gte=month_start,
        attendance__date__lte=month_end,
    )
    if academic_year_id:
        records = records.filter(attendance__academic_year_id=academic_year_id)

    total_classes = records.count()
    present_count = records.filter(status='present').count()
    absent_count = records.filter(status='absent').count()
    leave_count = records.filter(status__in=['leave', 'medical_leave']).count()
    percentage = (present_count / total_classes * 100) if total_classes > 0 else 0

    return {
        'total_classes': total_classes,
        'present': present_count,
        'absent': absent_count,
        'leave': leave_count,
        'percentage': round(percentage, 2),
    }


class MonthlyAttendanceReportView(APIView):
    """
    Returns monthly attendance data for all students for PDF export.
    Shows detailed daily attendance for each day of the month.
    """
    def get(self, request):
        from django.db.models import F
        from datetime import datetime
        import calendar

        year = int(request.query_params.get('year'))
        month = int(request.query_params.get('month'))
        section_id = request.query_params.get('section_id')
        academic_year_id = request.query_params.get('academic_year_id')
        department_id = request.query_params.get('department_id')
        program_id = request.query_params.get('program_id')

        if not all([year, month]):
            return Response({"error": "year and month parameters are required"}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user

        # Build student query
        students_query = Student.objects.filter(is_active=True).select_related(
            'user', 'current_section', 'current_section__course_year__program'
        )

        # Apply section filter
        if section_id:
            students_query = students_query.filter(current_section_id=section_id)

        # The Academic Year is the primary filter - it scopes the roster to
        # students whose section belongs to that academic year
        if academic_year_id:
            students_query = students_query.filter(
                current_section__course_year__academic_year_id=academic_year_id
            )

        # Department / Program filters
        if department_id:
            students_query = students_query.filter(
                current_section__course_year__program__department_id=department_id
            )
        if program_id:
            students_query = students_query.filter(
                current_section__course_year__program_id=program_id
            )

        # Apply language (elective) filter by subject code, e.g. HIN/KAN/SAN
        language = request.query_params.get('language')
        if language:
            students_query = students_query.filter(
                subject_registrations__course_subject__is_elective=True,
                subject_registrations__course_subject__subject__code=language,
            ).distinct()

        # Role-based filtering
        if user.role.name == 'student':
            students_query = students_query.filter(user=user)
        elif user.role.name == 'faculty':
            # Faculty only see students they teach (section for core subjects,
            # registered students for electives)
            students_query = scope_students_for_faculty(user, students_query)
        elif user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                students_query = students_query.filter(
                    current_section__course_year__program__department=dept
                )
            else:
                students_query = students_query.none()

        students = students_query.distinct().order_by('student_id')

        # Get academic year if not provided
        if not academic_year_id and user.role.name != 'student':
            current_year = AcademicYear.objects.filter(is_current=True).first()
            if current_year:
                academic_year_id = current_year.id

        # Get days in month
        num_days = calendar.monthrange(year, month)[1]
        days_in_month = list(range(1, num_days + 1))
        month_start = f"{year}-{month:02d}-01"
        month_end = f"{year}-{month:02d}-{num_days:02d}"

        # A student can have several subject sessions the same day. For each
        # (student, date) the report shows a SINGLE status - the record that
        # was most recently updated - so a later faculty edit (e.g. `absent`)
        # wins over an older session. Fetched in one pass to avoid per-day
        # queries on large sections.
        latest_status = {}
        month_records = (
            AttendanceRecord.objects.filter(
                student_id__in=students.values('id'),
                attendance__date__gte=month_start,
                attendance__date__lte=month_end,
            )
            .select_related('attendance')
            .order_by('student_id', 'attendance__date', '-updated_at')
        )
        if academic_year_id:
            month_records = month_records.filter(
                attendance__academic_year_id=academic_year_id
            )
        for record in month_records:
            key = (record.student_id, record.attendance.date)
            if key not in latest_status:
                latest_status[key] = record.status

        # Build results with daily attendance
        results = []
        for student in students:
            # Build daily attendance dict for this student
            daily_attendance = {}
            for day in days_in_month:
                date_value = datetime(year, month, day).date()
                daily_attendance[f"{year}-{month:02d}-{day:02d}"] = (
                    latest_status.get((student.id, date_value), 'not_marked')
                )

            # Get overall stats for the month
            month_stats = _month_stats_for_student(student, year, month, academic_year_id)

            total_classes = month_stats['total_classes']
            present_count = month_stats['present']
            absent_count = month_stats['absent']
            leave_count = month_stats['leave']
            overall_percentage = month_stats['percentage']

            # Format section name as Program-Year I-Section A
            section_name = None
            if student.current_section:
                section = student.current_section
                if section.course_year and section.course_year.program:
                    program = section.course_year.program.short_name or section.course_year.program.name
                    year_label = f"Year {section.course_year.year_number}" if section.course_year.year_number else ""
                    section_name = f"{program}-{year_label}-Section {section.name}" if year_label else f"{program}-Section {section.name}"
                else:
                    section_name = section.name

            results.append({
                'id': student.id,
                'student_id': student.student_id,
                'roll_number': student.roll_number or student.student_id,
                'first_name': student.user.first_name,
                'last_name': student.user.last_name,
                'section_name': section_name,
                'program_name': student.current_section.course_year.program.short_name if student.current_section and student.current_section.course_year else None,
                'daily_attendance': daily_attendance,
                'month_stats': {
                    'total_classes': total_classes,
                    'present': present_count,
                    'absent': absent_count,
                    'leave': leave_count,
                    'percentage': round(overall_percentage, 2)
                }
            })

        # Get month name
        month_name = calendar.month_name[month]

        return Response({
            'year': year,
            'month': month,
            'month_name': month_name,
            'days_in_month': days_in_month,
            'results': results,
            'total_students': len(results),
            'academic_year_id': academic_year_id
        })


class MonthlyAttendanceNotifyView(APIView):
    """Send each student their monthly attendance percentage over WhatsApp.

    Button-driven endpoint: called explicitly by the UI (per-student button or
    bulk). One personalized Notification is created per student (in-app +
    WhatsApp) so the message carries the student's own percentage. Supports a
    single ``student_id`` or the same section/program/department filters as the
    monthly report (bulk). Work is parallelized and each request is capped at
    ``MAX_BATCH`` students to stay within request timeouts; bulk callers page
    through results with ``limit`` / ``offset``.

    Idempotent per month: a student who already received this month's report is
    skipped unless ``force`` is set, so a retry after a timed-out request (or a
    double click) never double-sends. The per-student button passes ``force``.
    """
    permission_classes = [IsSuperAdmin | IsHOD | IsAdminStaff | IsPrincipal]
    # Keep each request short: WhatsApp/FCM calls are parallelized below, but a
    # small batch bounds the worst case so the reverse proxy never times out.
    MAX_BATCH = 10

    def post(self, request):
        import calendar
        from utils.messages import attendance_month_message
        from utils.notify import (
            create_student_notification,
            notification_recipient_ids,
            run_parallel,
        )

        params = request.data
        try:
            year = int(params.get('year'))
            month = int(params.get('month'))
        except (TypeError, ValueError):
            return Response(
                {'error': 'year and month are required'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not (1 <= month <= 12):
            return Response({'error': 'month must be between 1 and 12'}, status=status.HTTP_400_BAD_REQUEST)

        academic_year_id = params.get('academic_year_id')
        section_id = params.get('section_id')
        department_id = params.get('department_id')
        program_id = params.get('program_id')
        student_id = params.get('student_id')

        try:
            limit = int(params.get('limit', 20))
        except (TypeError, ValueError):
            limit = 20
        try:
            offset = int(params.get('offset', 0))
        except (TypeError, ValueError):
            offset = 0
        limit = max(1, min(limit, self.MAX_BATCH))
        offset = max(0, offset)

        students_query = Student.objects.filter(is_active=True).select_related(
            'user', 'current_section', 'current_section__course_year__program'
        )
        if student_id:
            students_query = students_query.filter(id=student_id)
        if section_id:
            students_query = students_query.filter(current_section_id=section_id)
        if academic_year_id:
            students_query = students_query.filter(
                current_section__course_year__academic_year_id=academic_year_id
            )
        if department_id:
            students_query = students_query.filter(
                current_section__course_year__program__department_id=department_id
            )
        if program_id:
            students_query = students_query.filter(
                current_section__course_year__program_id=program_id
            )

        if not academic_year_id:
            current_year = AcademicYear.objects.filter(is_current=True).first()
            if current_year:
                academic_year_id = current_year.id

        total = students_query.distinct().count()
        page = list(
            students_query.distinct().order_by('student_id')[offset:offset + limit]
        )
        # Several students can share one phone (a student without a personal
        # mobile falls back to a parent's number). Collapse them so one inbox
        # gets a single report per operation instead of one message per account.
        kept = collapse_students_by_phone(page)
        kept_user_ids = {s.user_id for s in kept if s.user_id}

        month_name = calendar.month_name[month]
        report_title = f"Attendance Report: {month_name} {year}"
        force = str(params.get('force', '')).lower() in ('1', 'true', 'yes', 'on')

        # Idempotency: a retry after a timed-out request (or a double-click)
        # would otherwise re-send every report. Skip students who already got
        # this exact month's report unless the caller explicitly forces.
        already_sent = set()
        if not force:
            already_sent = notification_recipient_ids('attendance', report_title)

        institution = get_current_institution()
        sent_by = request.user

        def make_job(student):
            def job():
                # Collapsed duplicate (shares a phone with an earlier student).
                if not student.user_id or student.user_id not in kept_user_ids:
                    return {'skipped': True}
                if student.user_id in already_sent:
                    return {'skipped': True}
                stats = _month_stats_for_student(student, year, month, academic_year_id)
                if not stats['total_classes']:
                    return {'skipped': True}
                student_name = (
                    f"{student.user.first_name or ''} {student.user.last_name or ''}".strip()
                    or student.student_id
                )
                message = attendance_month_message(student_name, month_name, year, stats)
                notification = create_student_notification(
                    student,
                    title=report_title,
                    message=message,
                    notification_type='attendance',
                    sent_by=sent_by,
                    priority='medium',
                    whatsapp=True,
                    email=False,
                    force=True,
                    whatsapp_template_name=whatsapp_templates.ATTENDANCE_MONTHLY_REPORT,
                    # attendance_monthly_report body: "Monthly attendance for
                    # {{1}} ({{2}} {{3}}): {{4}}% attendance." The template
                    # renders the % sign itself; {{4}} stays numeric.
                    whatsapp_template_params=[
                        student_name,
                        month_name,
                        str(year),
                        str(round(stats.get('percentage', 0), 2)),
                    ],
                )
                if not notification:
                    return {'skipped': True}
                return {'notification_id': notification.pk}
            return job

        notification_ids = []
        skipped = 0
        for result in run_parallel(institution, [make_job(s) for s in page]):
            if not result or result.get('skipped'):
                skipped += 1
            else:
                notification_ids.append(result['notification_id'])

        next_offset = offset + len(page)
        return Response({
            'success': True,
            'year': year,
            'month': month,
            'month_name': month_name,
            'count': len(notification_ids),
            'skipped': skipped,
            'notification_ids': notification_ids,
            'total': total,
            'next_offset': next_offset,
            'done': next_offset >= total,
            'forced': force,
        })


class FacultyDailyAttendanceSummaryView(APIView):
    """
    Returns daily attendance summary for all faculty.
    For super_admin/principal: returns all faculty with optional filters.
    For faculty: returns only their own attendance.
    """
    def get(self, request):
        date = request.query_params.get('date')
        academic_year_id = request.query_params.get('academic_year_id')
        department_id = request.query_params.get('department_id')
        search_query = request.query_params.get('search', '')

        if not date:
            return Response({"error": "date parameter is required (format: YYYY-MM-DD)"}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user

        # Build base faculty query
        faculty_query = CustomUser.objects.filter(
            role__name='faculty',
            is_active=True
        ).select_related(
            'employee_profile__department',
            'employee_profile__designation'
        )

        # Scope to the current institution (platform admin with no
        # institution context sees all institutions)
        current_institution = get_current_institution()
        if current_institution:
            faculty_query = faculty_query.filter(institution=current_institution)

        # Apply search filter
        if search_query and (user.role.name in ['super_admin', 'admin_staff', 'principal']):
            faculty_query = faculty_query.filter(
                Q(first_name__icontains=search_query) |
                Q(last_name__icontains=search_query) |
                Q(email__icontains=search_query) |
                Q(username__icontains=search_query)
            )

        # Apply department filter
        if department_id and (user.role.name in ['super_admin', 'admin_staff', 'principal']):
            faculty_query = faculty_query.filter(employee_profile__department_id=department_id)

        # Faculty can only see themselves
        if user.role.name == 'faculty':
            faculty_query = faculty_query.filter(id=user.id)
        elif user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                faculty_query = faculty_query.filter(employee_profile__department=dept)
            else:
                faculty_query = faculty_query.none()

        faculty_list = faculty_query.order_by('employee_profile__employee_id')

        # Get academic year if not provided
        if not academic_year_id:
            current_year = AcademicYear.objects.filter(is_current=True).first()
            if current_year:
                academic_year_id = current_year.id

        # Build results
        results = []
        for faculty in faculty_list:
            # Get daily attendance record
            daily_attendance = FacultyDailyAttendance.objects.filter(
                faculty=faculty,
                date=date
            ).first()

            daily_status = daily_attendance.status if daily_attendance else 'not_marked'
            time_in = daily_attendance.time_in if daily_attendance else None
            time_out = daily_attendance.time_out if daily_attendance else None

            # Get overall stats for the academic year
            overall_query = FacultyDailyAttendance.objects.filter(faculty=faculty)
            if academic_year_id:
                overall_query = overall_query.filter(academic_year_id=academic_year_id)

            total_days = overall_query.count()
            present_count = overall_query.filter(status='present').count()
            half_day_count = overall_query.filter(status='half_day').count()
            absent_count = overall_query.filter(status='absent').count()
            leave_count = overall_query.filter(status='on_leave').count()

            # Calculate percentage (half day counts as 0.5)
            effective_present = present_count + (half_day_count * 0.5)
            overall_percentage = (effective_present / total_days * 100) if total_days > 0 else 0

            # Get department and designation info
            dept_name = 'N/A'
            designation = 'N/A'
            emp_id = 'N/A'

            if hasattr(faculty, 'employee_profile') and faculty.employee_profile:
                if faculty.employee_profile.department:
                    dept_name = faculty.employee_profile.department.name
                if faculty.employee_profile.designation:
                    designation = faculty.employee_profile.designation.title
                emp_id = faculty.employee_profile.employee_id or '-'

            results.append({
                'faculty_id': emp_id,
                'faculty_name': faculty.get_full_name() or faculty.username,
                'email': faculty.email,
                'department': dept_name,
                'designation': designation,
                'daily_status': daily_status,
                'time_in': time_in.strftime('%H:%M') if time_in else None,
                'time_out': time_out.strftime('%H:%M') if time_out else None,
                'overall_total': total_days,
                'overall_present': present_count,
                'overall_absent': absent_count,
                'overall_leave': leave_count,
                'overall_percentage': round(overall_percentage, 2)
            })

        return Response({
            'date': date,
            'results': results,
            'total_faculty': len(results),
            'academic_year_id': academic_year_id
        })


class FacultyMonthlyAttendanceReportView(APIView):
    """
    Returns monthly attendance data for all faculty for PDF export.
    Shows detailed daily attendance for each day of the month.
    """
    def get(self, request):
        from django.db.models import F
        from datetime import datetime
        import calendar

        year = int(request.query_params.get('year'))
        month = int(request.query_params.get('month'))
        academic_year_id = request.query_params.get('academic_year_id')
        department_id = request.query_params.get('department_id')

        if not all([year, month]):
            return Response({"error": "year and month parameters are required"}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user

        # Build faculty query
        faculty_query = CustomUser.objects.filter(
            role__name='faculty',
            is_active=True
        ).select_related(
            'employee_profile__department',
            'employee_profile__designation'
        )

        # Scope to the current institution (platform admin with no
        # institution context sees all institutions)
        current_institution = get_current_institution()
        if current_institution:
            faculty_query = faculty_query.filter(institution=current_institution)

        # Apply department filter
        if department_id and (user.role.name in ['super_admin', 'admin_staff', 'principal']):
            faculty_query = faculty_query.filter(employee_profile__department_id=department_id)

        # Faculty can only see themselves
        if user.role.name == 'faculty':
            faculty_query = faculty_query.filter(id=user.id)
        elif user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                faculty_query = faculty_query.filter(employee_profile__department=dept)
            else:
                faculty_query = faculty_query.none()

        faculty_list = faculty_query.order_by('employee_profile__employee_id')

        # Get academic year if not provided
        if not academic_year_id:
            current_year = AcademicYear.objects.filter(is_current=True).first()
            if current_year:
                academic_year_id = current_year.id

        # Get days in month
        num_days = calendar.monthrange(year, month)[1]
        days_in_month = list(range(1, num_days + 1))

        # Build results with daily attendance
        results = []
        for faculty in faculty_list:
            # Build daily attendance dict for this faculty
            daily_attendance = {}
            for day in days_in_month:
                date_str = f"{year}-{month:02d}-{day:02d}"
                att_record = FacultyDailyAttendance.objects.filter(
                    faculty=faculty,
                    date=date_str
                ).first()

                if att_record:
                    daily_attendance[date_str] = att_record.status
                else:
                    daily_attendance[date_str] = 'not_marked'

            # Get overall stats for the month
            month_start = f"{year}-{month:02d}-01"
            month_end = f"{year}-{month:02d}-{num_days:02d}"

            month_records = FacultyDailyAttendance.objects.filter(
                faculty=faculty,
                date__gte=month_start,
                date__lte=month_end
            )

            total_days = month_records.count()
            present_count = month_records.filter(status='present').count()
            absent_count = month_records.filter(status='absent').count()
            leave_count = month_records.filter(status='on_leave').count()
            half_day_count = month_records.filter(status='half_day').count()

            effective_present = present_count + (half_day_count * 0.5)
            percentage = (effective_present / total_days * 100) if total_days > 0 else 0

            # Get employee info
            emp_id = 'N/A'
            if hasattr(faculty, 'employee_profile') and faculty.employee_profile:
                emp_id = faculty.employee_profile.employee_id or '-'

            results.append({
                'faculty_id': emp_id,
                'faculty_name': faculty.get_full_name() or faculty.username,
                'daily_attendance': daily_attendance,
                'month_stats': {
                    'total_classes': total_days,
                    'present': present_count,
                    'absent': absent_count,
                    'leave': leave_count,
                    'half_day': half_day_count,
                    'percentage': round(percentage, 2)
                }
            })

        # Get month name
        month_name = calendar.month_name[month]

        return Response({
            'year': year,
            'month': month,
            'month_name': month_name,
            'days_in_month': days_in_month,
            'results': results,
            'total_faculty': len(results),
            'academic_year_id': academic_year_id
        })
