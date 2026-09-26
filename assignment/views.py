from rest_framework import generics, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Count, Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from .models import Assignment, AssignmentSubmission
from .serializers import (
    AssignmentListSerializer, AssignmentDetailSerializer, AssignmentCreateUpdateSerializer,
    AssignmentSubmissionListSerializer, AssignmentSubmissionCreateSerializer,
    AssignmentSubmissionEvaluateSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal
from audit.utils import create_audit_log
from academic.models import CourseSubject
from student.models import Student
from student.services import filter_students_for_course_subject
import logging
import mimetypes
import os

logger = logging.getLogger(__name__)


def _send_whatsapp_for_notification(notification):
    """Best-effort auto-send of a notification over WhatsApp. Never raises."""
    from utils.notify import send_whatsapp_auto
    return send_whatsapp_auto(notification)


def _send_email_for_notification(notification):
    """Best-effort auto-send of a notification over email. Never raises."""
    from utils.notify import send_email_auto
    return send_email_auto(notification)


def _notify_assignment_published(assignment, request_user):
    """Notify all enrolled students that an assignment has been published.

    Fires a single in-app + WhatsApp + email notification to the affected
    students. Failures never bubble up to the API response.
    """
    try:
        from notification.models import Notification

        students_qs = Student.objects.none()
        if assignment.section:
            students_qs = assignment.section.students.filter(
                user__role__name='student',
                is_active=True,
            )
        elif assignment.course_subject and getattr(assignment.course_subject, 'course_year', None):
            course_year = assignment.course_subject.course_year
            students_qs = course_year.program.student_set.filter(
                user__role__name='student',
                is_active=True,
                current_year=course_year,
            )

        target_students = list(filter_students_for_course_subject(
            students_qs,
            assignment.course_subject,
            assignment.academic_year,
        ).values_list('user_id', flat=True))

        if not target_students:
            return

        due_label = assignment.due_date.strftime("%d %b %Y") if assignment.due_date else "no deadline"
        notification = Notification.objects.create(
            title=f"New Assignment: {assignment.title}",
            message=f"New assignment published: {assignment.title} — due {due_label}.",
            notification_type='assignment',
            priority='high',
            sent_by=request_user,
            target_users=target_students,
            sent_at=timezone.now(),
        )
        _send_whatsapp_for_notification(notification)
        _send_email_for_notification(notification)
    except Exception:
        logger.exception("Assignment publish notification failed for %s", assignment.pk)


def _notify_submission_evaluated(submission, request_user):
    """Notify a student that their assignment submission was evaluated."""
    try:
        from notification.models import Notification
        student = submission.student
        assignment = submission.assignment
        if not student or not student.user_id:
            return
        subject_name = assignment.course_subject.subject.name if assignment.course_subject else ""
        max_marks = assignment.max_marks
        marks = submission.marks if submission.marks is not None else "—"
        feedback = submission.feedback or ""
        message = f"Your {subject_name} assignment was evaluated. Marks: {marks}/{max_marks}."
        if feedback:
            message += f" Feedback: {feedback}"
        notification = Notification.objects.create(
            title=f"Assignment Evaluated: {subject_name}",
            message=message,
            notification_type='assignment',
            priority='medium',
            sent_by=request_user,
            target_users=[student.user_id],
            sent_at=timezone.now(),
        )
        _send_whatsapp_for_notification(notification)
        _send_email_for_notification(notification)
    except Exception:
        logger.exception("Assignment evaluation notification failed for submission %s", submission.pk)


def student_assignment_scope(student):
    """Resolve the (course_year, section) a student's assignments are scoped to.

    ``current_year``/``current_section`` are the primary source, but many
    students have a NULL ``current_section`` (it is only set on promotion or
    via ``ensure_student_academic_setup``). A filter of ``section IN (NULL,
    NULL)`` would silently hide every section-scoped assignment from them, so
    the section (and year, when missing) is also derived from the student's
    in-progress academic record. Returns ``(course_year, section)`` where
    either side may be None.
    """
    year = student.current_year
    section = student.current_section

    if section is None or year is None:
        record = student.academic_records.filter(
            result_status='in_progress'
        ).order_by('-academic_year_id').first()
        if record is not None:
            if section is None:
                section = record.section
            if year is None:
                year = record.course_year

    if year is None and section is not None:
        year = section.course_year

    return year, section

class AssignmentListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['course_subject', 'section', 'faculty', 'status', 'assignment_type', 'academic_year']
    search_fields = ['title', 'description']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return AssignmentCreateUpdateSerializer
        return AssignmentListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Assignment.objects.all().annotate(
            total_submissions=Count('submissions', filter=Q(submissions__status__in=['submitted', 'late', 'evaluated']))
        ).select_related('course_subject__subject', 'section', 'faculty', 'academic_year')

        department = self.request.query_params.get('department')
        if department:
            queryset = queryset.filter(course_subject__course_year__program__department_id=department)
        program = self.request.query_params.get('program')
        if program:
            queryset = queryset.filter(course_subject__course_year__program_id=program)
        course_year = self.request.query_params.get('course_year')
        if course_year:
            queryset = queryset.filter(course_subject__course_year_id=course_year)

        if user.role.name in ['super_admin', 'admin_staff']:
            return queryset
        if user.role.name == 'faculty':
            return queryset.filter(faculty=user)
        if user.role.name == 'principal':
            return queryset  # can view all
        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if not dept:
                # Try to find department where this user is set as HOD
                from academic.models import Department
                dept = Department.objects.filter(hod=user, is_active=True).first()
            if dept:
                return queryset.filter(course_subject__course_year__program__department=dept)
            return queryset.none()
        if user.role.name == 'student':
            student_profile = getattr(user, 'student_profile', None)
            if student_profile:
                year, section = student_assignment_scope(student_profile)
                if year and section:
                    return queryset.filter(
                        course_subject__course_year=year,
                        is_published=True
                    ).filter(
                        Q(section=section) | Q(section__isnull=True)
                    )
                if year:
                    # Section-less student: show the whole course year so a
                    # published assignment is never hidden just because the
                    # student was never placed in a section.
                    return queryset.filter(
                        course_subject__course_year=year,
                        is_published=True
                    )
                if section:
                    return queryset.filter(
                        is_published=True
                    ).filter(
                        Q(section=section) | Q(section__isnull=True)
                    )
                return queryset.filter(section__isnull=True, is_published=True)
        return Assignment.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        faculty = serializer.validated_data.get('faculty')

        # Handle faculty assignment for different roles
        if user.role.name == 'super_admin':
            if not faculty:
                # Auto-detect faculty from subject allocation when the super admin
                # does not explicitly choose one, so the assignment shows up in
                # the responsible faculty's dashboard.
                from academic.models import FacultySubjectAllocation
                allocation = FacultySubjectAllocation.objects.filter(
                    course_subject=serializer.validated_data.get('course_subject'),
                    academic_year=serializer.validated_data.get('academic_year'),
                    section=serializer.validated_data.get('section'),
                    is_active=True
                ).first()
                assignment = serializer.save(faculty=allocation.faculty if allocation else user)
            else:
                assignment = serializer.save(faculty=faculty)
        elif user.role.name == 'faculty':
            # Faculty can only create assignments for themselves
            assignment = serializer.save(faculty=user)
        else:
            # Other roles (admin_staff, principal) can create assignments
            assignment = serializer.save(faculty=faculty or user)

        # Sync status with is_published so "Publish Immediately" drafts work
        if assignment.is_published and assignment.status == 'draft':
            assignment.status = 'published'
            assignment.save(update_fields=['status'])

        # Publishing on create ("Publish Immediately") also notifies students
        if assignment.is_published:
            _notify_assignment_published(assignment, user)

        create_audit_log(
            user=user,
            action='CREATE',
            module='assignment',
            description=f"Created assignment {assignment.title}",
            request=self.request,
            new_value=serializer.data
        )

class AssignmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Assignment.objects.all()

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return AssignmentCreateUpdateSerializer
        return AssignmentDetailSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            return obj
        if user.role.name == 'faculty' and obj.faculty == user:
            return obj
        if user.role.name == 'hod':
            # Check if HOD is authorized for this assignment's department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept and obj.course_subject.course_year.program.department == dept:
                return obj
            self.permission_denied(self.request)
        if user.role.name == 'student':
            student_profile = getattr(user, 'student_profile', None)
            if (
                student_profile
                and obj.is_published
                and (obj.section == student_profile.current_section or obj.section is None)
            ):
                return obj
        self.permission_denied(self.request)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        # Super admin, admin staff, and faculty can update assignments
        if request.user.role.name not in ['faculty', 'super_admin', 'admin_staff']:
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

        # Only super admin can modify closed or evaluated assignments
        if instance.status in ['closed', 'evaluated'] and request.user.role.name != 'super_admin':
            return Response({"error": "Cannot update closed or evaluated assignment"}, status=status.HTTP_403_FORBIDDEN)

        return super().update(request, *args, **kwargs)

    def delete(self, request, *args, **kwargs):
        instance = self.get_object()
        # Super admin, admin staff, and faculty can delete assignments
        if request.user.role.name not in ['faculty', 'super_admin', 'admin_staff']:
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

        # Only super admin can delete non-draft assignments
        if instance.status != 'draft' and request.user.role.name != 'super_admin':
            return Response({"error": "Only draft assignments can be deleted"}, status=status.HTTP_403_FORBIDDEN)

        return super().delete(request, *args, **kwargs)

class AssignmentPublishView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin | IsAdminStaff | IsHOD | IsPrincipal]

    def post(self, request, pk):
        assignment = get_object_or_404(Assignment, pk=pk)

        # Super admin, admin staff, HOD, and Principal can publish any assignment
        # Faculty can only publish their own assignments
        if (request.user.role.name == 'faculty' and
            assignment.faculty != request.user):
            return Response({"error": "Access denied - you can only publish your own assignments"},
                          status=status.HTTP_403_FORBIDDEN)

        assignment.is_published = True
        assignment.status = 'published'
        assignment.save()

        # Notify all enrolled students of the published assignment
        _notify_assignment_published(assignment, request.user)

        create_audit_log(user=request.user, action='UPDATE', module='assignment',
                         description=f"Published assignment {assignment.title}", request=request)
        return Response({"message": "Assignment published successfully"})

