from django.shortcuts import render
from django.db.models import Count
from django.db import transaction
from rest_framework import viewsets, status, generics, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django_filters.rest_framework import DjangoFilterBackend
from drf_yasg.utils import swagger_auto_schema

from student.models import Student, StudentSubjectRegistration
from student.services import ensure_student_academic_setup, register_student_subjects
from academic.models import Department, Program, AcademicYear
from .models import EnrollmentSession, CourseEnrollment, ElectiveSelection, EnrollmentFeePayment, EnrollmentDocument
from .serializers import (
    EnrollmentSessionListSerializer,
    EnrollmentSessionDetailSerializer,
    EnrollmentSessionCreateSerializer,
    EnrollmentSessionUpdateSerializer,
    CourseEnrollmentListSerializer,
    CourseEnrollmentDetailSerializer,
    EnrollStudentSerializer,
    ElectiveSelectionListSerializer,
    ElectiveSelectionCreateSerializer,
    ElectiveSelectionUpdateSerializer,
)
from accounts.permissions import IsSuperAdmin, IsHOD, IsAdminStaff, IsStudent, IsSuperAdminOrHODOrAdminStaff
from audit.utils import create_audit_log
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)


def _create_welcome_notification(student, request_user):
    """Create the in-app welcome notification for a newly enrolled student
    (student + admins) and send it over WhatsApp + email. The exactly-once
    guard in utils/whatsapp.py keeps the WhatsApp fan-out to a single send;
    the enrollment UI "Send WhatsApp" action re-sends via force=True.
    Returns the notification (or None when the student has no user account)."""
    try:
        from notification.models import Notification
        if not student or not student.user_id:
            return None

        program_label = student.program.name if student.program else ""
        institution_label = student.institution.name if student.institution else ""

        if program_label and institution_label:
            welcome_message = (
                f"Welcome! You are now enrolled in {program_label} at {institution_label}. "
                "Login to complete your profile."
            )
        elif program_label:
            welcome_message = (
                f"Welcome! You are now enrolled in {program_label}. Login to complete your profile."
            )
        else:
            welcome_message = "Welcome! You are now enrolled. Login to complete your profile."

        notification = Notification.objects.create(
            title="Welcome to the College!",
            message=welcome_message,
            notification_type='general',
            priority='high',
            sent_by=request_user,
            target_users=[student.user_id],
            target_roles=['super_admin', 'admin_staff'],
            sent_at=timezone.now(),
        )

        try:
            from utils.notify import send_whatsapp_auto
            send_whatsapp_auto(notification)
        except Exception:
            logger.exception("Welcome WhatsApp failed for notification %s", notification.pk)

        try:
            from utils.email import send_email_notification, context_rows
            result = send_email_notification(
                notification,
                template_name="emails/welcome_email.html",
                context={
                    "context_rows": context_rows({
                        "Program": program_label,
                        "Institution": institution_label,
                    }),
                    "cta_label": "Complete Your Profile",
                },
            )
            if not result.get("success"):
                logger.warning(
                    "Welcome email for notification %s did not succeed: %s",
                    notification.pk, result.get("error"),
                )
        except Exception:
            logger.exception("Welcome email failed for notification %s", notification.pk)

        return notification
    except Exception:
        logger.exception("Welcome notification failed for student %s", getattr(student, "pk", None))
        return None

def enrollment_dashboard(request):
    # Get enrollment statistics
    total_students = Student.objects.filter(is_active=True).count()
    admitted_count = Student.objects.filter(status='admitted', is_active=True).count()
    enrolled_count = Student.objects.filter(status='enrolled', is_active=True).count()
    active_count = Student.objects.filter(status='active', is_active=True).count()
    
    # Students by department
    students_by_department = Student.objects.filter(is_active=True).values(
        'department__name'
    ).annotate(count=Count('id')).order_by('-count')
    
    # Students by academic year
    students_by_academic_year = Student.objects.filter(is_active=True).values(
        'academic_year__year'
    ).annotate(count=Count('id')).order_by('-academic_year__year')
    
    # Recent enrollments
    recent_enrollments = Student.objects.filter(
        is_active=True
    ).select_related('user', 'department', 'program').order_by('-created_at')[:10]
    
    context = {
        'total_students': total_students,
        'admitted_count': admitted_count,
        'enrolled_count': enrolled_count,
        'active_count': active_count,
        'students_by_department': students_by_department,
        'students_by_academic_year': students_by_academic_year,
        'recent_enrollments': recent_enrollments,
    }
    
    return render(request, 'enrollment/dashboard.html', context)

