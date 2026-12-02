from rest_framework import generics, permissions, status, filters, serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from datetime import datetime, time
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg.utils import swagger_auto_schema
from config.pagination import CustomPageNumberPagination
from .models import ExamType, ExamSchedule, HallTicket, SeatingArrangement, InvigilatorAssignment, MarksEntry
from .serializers import (
    ExamTypeSerializer, ExamScheduleListSerializer, ExamScheduleDetailSerializer,
    ExamScheduleCreateUpdateSerializer, HallTicketSerializer, SeatingArrangementSerializer,
    InvigilatorAssignmentSerializer, MarksEntryListSerializer, MarksEntryCreateSerializer,
    MarksEntryBulkCreateSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal, IsSuperAdminOrHODOrAdminStaffOrPrincipal, IsSuperAdminOrHODOrAdminStaffOrPrincipalOrFaculty, IsSuperAdminOrHODOrPrincipal, IsSuperAdminOrPrincipal
from audit.utils import create_audit_log
from academic.models import CourseSubject, Section
from student.models import Student
from student.services import filter_students_for_course_subject
from utils.whatsapp_templates import EXAM_SCHEDULE, EXAM_MARKS_VERIFIED
import random
import logging

logger = logging.getLogger(__name__)


def _send_email_for_notification(notification):
    """Best-effort auto-send of a notification over email. Never raises."""
    from utils.notify import send_email_auto
    return send_email_auto(notification)


def _exam_schedule_target_user_ids(schedule):
    """Student user ids who should learn about this exam schedule.

    Elective subjects are only taken by registered students, so the cohort is
    filtered by registration (with approved ElectiveSelection as fallback).
    """
    if schedule.section:
        students_qs = schedule.section.students.filter(user__role__name='student', is_active=True)
        # Include promoted students whose section was cleared but who belong
        # to the schedule's course year (see assign_section_for_year in promotion).
        students_qs = students_qs | Student.objects.filter(
            current_section__isnull=True, current_year=schedule.course_year,
            user__role__name='student', is_active=True
        )
    elif schedule.course_year:
        students_qs = schedule.course_year.program.student_set.filter(
            user__role__name='student', is_active=True, current_year=schedule.course_year
        )
    else:
        students_qs = Student.objects.none()
    return list(
        filter_students_for_course_subject(
            students_qs, schedule.course_subject, schedule.academic_year
        ).values_list('user_id', flat=True)
    )


def _exam_schedule_venue(schedule):
    classroom = getattr(schedule, 'classroom', None)
    if not classroom:
        return None
    venue = classroom.room_number
    if getattr(classroom, 'building', None):
        venue = f"{venue}, {classroom.building}"
    return venue


def _exam_schedule_section_label(schedule):
    section = getattr(schedule, 'section', None)
    if not section:
        return None
    try:
        program = section.course_year.program
        program_name = program.short_name or program.name
        year_number = section.course_year.year_number
        if year_number:
            return f"{program_name}-Year {year_number}-Section {section.name}"
        return f"{program_name}-Section {section.name}"
    except Exception:
        return section.name


def _notify_exam_schedule(schedule, user, kind='scheduled'):
    """Notify students about a scheduled/rescheduled/cancelled exam.

    Sends in-app + email only. WhatsApp is button-driven only via the
    "Send on WhatsApp" button (ExamScheduleNotifyView). Returns the
    created Notification, or None when there are no target students. Never
    raises on send failures.
    """
    from notification.models import Notification
    from utils.messages import exam_schedule_message

    target_students = _exam_schedule_target_user_ids(schedule)
    if not target_students:
        return None

    subject_name = schedule.course_subject.subject.name
    exam_type_name = schedule.exam_type.name if schedule.exam_type else None

    if kind == 'cancelled':
        title = f"Exam Cancelled: {subject_name}"
        type_suffix = f" ({exam_type_name})" if exam_type_name else ""
        message = (
            f"The exam for {subject_name}{type_suffix} on {schedule.exam_date} "
            "has been cancelled. Please check the portal for the revised schedule."
        )
    else:
        title = f"Exam {'Rescheduled' if kind == 'rescheduled' else 'Schedule'}: {subject_name}"
        message = exam_schedule_message(
            subject_name,
            exam_type_name,
            schedule.exam_date,
            schedule.start_time,
            end_time=schedule.end_time,
            venue=_exam_schedule_venue(schedule),
            section_label=_exam_schedule_section_label(schedule),
        )

    notification = Notification.objects.create(
        title=title,
        message=message,
        notification_type='exam',
        priority='high',
        sent_by=user,
        target_users=target_students,
        sent_at=timezone.now(),
    )
    _send_email_for_notification(notification)
    return notification

def auto_update_exam_statuses():
    """Automatically transition exam schedule statuses based on the
    current date/time:

    - scheduled/in_progress -> completed when exam date + end time has passed
    - scheduled -> in_progress while the exam window is running
      (start time <= now < end time on the exam date)

    Cancelled schedules are never touched. This runs lazily on exam
    schedule API reads so no cron/celery worker is required.
    """
    from django.db.models import Q

    try:
        now = timezone.localtime()
        today = now.date()
        current_time = now.time()

        # Exams fully finished: exam date already passed, or exam date is
        # today and the end time has passed
        finished_q = Q(exam_date__lt=today) | Q(exam_date=today, end_time__lt=current_time)
        completed_count = ExamSchedule.objects.filter(
            finished_q, status__in=['scheduled', 'in_progress']
        ).update(status='completed', updated_at=timezone.now())

        # Exams currently running (today, between start and end time)
        in_progress_q = Q(exam_date=today, start_time__lte=current_time, end_time__gt=current_time)
        in_progress_count = ExamSchedule.objects.filter(
            in_progress_q, status='scheduled'
        ).update(status='in_progress', updated_at=timezone.now())

        return completed_count, in_progress_count
    except Exception:
        # Never break the API request because of the auto-transition
        return 0, 0

class ExamTypeListCreateView(generics.ListCreateAPIView):
    queryset = ExamType.objects.all()
    serializer_class = ExamTypeSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrPrincipal()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save()
        create_audit_log(user=self.request.user, action='CREATE', module='exam_type', description=f"Created exam type {serializer.data['code']}", request=self.request)

class ExamTypeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ExamType.objects.all()
    serializer_class = ExamTypeSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrPrincipal()]
        return [permissions.IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        from django.db.models import ProtectedError

        instance = self.get_object()

        # ExamSchedule references ExamType via a PROTECT FK - refuse deletion
        # with a clear message instead of an unhandled ProtectedError (500).
        schedule_count = instance.schedules.count()
        if schedule_count > 0:
            return Response(
                {
                    'detail': f'Cannot delete exam type "{instance.code}" because it is used by {schedule_count} exam schedule(s). Delete or reassign those schedules first.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {'detail': 'Cannot delete this exam type because it is referenced by existing exam schedules.'},
                status=status.HTTP_400_BAD_REQUEST
            )

class ExamScheduleListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['exam_type', 'course_year', 'course_subject', 'section', 'academic_year', 'status']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return ExamScheduleCreateUpdateSerializer
        return ExamScheduleListSerializer

    def get_queryset(self):
        user = self.request.user
        try:
            auto_update_exam_statuses()
        except Exception as e:
            logger.error(f"Error auto-updating exam statuses: {e}")
        
        try:
            queryset = ExamSchedule.objects.all().select_related(
                'exam_type',
                'course_subject__subject',
                'section',
                'classroom',
                'course_year__program',
                'academic_year'
            ).order_by('-created_at', '-id')

            if user.role.name in ['super_admin', 'admin_staff', 'principal']:
                base_queryset = queryset
            elif user.role.name == 'hod':
                dept = None
                if hasattr(user, 'employee_profile') and user.employee_profile:
                    dept = user.employee_profile.department
                if not dept and hasattr(user, 'headed_department'):
                    dept = user.headed_department
                if dept:
                    base_queryset = queryset.filter(course_year__program__department=dept)
                else:
                    base_queryset = queryset.none()
            elif user.role.name == 'faculty':
                try:
                    base_queryset = queryset.filter(course_subject__faculty_allocations__faculty=user).distinct()
                except Exception as e:
                    logger.error(f"Error fetching exam schedules for faculty {user.id}: {e}")
                    base_queryset = queryset.none()
            elif user.role.name == 'student':
                student_profile = getattr(user, 'student_profile', None)
                if student_profile:
                    # Filter by current section, but also include course_year as backup
                    # This handles cases where section might not be correctly set after promotion
                    if student_profile.current_section:
                        base_queryset = queryset.filter(
                            Q(section=student_profile.current_section)
                            | Q(section__isnull=True, course_year=student_profile.current_year)
                        )
                    elif student_profile.current_year:
                        # Fallback to current_year if section is not set
                        base_queryset = queryset.filter(course_year=student_profile.current_year)
                    else:
                        base_queryset = ExamSchedule.objects.none()

                    # Elective exams are only relevant to students who registered
                    # for that elective; hide schedules for other electives.
                    base_queryset = self._filter_electives_for_student(base_queryset, student_profile)
                else:
                    base_queryset = ExamSchedule.objects.none()
            else:
                base_queryset = ExamSchedule.objects.none()

            # Apply program filter from query params
            program_id = self.request.query_params.get('program')
            if program_id:
                base_queryset = base_queryset.filter(course_year__program_id=program_id)

            return base_queryset
        except Exception as e:
            logger.error(f"Unexpected error in ExamScheduleListCreateView.get_queryset for user {user.id}: {e}")
            return ExamSchedule.objects.none()

    @staticmethod
    def _filter_electives_for_student(queryset, student_profile):
        """Keep core-subject schedules plus only those elective schedules the
        student is registered for (approved ElectiveSelection as legacy
        fallback)."""
        from django.db.models import Q
        from student.models import StudentSubjectRegistration
        from enrollment.models import ElectiveSelection

        registered_course_subject_ids = list(
            StudentSubjectRegistration.objects.filter(
                student=student_profile,
                course_subject__is_elective=True,
            ).values_list('course_subject_id', flat=True)
        )
        registered_course_subject_ids += list(
            ElectiveSelection.objects.filter(
                student=student_profile,
                is_approved=True,
                chosen_elective_subject__is_elective=True,
            ).values_list('chosen_elective_subject_id', flat=True)
        )

        return queryset.filter(
            Q(course_subject__is_elective=False) |
            Q(course_subject_id__in=registered_course_subject_ids)
        )

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return ExamScheduleCreateUpdateSerializer
        return ExamScheduleListSerializer

    def perform_create(self, serializer):
        user = self.request.user
        if user.role.name == 'hod':
            course_year = serializer.validated_data.get('course_year')
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if course_year.program.department != dept:
                raise permissions.exceptions.PermissionDenied("You can only schedule exams for your department.")
        elif user.role.name not in ['super_admin', 'admin_staff', 'principal']:
            raise permissions.exceptions.PermissionDenied("Access denied.")

        schedule = serializer.save(created_by=user)
        create_audit_log(user=user, action='CREATE', module='exam_schedule', description=f"Scheduled exam {schedule}", request=self.request)

        # Notify the affected students (in-app + email only; WhatsApp is
        # button-driven via ExamScheduleNotifyView).
        notification = _notify_exam_schedule(schedule, user)
        self._exam_notification_id = notification.pk if notification else None

    def create(self, request, *args, **kwargs):
        """Expose the exam notification id so the UI can offer a re-send."""
        self._exam_notification_id = None
        response = super().create(request, *args, **kwargs)
        if self._exam_notification_id and hasattr(response, 'data'):
            response.data['notification_id'] = self._exam_notification_id
        return response


class ExamScheduleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ExamSchedule.objects.all().select_related(
        'exam_type',
        'course_subject__subject',
        'section',
        'classroom',
        'course_year__program__department',
        'academic_year'
    )

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHODOrAdminStaffOrPrincipalOrFaculty()]
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return ExamScheduleCreateUpdateSerializer
        return ExamScheduleDetailSerializer

    def retrieve(self, request, *args, **kwargs):
        auto_update_exam_statuses()
        return super().retrieve(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        user = request.user
        instance = self.get_object()

        # HOD and Faculty have department restrictions
        if user.role.name in ['hod', 'faculty']:
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if instance.course_year.program.department != dept:
                return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

        # Time-aware status validation: status cannot jump ahead of the
        # exam's actual schedule. Uses the NEW date/time values when the
        # same PATCH also reschedules the exam.
        if 'status' in request.data:
            new_status = request.data.get('status')
            if new_status in ('completed', 'in_progress'):
                exam_date = request.data.get('exam_date') or instance.exam_date
                start_time = request.data.get('start_time') or instance.start_time
                end_time = request.data.get('end_time') or instance.end_time
                try:
                    exam_start = datetime.combine(
                        datetime.strptime(str(exam_date), '%Y-%m-%d').date(),
                        start_time if isinstance(start_time, time) else datetime.strptime(str(start_time), '%H:%M:%S').time(),
                        tzinfo=timezone.get_current_timezone()
                    )
                    exam_end = datetime.combine(
                        datetime.strptime(str(exam_date), '%Y-%m-%d').date(),
                        end_time if isinstance(end_time, time) else datetime.strptime(str(end_time), '%H:%M:%S').time(),
                        tzinfo=timezone.get_current_timezone()
                    )
                except (TypeError, ValueError):
                    return Response(
                        {"error": "Invalid exam date/time values."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                now = timezone.localtime()
                if new_status == 'completed' and now < exam_end:
                    return Response(
                        {"error": f"Cannot mark as Completed - the exam ends at "
                                  f"{exam_end.strftime('%d %b %Y, %I:%M %p')}. Status can only be changed after the exam end time."},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                if new_status == 'in_progress' and now < exam_start:
                    return Response(
                        {"error": f"Cannot mark as In Progress - the exam starts at "
                                  f"{exam_start.strftime('%d %b %Y, %I:%M %p')}."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

        # Super Admin, Admin Staff, and Principal can update any exam schedule
        before = (
            instance.exam_date, instance.start_time, instance.end_time,
            instance.classroom_id, instance.status,
        )
        response = super().update(request, *args, **kwargs)

        # Notify students when an exam is rescheduled or cancelled (not for the
        # automatic in_progress/completed transitions handled on reads).
        try:
            updated = ExamSchedule.objects.get(pk=instance.pk)
            after = (
                updated.exam_date, updated.start_time, updated.end_time,
                updated.classroom_id, updated.status,
            )
            if after != before and updated.status not in ('completed', 'in_progress'):
                kind = None
                if updated.status == 'cancelled' and before[4] != 'cancelled':
                    kind = 'cancelled'
                elif after[:4] != before[:4]:
                    kind = 'rescheduled'
                if kind:
                    notification = _notify_exam_schedule(updated, user, kind)
                    if notification and hasattr(response, 'data'):
                        response.data['notification_id'] = notification.pk
        except ExamSchedule.DoesNotExist:
            pass

        return response

    def destroy(self, request, *args, **kwargs):
        """Handle deletion with proper error messages for protected related records"""
        from django.db.models import ProtectedError
        from examination.models import HallTicket, MarksEntry, SeatingArrangement, InvigilatorAssignment
        from result.models import Result

        instance = self.get_object()

        # Check for related records before attempting deletion
        related_records = []

        hall_tickets_count = HallTicket.objects.filter(exam_schedule=instance).count()
        if hall_tickets_count > 0:
            related_records.append(f"{hall_tickets_count} hall ticket(s)")

        marks_entries_count = MarksEntry.objects.filter(exam_schedule=instance).count()
        if marks_entries_count > 0:
            related_records.append(f"{marks_entries_count} marks entr(y/ies)")

        seating_count = SeatingArrangement.objects.filter(exam_schedule=instance).count()
        if seating_count > 0:
            related_records.append(f"{seating_count} seating arrangement(s)")

        invigilators_count = InvigilatorAssignment.objects.filter(exam_schedule=instance).count()
        if invigilators_count > 0:
            related_records.append(f"{invigilators_count} invigilator assignment(s)")

        results_count = Result.objects.filter(exam_schedule=instance).count()
        if results_count > 0:
            related_records.append(f"{results_count} result(s)")

        if related_records:
            return Response(
                {
                    "error": "Cannot delete this exam schedule because it has related records.",
                    "detail": "Please delete the following related records first:",
                    "related_records": related_records
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # No related records, proceed with deletion
        try:
            response = super().destroy(request, *args, **kwargs)
            create_audit_log(
                user=request.user,
                action='DELETE',
                module='exam_schedule',
                description=f"Deleted exam schedule {instance}",
                request=request
            )
            return response
        except ProtectedError as e:
            return Response(
                {
                    "error": "Cannot delete this exam schedule due to protected related records.",
                    "detail": str(e)
                },
                status=status.HTTP_400_BAD_REQUEST
            )


class ExamScheduleStudentsView(APIView):
    """Return the students eligible to attend this exam schedule.

    Used by the marks-entry screen so marks are only recorded for the
    students who actually sit the exam. Core subjects: the whole
    section/course year. Elective subjects: only students registered for
    that elective (approved ElectiveSelection as legacy fallback).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        schedule = get_object_or_404(
            ExamSchedule.objects.select_related(
                'course_subject__subject', 'section', 'course_year', 'academic_year'
            ),
            pk=pk
        )

        if schedule.section:
            students = Student.objects.filter(
                Q(current_section=schedule.section)
                | Q(current_section__isnull=True, current_year=schedule.course_year),
                is_active=True,
            )
        else:
            students = Student.objects.filter(
                current_year=schedule.course_year,
                is_active=True,
            )

        students = filter_students_for_course_subject(
            students, schedule.course_subject, schedule.academic_year
        )

        data = [
            {
                'id': s.id,
                'student_id': s.student_id,
                'roll_number': s.roll_number,
                'first_name': s.user.first_name,
                'last_name': s.user.last_name,
            }
            for s in students.select_related('user').order_by('student_id')
        ]
        return Response(data)


class ExamScheduleNotifyView(APIView):
    """Re-send the exam schedule notification (in-app + WhatsApp + email).

    Creates a fresh Notification for the eligible students and auto-sends it.
    Used by the "Send on WhatsApp" button on the exam schedule details modal.
    """
    permission_classes = [IsSuperAdminOrHODOrAdminStaffOrPrincipal]

    def post(self, request, pk):
        schedule = get_object_or_404(
            ExamSchedule.objects.select_related(
                'exam_type', 'course_subject__subject', 'section',
                'course_year', 'classroom', 'academic_year',
            ),
            pk=pk,
        )

        notification = _notify_exam_schedule(schedule, request.user, 'scheduled')
        if not notification:
            return Response(
                {'error': 'No students found for this exam schedule.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from utils.notify import resend_whatsapp_forced
        exam_type_name = schedule.exam_type.name if schedule.exam_type else 'Exam'
        subject_name = schedule.course_subject.subject.name
        date_str = str(schedule.exam_date) if schedule.exam_date else ''
        time_str = schedule.start_time.strftime('%I:%M %p') if schedule.start_time else ''
        venue = _exam_schedule_venue(schedule) or 'TBA'
        result = resend_whatsapp_forced(
            notification,
            template_name=EXAM_SCHEDULE,
            template_params=[exam_type_name, subject_name, date_str, time_str, venue],
        )
        return Response({
            'success': True,
            'notification_id': notification.pk,
            'students': len(notification.target_users or []),
            'whatsapp': result,
        })


class HallTicketGenerateView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    def get(self, request, section_id=None):
        """Debug endpoint to check students in a section"""
        from academic.models import Section

        data = {
            "all_sections": [],
            "students_count_by_section": {},
            "sample_students": []
        }

        # Get all sections
        all_sections = Section.objects.all()[:10]
        for sec in all_sections:
            data["all_sections"].append({
                "id": sec.id,
                "name": sec.name,
                "course_year": sec.course_year.name if sec.course_year else None
            })
            count = Student.objects.filter(current_section=sec).count()
            data["students_count_by_section"][sec.name] = count

        # Get sample students with their section info
        sample_students = Student.objects.all()[:10]
        for s in sample_students:
            data["sample_students"].append({
                "student_id": s.student_id,
                "name": f"{s.user.first_name or ''} {s.user.last_name or ''}".strip(),
                "current_section": s.current_section.name if s.current_section else None,
                "current_section_id": s.current_section_id,
                "is_active": s.is_active,
                "status": s.status
            })

        return Response(data)

    @transaction.atomic
    def post(self, request):
        schedule_id = request.data.get('exam_schedule') or request.data.get('exam_schedule_id')

        if not schedule_id:
            return Response(
                {
                    "error": "exam_schedule or exam_schedule_id is required"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        schedule = get_object_or_404(
            ExamSchedule,
            id=schedule_id
        )

        # Debug logging
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"HallTicketGenerateView: schedule_id={schedule_id}")
        logger.info(f"HallTicketGenerateView: schedule.section={schedule.section}")
        logger.info(f"HallTicketGenerateView: schedule.course_year={schedule.course_year}")

        if schedule.section:
            students = Student.objects.filter(current_section=schedule.section)
            logger.info(f"HallTicketGenerateView: students.count={students.count()}")

            # Debug: Show all students with their sections
            all_students = Student.objects.all()[:5]
            for s in all_students:
                logger.info(f"Student: {s.student_id}, current_section={s.current_section}, current_section_id={s.current_section_id if hasattr(s, 'current_section_id') else 'N/A'}")

            if not students.exists():
                # Get more debug info
                section_students = Student.objects.filter(current_section_id=schedule.section_id)
                logger.info(f"HallTicketGenerateView: section_students (by id) count={section_students.count()}")

                # Check if there are any students at all
                total_students = Student.objects.count()
                logger.info(f"HallTicketGenerateView: total students in database={total_students}")

                # Check if section exists
                from academic.models import Section
                section_exists = Section.objects.filter(id=schedule.section_id).exists()
                logger.info(f"HallTicketGenerateView: section exists={section_exists}, section_id={schedule.section_id}")

                return Response(
                    {
                        "error": f"No students found in Section {schedule.section.name} (ID: {schedule.section_id}). "
                                f"Please ensure students are enrolled in this section before generating hall tickets.",
                        "debug": {
                            "schedule_section_id": schedule.section_id,
                            "schedule_section_name": schedule.section.name,
                            "total_students_in_db": total_students,
                            "students_in_section": students.count()
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            students = Student.objects.filter(current_section__course_year=schedule.course_year)
            if not students.exists():
                return Response(
                    {
                        "error": f"No students found in {schedule.course_year}. "
                                f"Please ensure students are enrolled in sections under this course year before generating hall tickets."
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

        pruned_count = 0

        # Elective exams are only for students who registered for that elective;
        # core-subject exams keep the whole section/course-year attending.
        if schedule.course_subject.is_elective:
            students = filter_students_for_course_subject(
                students, schedule.course_subject, schedule.academic_year
            )

            subject_name = schedule.course_subject.subject.name
            if not students.exists():
                return Response(
                    {
                        "error": f"No students registered for elective '{subject_name}' in this "
                                f"{'section' if schedule.section else 'course year'}. Hall tickets can only be "
                                f"generated for students enrolled in this elective."
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Self-healing regeneration: drop tickets/seatings of students who
            # are no longer registered for this elective
            stale_tickets = HallTicket.objects.filter(exam_schedule=schedule).exclude(
                student__in=students
            )
            if stale_tickets.exists():
                pruned_count = stale_tickets.count()
                SeatingArrangement.objects.filter(
                    exam_schedule=schedule,
                    student__in=stale_tickets.values('student_id'),
                ).delete()
                stale_tickets.delete()

        count = 0
        existing_count = 0
        error_count = 0
        seat_counter = 1

        students = students.order_by('student_id')

        for student in students:
            try:
                ht_number = f"HT-{schedule.academic_year.start_date.year}-{schedule.id}-{student.id}"
                seat_number = f"Seat-{seat_counter:03d}"

                ticket, created = HallTicket.objects.get_or_create(
                    student=student,
                    exam_schedule=schedule,
                    defaults={
                        'hall_ticket_number': ht_number,
                        'classroom': schedule.classroom,
                        'seat_number': seat_number
                    }
                )
                if created:
                    count += 1
                    if not ticket.seat_number:
                        ticket.seat_number = seat_number
                        ticket.save()
                else:
                    existing_count += 1

                # Seatings require a classroom; without one the ticket is still
                # valid and seats can be assigned later from the seating page
                if schedule.classroom:
                    SeatingArrangement.objects.update_or_create(
                        exam_schedule=schedule,
                        student=student,
                        defaults={
                            'hall_ticket': ticket,
                            'classroom': schedule.classroom,
                            'seat_number': ticket.seat_number or seat_number
                        }
                    )
            except Exception as e:
                error_count += 1
                print(f"Error creating hall ticket for student {student.id}: {e}")
            seat_counter += 1

        create_audit_log(user=request.user, action='CREATE', module='hall_ticket', description=f"Generated {count} hall tickets for {schedule}", request=request)

        message = f"Successfully generated {count} hall tickets."
        if existing_count > 0:
            message += f" {existing_count} tickets already existed."
        if pruned_count > 0:
            message += f" {pruned_count} ineligible ticket(s) removed."
        if error_count > 0:
            message += f" {error_count} tickets failed to create."

        return Response({"message": message, "created": count, "existing": existing_count, "pruned": pruned_count, "errors": error_count})

class HallTicketListView(generics.ListAPIView):
    serializer_class = HallTicketSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'exam_schedule', 'hall_ticket_number']
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'student':
            return HallTicket.objects.select_related(
                'student__user', 'exam_schedule__exam_type',
                'exam_schedule__course_subject__subject', 'exam_schedule__section',
                'classroom'
            ).filter(student__user=user)
        return HallTicket.objects.select_related(
            'student__user', 'exam_schedule__exam_type',
            'exam_schedule__course_subject__subject', 'exam_schedule__section',
            'classroom'
        ).all()

class HallTicketDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        ticket = get_object_or_404(HallTicket, pk=pk)
        if request.user.role.name == 'student' and ticket.student.user != request.user:
             return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
             
        serializer = HallTicketSerializer(ticket)
        return Response(serializer.data)

class SeatingArrangementCreateView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    @transaction.atomic
    def post(self, request):
        schedule_id = request.data.get('exam_schedule') or request.data.get('exam_schedule_id')
        arrangements = request.data.get('arrangements', [])
        
        schedule = get_object_or_404(ExamSchedule, id=schedule_id)
        
        created_count = 0
        for arr in arrangements:
            student = get_object_or_404(Student, student_id=arr['student_id'])
            seating, _ = SeatingArrangement.objects.update_or_create(
                exam_schedule=schedule,
                student=student,
                defaults={
                    'classroom_id': arr['classroom_id'],
                    'seat_number': arr['seat_number']
                }
            )
            if seating.hall_ticket:
                seating.hall_ticket.seat_number = seating.seat_number
                seating.hall_ticket.classroom_id = arr.get('classroom_id')
                seating.hall_ticket.save()
            created_count += 1
            
        create_audit_log(user=request.user, action='CREATE', module='seating_arrangement', description=f"Created {created_count} seating arrangements", request=request)
        return Response({"message": f"Created {created_count} arrangements."})

class SeatingArrangementListView(generics.ListAPIView):
    serializer_class = SeatingArrangementSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['exam_schedule', 'classroom']
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        user = self.request.user
        language = self.request.query_params.get('language')
        if user.role.name == 'student':
            queryset = SeatingArrangement.objects.filter(student__user=user)
        else:
            queryset = SeatingArrangement.objects.select_related(
                'student__user', 'classroom', 'exam_schedule__exam_type',
                'exam_schedule__course_subject__subject', 'exam_schedule__section'
            ).all()
        if language:
            queryset = queryset.filter(
                student__subject_registrations__course_subject__is_elective=True,
                student__subject_registrations__course_subject__subject__code=language,
            ).distinct()
        return queryset

    def paginate_queryset(self, queryset):
        if self.paginator is None:
            self.paginator = CustomPageNumberPagination()
        self.paginator.page_size = 100
        return super().paginate_queryset(queryset)

class InvigilatorAssignmentListCreateView(generics.ListCreateAPIView):
    queryset = InvigilatorAssignment.objects.all()
    serializer_class = InvigilatorAssignmentSerializer
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsHOD() | IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

class MarksEntryListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['exam_schedule', 'student', 'status']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsFaculty() | IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return MarksEntryCreateSerializer
        return MarksEntryListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = MarksEntry.objects.all().select_related(
            'student__user', 'exam_schedule__exam_type',
            'exam_schedule__course_subject__subject', 'exam_schedule__section', 'entered_by'
        ).order_by('-entered_at', '-id')

        if user.role.name == 'student':
            return queryset.filter(student__user=user, status='approved')
        if user.role.name == 'faculty':
            return queryset.filter(exam_schedule__course_subject__faculty_allocations__faculty=user).distinct()
        if user.role.name == 'hod':
            return queryset.filter(exam_schedule__course_year__program__department__hod=user)
        return queryset
class MarksEntryBulkCreateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin]

    @swagger_auto_schema(request_body=MarksEntryBulkCreateSerializer)
    def post(self, request):
        logger.info(f'Marks bulk create request from user {request.user.id}: {request.data}')
        serializer = MarksEntryBulkCreateSerializer(data=request.data, context={'request': request})
        try:
            serializer.is_valid(raise_exception=True)
            logger.info(f'Marks bulk create validation passed for user {request.user.id}')
        except Exception as e:
            logger.error(f'Marks bulk create validation failed for user {request.user.id}: {str(e)}')
            raise
        
        try:
            entries = serializer.save()
            create_audit_log(user=request.user, action='CREATE', module='marks_entry', description=f"Bulk created {len(entries)} marks", request=request)
        except serializers.ValidationError as e:
            # Let DRF handle validation errors as 400
            logger.error(f'Marks bulk create validation error for user {request.user.id}: {str(e)}')
            raise
        except Exception as e:  # noqa: BLE001 - never leak an HTML 500 to the app
            logger.exception(f'Marks bulk create failed for user {request.user.id}: {str(e)}')
            return Response({"detail": "Could not save marks. If a mark exceeds the exam's maximum or a student is absent with a score, correct it and retry."}, status=500)
        return Response({"message": f"Successfully created {len(entries)} marks entries."})


class MarksEntryBulkUpdateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin]

    @swagger_auto_schema(request_body=MarksEntryBulkCreateSerializer)
    def put(self, request):
        # The serializer upserts via update_or_create, so a "bulk update" is
        # the same payload through the same serializer (was `self.post()`,
        # which raised AttributeError — this class has no post()).
        logger.info(f'Marks bulk update request from user {request.user.id}: {request.data}')
        serializer = MarksEntryBulkCreateSerializer(data=request.data, context={'request': request})
        try:
            serializer.is_valid(raise_exception=True)
            logger.info(f'Marks bulk update validation passed for user {request.user.id}')
        except Exception as e:
            logger.error(f'Marks bulk update validation failed for user {request.user.id}: {str(e)}')
            raise
        
        try:
            entries = serializer.save()
            create_audit_log(user=request.user, action='UPDATE', module='marks_entry', description=f"Bulk updated {len(entries)} marks", request=request)
        except serializers.ValidationError as e:
            # Let DRF handle validation errors as 400
            logger.error(f'Marks bulk update validation error for user {request.user.id}: {str(e)}')
            raise
        except Exception as e:  # noqa: BLE001 - never leak an HTML 500 to the app
            logger.exception(f'Marks bulk update failed for user {request.user.id}: {str(e)}')
            return Response({"detail": "Could not save marks. If a mark exceeds the exam's maximum or a student is absent with a score, correct it and retry."}, status=500)
        return Response({"message": f"Successfully updated {len(entries)} marks entries."})
    
def notify_marks_verified(request, entries_qs):
    """Create in-app + email notifications for verified/approved marks.

    WhatsApp is deliberately NOT auto-sent. The notification row is returned
    to the UI so the "Send Marks WhatsApp" button can send it on demand using
    the approved Meta template. Failures never bubble up to the API response.
    """
    notification_ids = []
    try:
        from utils.messages import exam_marks_message
        from utils.notify import create_student_notification

        entries = entries_qs.select_related(
            'student__user',
            'exam_schedule__exam_type',
            'exam_schedule__course_subject__subject',
        ).exclude(student__user_id=None)

        for entry in entries:
            student = entry.student
            schedule = entry.exam_schedule
            if not schedule or not student:
                continue
            subject_name = schedule.course_subject.subject.name
            exam_type = schedule.exam_type
            student_name = student.user.get_full_name() or student.student_id
            max_marks = schedule.max_marks if schedule else None
            message = exam_marks_message(
                student_name,
                subject_name,
                exam_type.name if exam_type else None,
                entry.marks_obtained,
                max_marks=max_marks,
                status=entry.get_status_display(),
                is_absent=entry.is_absent,
            )
            notification = create_student_notification(
                student,
                title=f'Marks Published: {subject_name}',
                message=message,
                notification_type='exam',
                sent_by=request.user,
                priority='medium',
                whatsapp=False,
                email=True,
                whatsapp_template_name=EXAM_MARKS_VERIFIED,
                # exam_marks_verified body: "Hello {{1}}, your marks for
                # {{2}} ({{3}}) have been published. Marks: {{4}}.
                # Status: {{5}}."
                whatsapp_template_params=[
                    student_name,
                    subject_name,
                    exam_type.name if exam_type else 'Exam',
                    (
                        'Absent' if entry.is_absent
                        else (
                            f"{entry.marks_obtained}/{max_marks}"
                            if entry.marks_obtained is not None and max_marks
                            else str(entry.marks_obtained if entry.marks_obtained is not None else 'N/A')
                        )
                    ),
                    entry.get_status_display() if hasattr(entry, 'get_status_display') else 'Verified',
                ],
            )
            if notification:
                notification_ids.append(notification.pk)
    except Exception:
        logger.exception("Failed to notify verified marks")
    return notification_ids


class MarksEntryVerifyView(APIView):
    # HOD, AdminStaff, Principal, and Super Admin can verify/approve
    permission_classes = [IsHOD | IsSuperAdmin | IsAdminStaff | IsPrincipal]

    def post(self, request):
        entry_ids = request.data.get('marks_entry_ids', [])
        schedule_id = request.data.get('exam_schedule_id')

        if schedule_id:
            entries = MarksEntry.objects.filter(exam_schedule_id=schedule_id, status='entered')
        else:
            entries = MarksEntry.objects.filter(id__in=entry_ids, status='entered')

        # Snapshot the affected entries before the update flips their status
        affected_ids = list(entries.values_list('id', flat=True))

        # Directly approve instead of verify
        count = entries.update(status='approved', approved_by=request.user, approved_at=timezone.now())
        notification_ids = notify_marks_verified(request, MarksEntry.objects.filter(id__in=affected_ids))
        create_audit_log(user=request.user, action='UPDATE', module='marks_entry', description=f"Verified {count} marks entries", request=request)
        return Response({"message": f"Approved {count} entries.", "notification_ids": notification_ids})


class MarksEntryApproveView(APIView):
    permission_classes = [IsSuperAdmin | IsPrincipal | IsAdminStaff]

    def post(self, request):
        entry_ids = request.data.get('marks_entry_ids', [])
        schedule_id = request.data.get('exam_schedule_id')

        if schedule_id:
            entries = MarksEntry.objects.filter(exam_schedule_id=schedule_id, status__in=['entered', 'verified'])
        else:
            entries = MarksEntry.objects.filter(id__in=entry_ids, status__in=['entered', 'verified'])

        # Snapshot the affected entries before the update flips their status
        affected_ids = list(entries.values_list('id', flat=True))

        count = entries.update(status='approved', approved_by=request.user, approved_at=timezone.now())
        notification_ids = notify_marks_verified(request, MarksEntry.objects.filter(id__in=affected_ids))
        create_audit_log(user=request.user, action='UPDATE', module='marks_entry', description=f"Approved {count} marks entries", request=request)
        return Response({"message": f"Approved {count} entries.", "notification_ids": notification_ids})

class MarksEntryRejectView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin]

    def post(self, request):
        entry_ids = request.data.get('marks_entry_ids', [])
        remarks = request.data.get('remarks', '')
        entries = MarksEntry.objects.filter(id__in=entry_ids)
        count = entries.update(status='rejected', remarks=remarks)
        return Response({"message": f"Rejected {count} entries."})

from django.db.models import Q
from assignment.models import Assignment, AssignmentSubmission

class UnifiedMarksVerificationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role.name not in ['hod', 'super_admin', 'admin_staff', 'principal', 'faculty']:
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

        dept = None
        is_faculty = user.role.name == 'faculty'
        if user.role.name == 'hod':
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if not dept:
                from academic.models import Department
                dept = Department.objects.filter(hod=user, is_active=True).first()

        exam_marks_queryset = MarksEntry.objects.all().select_related(
            'student__user', 'exam_schedule__exam_type', 'exam_schedule__course_subject__subject',
            'exam_schedule__course_subject__course_year__program__department',
            'exam_schedule__course_subject__course_year__academic_year',
        )

        if dept:
            exam_marks_queryset = exam_marks_queryset.filter(
                exam_schedule__course_year__program__department=dept
            )

        # Faculty only see marks for their allocated subjects (read-only)
        if is_faculty:
            exam_marks_queryset = exam_marks_queryset.filter(
                exam_schedule__course_subject__faculty_allocations__faculty=user
            ).distinct()

        assignment_marks_queryset = AssignmentSubmission.objects.filter(
            status='evaluated'
        ).select_related(
            'assignment__course_subject__subject',
            'assignment__course_subject__course_year__program__department',
            'assignment__course_subject__course_year__academic_year',
            'student__user'
        )

        if dept:
            assignment_marks_queryset = assignment_marks_queryset.filter(
                assignment__course_subject__course_year__program__department=dept
            )

        # Faculty only see marks for their own assignments (read-only)
        if is_faculty:
            assignment_marks_queryset = assignment_marks_queryset.filter(
                assignment__faculty=user
            )

        exam_marks = []
        for entry in exam_marks_queryset:
            course_subject = entry.exam_schedule.course_subject
            course_year = course_subject.course_year if course_subject else None
            program = course_year.program if course_year else None
            department = program.department if program else None

            exam_marks.append({
                'id': entry.id,
                'type': 'exam',
                'student_id': entry.student.student_id,
                'student_name': entry.student.user.full_name,
                'subject_id': course_subject.subject_id if course_subject else None,
                'subject_code': course_subject.subject.code if course_subject else '',
                'subject_name': course_subject.subject.name if course_subject else '',
                'exam_type_id': entry.exam_schedule.exam_type_id,
                'exam_type': entry.exam_schedule.exam_type.name,
                'department_id': department.id if department else None,
                'department_name': department.name if department else '',
                'program_id': program.id if program else None,
                'program_name': program.short_name or program.name if program else '',
                'course_year_id': course_year.id if course_year else None,
                'year_name': course_year.name if course_year else '',
                'academic_year_id': course_year.academic_year_id if course_year else None,
                'marks_obtained': float(entry.marks_obtained),
                'max_marks': entry.exam_schedule.max_marks,
                'is_absent': entry.is_absent,
                'status': entry.status,
                'entered_by': getattr(entry.entered_by, 'full_name', 'System') if entry.entered_by else 'System',
                'verified_by': getattr(entry.verified_by, 'full_name', None) if entry.verified_by else None,
                'approved_by': getattr(entry.approved_by, 'full_name', None) if entry.approved_by else None,
                'entered_at': entry.entered_at.isoformat() if entry.entered_at else None,
                'verified_at': entry.verified_at.isoformat() if entry.verified_at else None,
                'approved_at': entry.approved_at.isoformat() if entry.approved_at else None,
                'remarks': entry.remarks
            })

        assignment_marks = []
        for submission in assignment_marks_queryset:
            course_subject = submission.assignment.course_subject
            course_year = course_subject.course_year if course_subject else None
            program = course_year.program if course_year else None
            department = program.department if program else None

            assignment_marks.append({
                'id': submission.id,
                'type': 'assignment',
                'student_id': submission.student.student_id,
                'student_name': submission.student.user.full_name,
                'subject_id': course_subject.subject_id if course_subject else None,
                'subject_code': course_subject.subject.code if course_subject else '',
                'subject_name': course_subject.subject.name if course_subject else '',
                'assignment_title': submission.assignment.title,
                'assignment_type': submission.assignment.assignment_type,
                'department_id': department.id if department else None,
                'department_name': department.name if department else '',
                'program_id': program.id if program else None,
                'program_name': program.short_name or program.name if program else '',
                'course_year_id': course_year.id if course_year else None,
                'year_name': course_year.name if course_year else '',
                'academic_year_id': course_year.academic_year_id if course_year else None,
                'marks_obtained': float(submission.marks) if submission.marks else 0,
                'max_marks': submission.assignment.max_marks,
                'status': 'approved' if submission.is_approved else 'evaluated',
                'entered_by': getattr(submission.evaluated_by, 'full_name', 'System') if submission.evaluated_by else 'System',
                'evaluated_by': getattr(submission.evaluated_by, 'full_name', None) if submission.evaluated_by else None,
                'evaluated_at': submission.evaluated_at.isoformat() if submission.evaluated_at else None,
                'feedback': submission.feedback,
                'is_approved': submission.is_approved
            })

        return Response({
            'exam_marks': exam_marks,
            'assignment_marks': assignment_marks,
            'total': len(exam_marks) + len(assignment_marks)
        })