class AssignmentSubmissionListCreateView(generics.ListCreateAPIView):
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return AssignmentSubmissionCreateSerializer
        return AssignmentSubmissionListSerializer

    def get_queryset(self):
        user = self.request.user
        assignment_id = self.request.query_params.get('assignment')
        student_id = self.request.query_params.get('student')

        # If neither parameter is provided, return empty
        if not assignment_id and not student_id:
            return AssignmentSubmission.objects.none()

        queryset = AssignmentSubmission.objects.select_related(
            'assignment__course_subject__subject',
            'assignment__section',
            'student__user'
        )

        # Filter by assignment if provided
        if assignment_id:
            assignment = get_object_or_404(Assignment, id=assignment_id)
            queryset = queryset.filter(assignment=assignment)

            # Apply role-based permissions for assignment-specific queries
            if user.role.name in ['super_admin', 'admin_staff', 'hod', 'principal']:
                return queryset
            if user.role.name == 'faculty':
                if assignment.faculty == user:
                    return queryset
            if user.role.name == 'student':
                return queryset.filter(student__user=user)
            return AssignmentSubmission.objects.none()

        # Filter by student if provided (for students viewing their submissions)
        if student_id:
            # Only allow students to view their own submissions
            if user.role.name == 'student':
                return queryset.filter(student__user=user)
            # Admin/faculty can view any student's submissions
            if user.role.name in ['super_admin', 'admin_staff', 'hod', 'principal', 'faculty']:
                return queryset.filter(student_id=student_id)
            return AssignmentSubmission.objects.none()

    def perform_create(self, serializer):
        submission = serializer.save()
        create_audit_log(user=self.request.user, action='CREATE', module='assignment_submission', description=f"Submitted assignment {submission.assignment_id}", request=self.request)