def enrollment_status(request):
    # Get all students with their enrollment status
    students = Student.objects.filter(is_active=True).select_related(
        'user', 'department', 'program', 'academic_year'
    ).order_by('-created_at')
    
    # Filter by status if provided
    status_filter = request.GET.get('status')
    if status_filter:
        students = students.filter(status=status_filter)
    
    # Filter by department if provided
    department_filter = request.GET.get('department')
    if department_filter:
        students = students.filter(department_id=department_filter)
    
    # Filter by academic year if provided
    academic_year_filter = request.GET.get('academic_year')
    if academic_year_filter:
        students = students.filter(academic_year_id=academic_year_filter)
    
    departments = Department.objects.filter(is_active=True)
    academic_years = AcademicYear.objects.all()
    
    context = {
        'students': students,
        'departments': departments,
        'academic_years': academic_years,
        'status_filter': status_filter,
        'department_filter': department_filter,
        'academic_year_filter': academic_year_filter,
    }

    return render(request, 'enrollment/status.html', context)


class EnrollmentSessionViewSet(viewsets.ModelViewSet):
    queryset = EnrollmentSession.objects.select_related(
        'academic_year', 'program', 'course_year', 'created_by'
    ).all()

    def get_serializer_class(self):
        if self.action == 'list':
            return EnrollmentSessionListSerializer
        elif self.action == 'retrieve':
            return EnrollmentSessionDetailSerializer
        elif self.action in ['create']:
            return EnrollmentSessionCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return EnrollmentSessionUpdateSerializer
        return EnrollmentSessionListSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [IsAuthenticated()]
        return [IsAdminUser()]

    def perform_create(self, serializer):
        serializer.save()

    def perform_update(self, serializer):
        serializer.save()


class CourseEnrollmentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CourseEnrollment.objects.select_related(
        'student', 'student__user', 'enrollment_session',
        'enrollment_session__program', 'enrollment_session__course_year',
        'approved_by'
    ).all()
    serializer_class = CourseEnrollmentListSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return CourseEnrollmentDetailSerializer
        return CourseEnrollmentListSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        language = self.request.query_params.get('language')
        if language:
            queryset = queryset.filter(
                student__subject_registrations__course_subject__is_elective=True,
                student__subject_registrations__course_subject__subject__code=language,
            ).distinct()
        return queryset


class EnrollStudentsView(APIView):
    permission_classes = [IsAdminUser]

    @swagger_auto_schema(request_body=EnrollStudentSerializer)
    def post(self, request):
        serializer = EnrollStudentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        session_id = serializer.validated_data['session_id']
        student_ids = serializer.validated_data['student_ids']
        remarks = serializer.validated_data.get('remarks', '')

        session = EnrollmentSession.objects.get(id=session_id)
        enrolled_count = 0
        errors = []
        enrolled_notification_ids = []

        with transaction.atomic():
            for student_id in student_ids:
                try:
                    student = Student.objects.get(id=student_id, status='admitted')

                    # Ensure academic record and core subject registrations exist
                    # before marking the student enrolled.
                    ensure_student_academic_setup(student)
                    register_student_subjects(student)

                    enrollment, created = CourseEnrollment.objects.get_or_create(
                        student=student,
                        enrollment_session=session,
                        defaults={
                            'status': 'enrolled',
                            'approved_by': request.user,
                            'remarks': remarks,
                        }
                    )

                    newly_enrolled = False
                    if created:
                        student.status = 'enrolled'
                        student.save(update_fields=['status'])
                        enrolled_count += 1
                        newly_enrolled = True
                    elif enrollment.status != 'enrolled':
                        enrollment.status = 'enrolled'
                        enrollment.save(update_fields=['status'])
                        student.status = 'enrolled'
                        student.save(update_fields=['status'])
                        enrolled_count += 1
                        newly_enrolled = True

                    if newly_enrolled:
                        notification = _create_welcome_notification(student, request.user)
                        if notification:
                            enrolled_notification_ids.append(notification.pk)

                except Student.DoesNotExist:
                    errors.append({'student_id': student_id, 'error': 'Student not found or not in admitted status'})
                except Exception as e:
                    errors.append({'student_id': student_id, 'error': str(e)})

        return Response({
            'enrolled_count': enrolled_count,
            'errors': errors,
            'notification_ids': enrolled_notification_ids,
            'message': f'Successfully enrolled {enrolled_count} students',
        }, status=status.HTTP_200_OK)


class ElectiveSelectionListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['student', 'course_year', 'is_approved']
    search_fields = ['student__student_id', 'student__user__first_name', 'student__user__last_name']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return ElectiveSelectionCreateSerializer
        return ElectiveSelectionListSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsAuthenticated()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        queryset = ElectiveSelection.objects.select_related(
            'student', 'student__user', 'course_year',
            'chosen_elective_subject__subject', 'approved_by'
        ).all()

        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            return queryset

        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(student__department=dept)
            return queryset.none()

        if user.role.name == 'student':
            if hasattr(user, 'student_profile'):
                return queryset.filter(student=user.student_profile)
            return queryset.none()

        if user.role.name == 'faculty':
            return queryset.filter(student__current_section__faculty_allocations__faculty=user).distinct()

        return queryset.none()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role.name == 'student':
            if not hasattr(user, 'student_profile'):
                from rest_framework.exceptions import ValidationError
                raise ValidationError("Student profile not found.")
        elif user.role.name not in ['super_admin', 'admin_staff', 'hod']:
            from rest_framework.exceptions import ValidationError
            raise ValidationError("You do not have permission to create elective selections.")
        selection = serializer.save()

        create_audit_log(
            user=user,
            action='CREATE',
            module='elective_selection',
            description=f"{selection.student.student_id} chose {selection.chosen_elective_subject.subject.name}",
            request=self.request,
            new_value=ElectiveSelectionListSerializer(selection).data
        )


class ElectiveSelectionDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = ElectiveSelectionListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = ElectiveSelection.objects.select_related(
            'student', 'student__user', 'course_year',
            'chosen_elective_subject__subject', 'approved_by'
        ).all()

        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            return queryset
        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(student__department=dept)
            return queryset.none()
        if user.role.name == 'student':
            if hasattr(user, 'student_profile'):
                return queryset.filter(student=user.student_profile)
            return queryset.none()
        return queryset.none()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        user = request.user
        if user.role.name == 'student' and instance.is_approved:
            return Response({"error": "An approved selection cannot be deleted. Contact your HOD."}, status=status.HTTP_403_FORBIDDEN)
        if user.role.name not in ['super_admin', 'admin_staff', 'hod', 'student']:
            return Response({"error": "You do not have permission to delete this selection."}, status=status.HTTP_403_FORBIDDEN)
        create_audit_log(
            user=user,
            action='DELETE',
            module='elective_selection',
            description=f"Deleted elective selection for {instance.student.student_id}",
            request=request
        )
        return super().destroy(request, *args, **kwargs)


class ElectiveSelectionApproveView(APIView):
    permission_classes = [IsAuthenticated, IsSuperAdminOrHODOrAdminStaff]

    @swagger_auto_schema(request_body=ElectiveSelectionUpdateSerializer)
    def patch(self, request, pk):
        selection = ElectiveSelection.objects.filter(pk=pk).first()
        if not selection:
            return Response({"error": "Elective selection not found."}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        if 'is_approved' not in request.data:
            return Response({"error": "is_approved is required."}, status=status.HTTP_400_BAD_REQUEST)
        is_approved = request.data.get('is_approved')

        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if not dept or selection.student.department != dept:
                return Response({"error": "You can only approve selections for your department."}, status=status.HTTP_403_FORBIDDEN)

        serializer = ElectiveSelectionUpdateSerializer(
            selection,
            data={'is_approved': is_approved, 'remarks': request.data.get('remarks', selection.remarks)},
            partial=True,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        selection.approved_by = user
        selection.approved_at = timezone.now()
        serializer.save()

        if selection.is_approved:
            StudentSubjectRegistration.objects.get_or_create(
                student=selection.student,
                course_subject=selection.chosen_elective_subject,
                defaults={'status': 'registered', 'institution_id': selection.institution_id}
            )
        else:
            StudentSubjectRegistration.objects.filter(
                student=selection.student,
                course_subject=selection.chosen_elective_subject
            ).delete()

        create_audit_log(
            user=user,
            action='UPDATE',
            module='elective_selection',
            description=f"{'Approved' if selection.is_approved else 'Rejected'} {selection.chosen_elective_subject.subject.name} for {selection.student.student_id}",
            request=request,
            new_value=ElectiveSelectionListSerializer(selection).data
        )

        return Response(ElectiveSelectionListSerializer(selection).data)