class AssignmentSubmissionDetailView(generics.RetrieveAPIView):
    queryset = AssignmentSubmission.objects.all()
    serializer_class = AssignmentSubmissionListSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        if user.role.name in ['super_admin', 'admin_staff', 'hod', 'principal']:
            return obj
        if user.role.name == 'faculty' and obj.assignment.faculty == user:
            return obj
        if user.role.name == 'student' and obj.student.user == user:
            return obj
        self.permission_denied(self.request)

class AssignmentSubmissionDownloadView(APIView):
    """
    Serves a submission's attached document to the faculty who owns the
    assignment (or admin roles). Students cannot download attachments in
    the app.
    """
    permission_classes = [IsFaculty | IsSuperAdmin | IsAdminStaff | IsHOD | IsPrincipal]

    def get(self, request, pk):
        submission = get_object_or_404(AssignmentSubmission, pk=pk)

        # Faculty can only download attachments from their own assignments.
        if (request.user.role.name == 'faculty' and
            submission.assignment.faculty != request.user):
            return Response(
                {"error": "Access denied - you can only view submissions of your own assignments"},
                status=status.HTTP_403_FORBIDDEN)

        if not submission.attachment:
            return Response({"error": "No attachment on this submission"},
                            status=status.HTTP_404_NOT_FOUND)

        file_path = submission.attachment.path
        if not os.path.exists(file_path):
            return Response({"error": "File not found on disk"},
                            status=status.HTTP_404_NOT_FOUND)

        content_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
        filename = submission.attachment.name.split('/')[-1]

        from django.http import FileResponse
        response = FileResponse(open(file_path, 'rb'), content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response

class AssignmentEvaluateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin | IsAdminStaff | IsHOD | IsPrincipal]

    def post(self, request, pk):
        submission = get_object_or_404(AssignmentSubmission, pk=pk)

        # Super admin, admin staff, HOD, and Principal can evaluate any assignment
        # Faculty can only evaluate their own assignments
        if (request.user.role.name == 'faculty' and
            submission.assignment.faculty != request.user):
            return Response({"error": "Access denied - you can only evaluate your own assignments"},
                          status=status.HTTP_403_FORBIDDEN)

        serializer = AssignmentSubmissionEvaluateSerializer(submission, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()

        _notify_submission_evaluated(submission, request.user)

        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission',
                         description=f"Evaluated submission {pk} for {submission.student.student_id}", request=request)
        return Response(serializer.data)

class AssignmentBulkEvaluateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin | IsAdminStaff | IsHOD | IsPrincipal]

    def post(self, request):
        evaluations = request.data.get('evaluations', [])
        if not evaluations:
            return Response({"error": "evaluations list is required"}, status=status.HTTP_400_BAD_REQUEST)

        results = []
        skipped = []

        for eval_data in evaluations:
            submission_id = eval_data.get('submission_id')
            submission = get_object_or_404(AssignmentSubmission, pk=submission_id)

            # Super admin, admin staff, HOD, and Principal can evaluate any assignment
            # Faculty can only evaluate their own assignments
            if (request.user.role.name == 'faculty' and
                submission.assignment.faculty != request.user):
                skipped.append({
                    'submission_id': submission_id,
                    'reason': 'Not authorized to evaluate this assignment'
                })
                continue

            serializer = AssignmentSubmissionEvaluateSerializer(submission, data=eval_data, partial=True, context={'request': request})
            if serializer.is_valid():
                serializer.save()
                _notify_submission_evaluated(submission, request.user)
                results.append(serializer.data)
            else:
                skipped.append({
                    'submission_id': submission_id,
                    'reason': 'Validation failed',
                    'errors': serializer.errors
                })

        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission',
                         description=f"Bulk evaluated {len(results)} submissions, {len(skipped)} skipped", request=request)

        return Response({
            'evaluated': len(results),
            'skipped': len(skipped),
            'results': results,
            'skipped_items': skipped
        })

class StudentAssignmentView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # Only students can access this endpoint
        if request.user.role.name != 'student':
            return Response({"error": "Only students can access this endpoint"}, status=status.HTTP_403_FORBIDDEN)
        
        # A student login without a linked Student row must get a clean
        # 400, not a 500 (RelatedObjectDoesNotExist).
        student = getattr(request.user, 'student_profile', None)
        if student is None:
            return Response(
                {"error": "No student profile is linked to this account"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        status_filter = request.query_params.get('submission_status')
        subject_filter = request.query_params.get('course_subject')
        type_filter = request.query_params.get('assignment_type')

        # Subjects this student is registered for (electives). Core subjects
        # are taken by everyone, only electives need the registration check.
        from student.models import StudentSubjectRegistration
        from enrollment.models import ElectiveSelection

        registered_subject_ids = set(
            StudentSubjectRegistration.objects.filter(
                student=student,
                course_subject__is_elective=True,
            ).values_list('course_subject_id', flat=True)
        )
        registered_subject_ids.update(
            ElectiveSelection.objects.filter(
                student=student,
                is_approved=True,
                chosen_elective_subject__is_elective=True,
            ).values_list('chosen_elective_subject_id', flat=True)
        )

        elective_condition = Q(course_subject__is_elective=False)
        if registered_subject_ids:
            elective_condition |= Q(course_subject_id__in=registered_subject_ids)

        # Scope by the student's course year and section (with the same
        # fallbacks as the list-view student branch: a NULL current_section
        # must not hide every section-scoped assignment).
        year, section = student_assignment_scope(student)
        if year and section:
            assignments = Assignment.objects.filter(
                course_subject__course_year=year,
                is_published=True
            ).filter(
                Q(section=section) | Q(section__isnull=True)
            ).filter(elective_condition)
        elif year:
            assignments = Assignment.objects.filter(
                course_subject__course_year=year,
                is_published=True
            ).filter(elective_condition)
        elif section:
            assignments = Assignment.objects.filter(
                is_published=True
            ).filter(
                Q(section=section) | Q(section__isnull=True)
            ).filter(elective_condition)
        else:
            assignments = Assignment.objects.filter(
                section__isnull=True,
                is_published=True
            ).filter(elective_condition)

        if subject_filter:
            assignments = assignments.filter(course_subject_id=subject_filter)
        if type_filter:
            assignments = assignments.filter(assignment_type=type_filter)

        data = []
        for assignment in assignments:
            # A CourseSubject row with no Subject link must not 500 the
            # whole list — degrade to blank codes instead.
            subject = getattr(assignment.course_subject, 'subject', None)
            submission = AssignmentSubmission.objects.filter(assignment=assignment, student=student).first()
            sub_status = submission.status if submission else 'not_submitted'

            if status_filter and sub_status != status_filter:
                continue

            data.append({
                "id": assignment.id,
                "title": assignment.title,
                "description": assignment.description,
                "course_subject": assignment.course_subject_id,
                "subject_code": subject.code if subject else "",
                "subject_name": subject.name if subject else "",
                "section_name": assignment.section.name if assignment.section else None,
                "assignment_type": assignment.assignment_type,
                "due_date": assignment.due_date,
                "max_marks": assignment.max_marks,
                "attachment": assignment.attachment.url if assignment.attachment else None,
                "submission_status": sub_status,
                "marks_obtained": submission.marks if submission else None,
                "feedback": submission.feedback if submission else ""
            })

        return Response(data)

class AssignmentSubmissionApproveView(APIView):
    """
    Approve an evaluated assignment submission (for HOD/Principal verification)
    """
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    def post(self, request, pk):
        submission = get_object_or_404(AssignmentSubmission, pk=pk)

        if submission.status != 'evaluated':
            return Response({"error": "Only evaluated submissions can be approved"}, status=status.HTTP_400_BAD_REQUEST)

        submission.is_approved = True
        submission.approved_by = request.user
        submission.approved_at = timezone.now()
        submission.save()

        # Notify the student that their evaluated marks were approved
        try:
            from notification.models import Notification
            student = submission.student
            assignment = submission.assignment
            if student and student.user_id:
                subject_name = assignment.course_subject.subject.name if assignment.course_subject else ""
                max_marks = assignment.max_marks
                marks = submission.marks if submission.marks is not None else "—"
                notification = Notification.objects.create(
                    title=f"Assignment Approved: {subject_name}",
                    message=(
                        f"Your {subject_name} assignment marks ({marks}/{max_marks}) "
                        "have been approved."
                    ),
                    notification_type='assignment',
                    priority='medium',
                    sent_by=request.user,
                    target_users=[student.user_id],
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(notification)
                _send_email_for_notification(notification)
        except Exception:
            logger.exception("Assignment approval notification failed for submission %s", submission.pk)

        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission', description=f"Approved submission {pk}", request=request)
        return Response({"message": "Submission approved successfully"})

class AssignmentSubmissionRejectView(APIView):
    """
    Reject an evaluated assignment submission (for HOD/Principal verification)
    """
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    def post(self, request, pk):
        submission = get_object_or_404(AssignmentSubmission, pk=pk)
        rejection_reason = request.data.get('rejection_reason', '')

        submission.is_approved = False
        submission.rejection_reason = rejection_reason
        submission.approved_by = request.user
        submission.approved_at = timezone.now()
        submission.save()

        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission', description=f"Rejected submission {pk}", request=request)
        return Response({"message": "Submission rejected successfully"})


class SuperAdminAssignmentStatsView(APIView):
    """
    Super Admin specific endpoint for assignment statistics and overview
    """
    permission_classes = [IsSuperAdmin | IsAdminStaff | IsPrincipal]

    def get(self, request):
        from django.db.models import Count, Avg, Sum, Q
        from django.utils import timezone

        # Overall statistics
        total_assignments = Assignment.objects.count()
        published_assignments = Assignment.objects.filter(is_published=True).count()
        draft_assignments = Assignment.objects.filter(status='draft').count()
        closed_assignments = Assignment.objects.filter(status='closed').count()
        evaluated_assignments = Assignment.objects.filter(status='evaluated').count()

        # Submission statistics
        total_submissions = AssignmentSubmission.objects.count()
        submitted_count = AssignmentSubmission.objects.filter(status__in=['submitted', 'late', 'evaluated']).count()
        evaluated_submissions = AssignmentSubmission.objects.filter(status='evaluated').count()
        pending_evaluation = AssignmentSubmission.objects.filter(status__in=['submitted', 'late']).count()

        # Average marks
        avg_marks_data = AssignmentSubmission.objects.filter(
            marks__isnull=False
        ).aggregate(
            avg_marks=Avg('marks'),
            max_marks_obtained=Sum('marks'),
            total_evaluated=Count('id')
        )

        # Recent assignments
        recent_assignments = Assignment.objects.all().order_by('-created_at')[:10].values(
            'id', 'title', 'course_subject__subject__name', 'section__name',
            'faculty__first_name', 'faculty__last_name', 'status',
            'due_date', 'max_marks', 'is_published'
        )

        # Pending evaluations (assignments with submitted but not evaluated submissions)
        pending_evaluations = []
        for assignment in Assignment.objects.filter(is_published=True):
            pending_count = assignment.submissions.filter(
                status__in=['submitted', 'late']
            ).count()
            if pending_count > 0:
                pending_evaluations.append({
                    'assignment_id': assignment.id,
                    'title': assignment.title,
                    'subject': assignment.course_subject.subject.name,
                    'faculty': f"{assignment.faculty.first_name} {assignment.faculty.last_name}".strip(),
                    'pending_count': pending_count,
                    'due_date': assignment.due_date
                })

        # Assignments by status
        assignments_by_status = Assignment.objects.values('status').annotate(
            count=Count('id')
        ).order_by('status')

        # Submissions by status
        submissions_by_status = AssignmentSubmission.objects.values('status').annotate(
            count=Count('id')
        ).order_by('status')

        return Response({
            'overview': {
                'total_assignments': total_assignments,
                'published_assignments': published_assignments,
                'draft_assignments': draft_assignments,
                'closed_assignments': closed_assignments,
                'evaluated_assignments': evaluated_assignments
            },
            'submissions': {
                'total_submissions': total_submissions,
                'submitted_count': submitted_count,
                'evaluated_submissions': evaluated_submissions,
                'pending_evaluation': pending_evaluation,
                'average_marks': round(avg_marks_data['avg_marks'] or 0, 2),
                'max_marks_obtained': round(avg_marks_data['max_marks_obtained'] or 0, 2),
                'total_evaluated_submissions': avg_marks_data['total_evaluated'] or 0
            },
            'recent_assignments': list(recent_assignments),
            'pending_evaluations': pending_evaluations[:10],  # Top 10
            'assignments_by_status': list(assignments_by_status),
            'submissions_by_status': list(submissions_by_status)
        })


class SuperAdminBulkAssignmentView(APIView):
    """
    Super Admin specific endpoint for bulk assignment operations
    """
    permission_classes = [IsSuperAdmin | IsAdminStaff]

    def post(self, request):
        action = request.data.get('action')
        assignment_ids = request.data.get('assignment_ids', [])

        if not action:
            return Response({"error": "action is required"}, status=status.HTTP_400_BAD_REQUEST)

        if not assignment_ids:
            return Response({"error": "assignment_ids is required"}, status=status.HTTP_400_BAD_REQUEST)

        results = []
        errors = []

        for assignment_id in assignment_ids:
            try:
                assignment = Assignment.objects.get(id=assignment_id)

                if action == 'publish':
                    assignment.is_published = True
                    assignment.status = 'published'
                    assignment.save()
                    results.append({'id': assignment_id, 'action': 'published', 'title': assignment.title})

                elif action == 'unpublish':
                    assignment.is_published = False
                    assignment.status = 'draft'
                    assignment.save()
                    results.append({'id': assignment_id, 'action': 'unpublished', 'title': assignment.title})

                elif action == 'close':
                    assignment.status = 'closed'
                    assignment.save()
                    results.append({'id': assignment_id, 'action': 'closed', 'title': assignment.title})

                elif action == 'delete':
                    title = assignment.title
                    assignment.delete()
                    results.append({'id': assignment_id, 'action': 'deleted', 'title': title})

                else:
                    errors.append({'id': assignment_id, 'error': f'Unknown action: {action}'})

            except Assignment.DoesNotExist:
                errors.append({'id': assignment_id, 'error': 'Assignment not found'})
            except Exception as e:
                errors.append({'id': assignment_id, 'error': str(e)})

        create_audit_log(user=request.user, action='BULK_OPERATION', module='assignment',
                         description=f"Bulk {action} on {len(results)} assignments, {len(errors)} errors",
                         request=request)

        return Response({
            'action': action,
            'processed': len(results),
            'errors': len(errors),
            'results': results,
            'error_details': errors
        })


class SuperAdminBulkSubmissionView(APIView):
    """
    Super Admin specific endpoint for bulk submission operations
    """
    permission_classes = [IsSuperAdmin | IsAdminStaff]

    def post(self, request):
        action = request.data.get('action')
        submission_ids = request.data.get('submission_ids', [])

        if not action:
            return Response({"error": "action is required"}, status=status.HTTP_400_BAD_REQUEST)

        if not submission_ids:
            return Response({"error": "submission_ids is required"}, status=status.HTTP_400_BAD_REQUEST)

        results = []
        errors = []

        for submission_id in submission_ids:
            try:
                submission = AssignmentSubmission.objects.get(id=submission_id)

                if action == 'approve':
                    submission.is_approved = True
                    submission.approved_by = request.user
                    submission.approved_at = timezone.now()
                    submission.save()
                    results.append({'id': submission_id, 'action': 'approved', 'student': submission.student.student_id})

                elif action == 'reject':
                    rejection_reason = request.data.get('rejection_reason', 'Bulk rejected')
                    submission.is_approved = False
                    submission.rejection_reason = rejection_reason
                    submission.approved_by = request.user
                    submission.approved_at = timezone.now()
                    submission.save()
                    results.append({'id': submission_id, 'action': 'rejected', 'student': submission.student.student_id})

                elif action == 'revert':
                    submission.status = 'reverted'
                    submission.marks = None
                    submission.feedback = ''
                    submission.evaluated_by = None
                    submission.evaluated_at = None
                    submission.save()
                    results.append({'id': submission_id, 'action': 'reverted', 'student': submission.student.student_id})

                elif action == 'delete':
                    student_id = submission.student.student_id
                    submission.delete()
                    results.append({'id': submission_id, 'action': 'deleted', 'student': student_id})

                else:
                    errors.append({'id': submission_id, 'error': f'Unknown action: {action}'})

            except AssignmentSubmission.DoesNotExist:
                errors.append({'id': submission_id, 'error': 'Submission not found'})
            except Exception as e:
                errors.append({'id': submission_id, 'error': str(e)})

        create_audit_log(user=request.user, action='BULK_OPERATION', module='assignment_submission',
                         description=f"Bulk {action} on {len(results)} submissions, {len(errors)} errors",
                         request=request)

        return Response({
            'action': action,
            'processed': len(results),
            'errors': len(errors),
            'results': results,
            'error_details': errors
        })
