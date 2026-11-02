from django.conf import settings
from django.shortcuts import render, get_object_or_404
from django.db.models import Count, Q, F, Exists, OuterRef
from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.exceptions import ValidationError, PermissionDenied
from django.http import Http404
import logging

logger = logging.getLogger(__name__)

from student.models import Student
from student.services import EnrollmentService
from accounts.models import CustomUser, Role
from academic.models import AcademicYear

from .models import AdmissionCycle, AdmissionApplication, AdmissionDocument, MeritList
from .serializers import (
    AdmissionCycleListSerializer,
    AdmissionCycleDetailSerializer,
    AdmissionCycleCreateSerializer,
    AdmissionCycleUpdateSerializer,
    AdmissionApplicationListSerializer,
    AdmissionApplicationDetailSerializer,
    AdmissionApplicationCreateSerializer,
    AdmissionApplicationUpdateSerializer,
    AdmissionDocumentSerializer,
    AdmissionDocumentUploadSerializer,
    MeritListSerializer,
    GenerateMeritListSerializer,
    UpdateApplicationStatusSerializer,
)


def _send_whatsapp_for_notification(notification):
    """Best-effort auto-send of a notification over WhatsApp. Never raises."""
    from utils.notify import send_whatsapp_auto
    return send_whatsapp_auto(notification)


def _send_email_for_notification(notification):
    """Best-effort auto-send of a notification over email. Never raises."""
    from utils.notify import send_email_auto
    return send_email_auto(notification)


def _send_whatsapp_text(phone, body):
    """Best-effort direct WhatsApp text send to an applicant phone. Never raises."""
    try:
        if phone:
            from utils.whatsapp import send_text_message
            send_text_message(phone, body)
    except Exception:
        logger.exception("WhatsApp text send failed to %s", phone)


def _send_email_text(to_email, subject, body, **kwargs):
    """Best-effort direct email send to an applicant address. Never raises."""
    try:
        if to_email:
            from utils.email import send_email_text
            send_email_text(to_email, subject, body, **kwargs)
    except Exception:
        logger.exception("Email text send failed to %s", to_email)


def _program_label(application, student=None):
    label = ""
    if student is not None and student.program:
        label = student.program.name
    elif application.admission_cycle and application.admission_cycle.program:
        label = application.admission_cycle.program.name
    elif application.program_preference_1:
        label = application.program_preference_1.name
    return label


def notify_application_submitted(application):
    """Email + WhatsApp the applicant their application number. Public flow: no account."""
    try:
        program_label = _program_label(application)
        body = (
            f"Your admission application has been submitted. "
            f"Application No: {application.application_number}."
        )
        if program_label:
            body += f" Program: {program_label}."
        body += " Track status on the admissions portal."
        try:
            from utils.whatsapp import send_whatsapp_template_or_text
            send_whatsapp_template_or_text(
                application.phone,
                template_name='admission_application_submitted',
                params=[application.first_name or '', application.application_number or '', _program_label(application)],
                fallback_text=body,
            )
        except Exception:
            _send_whatsapp_text(application.phone, body)
        from utils.email import context_rows
        _send_email_text(
            application.email,
            "Admission Application Submitted",
            body,
            template_name="emails/admission_applied_email.html",
            context={
                "institution": getattr(application, "institution", None),
                "context_rows": context_rows({
                    "Application No.": application.application_number,
                    "Program": program_label,
                }),
                "cta_label": "Track Your Application",
            },
        )
    except Exception:
        logger.exception("Admission submitted notification failed for %s", application.pk)


def notify_enrollment(application, student=None):
    """Notify the new student (in-app welcome + WhatsApp + email to student & admins).

    The WhatsApp fan-out is exactly-once (see utils/whatsapp.py); the frontend
    "Send WhatsApp" action may still force a re-send if needed. Returns the
    created notification (or None) so callers can expose it for the button.
    """
    notification = None
    try:
        if student is None and application.student:
            student = application.student

        program_label = _program_label(application, student)

        # B) Email the applicant the enrollment confirmation (WhatsApp is button-driven)
        body = f"Your application {application.application_number} has been enrolled."
        if program_label:
            body += f" Welcome to {program_label}!"
        from utils.email import context_rows
        _send_email_text(
            application.email,
            "Admission Enrollment Confirmed",
            body,
            template_name="emails/admission_confirmed_email.html",
            context={
                "institution": getattr(application, "institution", None),
                "context_rows": context_rows({
                    "Application No.": application.application_number,
                    "Program": program_label,
                }),
                "cta_label": "Login to Portal",
            },
        )

        # C) In-app welcome notification for the new student + admin staff
        from notification.models import Notification

        target_user_ids = [student.user_id] if student is not None and student.user_id else []
        institution_label = ""
        if application.institution:
            institution_label = application.institution.name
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
            sent_by=None,
            target_users=target_user_ids,
            target_roles=['super_admin', 'admin_staff'],
            sent_at=timezone.now(),
        )

        # Auto-send welcome_student WhatsApp template (no DB setup required)
        try:
            from utils.whatsapp import send_whatsapp_template
            if student is not None and getattr(student, 'user', None) and getattr(student.user, 'phone', None):
                result = send_whatsapp_template(
                    phone=student.user.phone,
                    template_name="welcome_student",
                    params=[
                        "CampusOS",
                        student.user.first_name or application.first_name or "Student",
                        program_label or "N/A",
                    ],
                )
                import logging
                logging.getLogger(__name__).info("WhatsApp welcome send result: %s", result)
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning("WhatsApp welcome send failed: %s", e)

        _send_whatsapp_for_notification(notification)
        _send_email_for_notification(notification)
    except Exception:
        logger.exception("Admission enrollment notification failed for %s", application.pk)
    return notification


def admissions_dashboard(request):
    """Admissions dashboard view."""
    from django.db.models import Count

    # Get statistics
    total_applications = AdmissionApplication.objects.count()
    current_year_apps = AdmissionApplication.objects.filter(
        created_at__year=timezone.now().year
    ).count()

    # Applications by status
    status_breakdown = AdmissionApplication.objects.values('status').annotate(
        count=Count('id')
    ).order_by('-count')

    # Applications by category
    category_breakdown = AdmissionApplication.objects.values('category').annotate(
        count=Count('id')
    ).order_by('-count')

    # Recent applications
    recent_applications = AdmissionApplication.objects.select_related(
        'admission_cycle', 'admission_cycle__program'
    ).order_by('-created_at')[:10]

    context = {
        'total_applications': total_applications,
        'current_year_apps': current_year_apps,
        'status_breakdown': status_breakdown,
        'category_breakdown': category_breakdown,
        'recent_applications': recent_applications,
    }

    return render(request, 'admissions/dashboard.html', context)


def admissions_statistics(request):
    """Detailed admission statistics view."""
    from django.db.models import Count, Sum, Case, When, IntegerField
    from academic.models import Department, Program

    # Admission Application statistics
    total_applications = AdmissionApplication.objects.count()
    current_year = timezone.now().year
    current_year_apps = AdmissionApplication.objects.filter(
        created_at__year=current_year
    ).count()

    # Status breakdown for applications
    status_breakdown = AdmissionApplication.objects.values('status').annotate(
        count=Count('id')
    ).order_by('-count')

    # Category breakdown
    category_breakdown = AdmissionApplication.objects.values('category').annotate(
        count=Count('id')
    ).order_by('-count')

    # Program-wise statistics (based on applications)
    program_stats = []
    for prog in Program.objects.all():
        prog_apps = AdmissionApplication.objects.filter(
            Q(program_preference_1=prog) | Q(program_preference_2=prog)
        )
        program_stats.append({
            'name': prog.short_name or prog.name,
            'total': prog_apps.count(),
            'applied': prog_apps.filter(status='applied').count(),
            'shortlisted': prog_apps.filter(status='shortlisted').count(),
            'offered': prog_apps.filter(status='offered').count(),
            'accepted': prog_apps.filter(status='accepted').count(),
            'enrolled': prog_apps.filter(status='enrolled').count(),
        })

    # Admission cycle statistics
    cycle_stats = []
    for cycle in AdmissionCycle.objects.select_related('academic_year', 'program').all():
        cycle_apps = AdmissionApplication.objects.filter(admission_cycle=cycle)
        cycle_stats.append({
            'name': f"{cycle.name} ({cycle.program.short_name})",
            'year': cycle.academic_year.year if cycle.academic_year else '-',
            'total': cycle_apps.count(),
            'applied': cycle_apps.filter(status='applied').count(),
            'enrolled': cycle_apps.filter(status='enrolled').count(),
        })

    # Recent applications (last 30 days)
    from datetime import timedelta
    thirty_days_ago = timezone.now() - timedelta(days=30)
    recent_applications = AdmissionApplication.objects.select_related(
        'admission_cycle', 'admission_cycle__program'
    ).filter(
        created_at__gte=thirty_days_ago
    ).order_by('-created_at')[:10]

    context = {
        'total_applications': total_applications,
        'current_year_apps': current_year_apps,
        'current_year': current_year,
        'status_breakdown': status_breakdown,
        'category_breakdown': category_breakdown,
        'program_stats': program_stats,
        'cycle_stats': cycle_stats,
        'recent_applications': recent_applications,
    }

    return render(request, 'admissions/statistics.html', context)


# =============================================================================
# REST API ViewSets
# =============================================================================

class AdmissionCycleViewSet(viewsets.ModelViewSet):
    """ViewSet for AdmissionCycle CRUD operations."""

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return queryset with related data."""
        queryset = AdmissionCycle.objects.select_related(
            'academic_year', 'program', 'created_by'
        ).all()

        # Filters
        search = self.request.query_params.get('search', '')
        academic_year = self.request.query_params.get('academic_year', '')
        program = self.request.query_params.get('program', '')
        status_param = self.request.query_params.get('status', '')

        if search:
            queryset = queryset.filter(name__icontains=search)
        if academic_year:
            queryset = queryset.filter(academic_year_id=academic_year)
        if program:
            queryset = queryset.filter(program_id=program)
        if status_param:
            queryset = queryset.filter(status=status_param)

        return queryset

    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == 'list':
            return AdmissionCycleListSerializer
        elif self.action == 'create':
            return AdmissionCycleCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return AdmissionCycleUpdateSerializer
        return AdmissionCycleDetailSerializer

    def perform_create(self, serializer):
        """Set created_by and institution on creation."""
        from institution.models import get_current_institution
        institution = get_current_institution()
        serializer.save(created_by=self.request.user, institution=institution)

    def get_permissions(self):
        """Restrict modifications to admin users only."""
        if self.action == 'list':
            permission_classes = [AllowAny]
        elif self.action in ['create', 'update', 'partial_update', 'destroy']:
            permission_classes = [IsAuthenticated]
            # Check if user has admin role (only if authenticated)
            if self.request.user.is_authenticated and self.request.user.role.name not in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
                raise PermissionDenied("Only admins can manage admission cycles.")
        else:
            permission_classes = [IsAuthenticated]
        return [perm() for perm in permission_classes]


class AdmissionApplicationViewSet(viewsets.ModelViewSet):
    """ViewSet for AdmissionApplication CRUD operations."""

    def get_queryset(self):
        """Return queryset with related data."""
        queryset = AdmissionApplication.objects.select_related(
            'admission_cycle', 'admission_cycle__program', 'admission_cycle__academic_year',
            'program_preference_1', 'program_preference_2', 'created_by'
        ).all()

        # Filter out enrolled applications whose student has been deleted (is_active=False)
        # Annotate with whether an active student exists for this application's email
        active_student_exists = Student.objects.filter(
            user__email=OuterRef('email'),
            user__is_active=True
        )
        queryset = queryset.annotate(
            has_active_student=Exists(active_student_exists)
        ).exclude(
            Q(status='enrolled') & ~Q(has_active_student=True)
        )

        # Filters
        search = self.request.query_params.get('search', '')
        cycle = self.request.query_params.get('admission_cycle', '')
        status_param = self.request.query_params.get('status', '')
        category = self.request.query_params.get('category', '')

        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search) |
                Q(application_number__icontains=search)
            )
        if cycle:
            queryset = queryset.filter(admission_cycle_id=cycle)
        if status_param:
            queryset = queryset.filter(status=status_param)
        if category:
            queryset = queryset.filter(category=category)

        return queryset

    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == 'list':
            return AdmissionApplicationListSerializer
        elif self.action == 'create':
            return AdmissionApplicationCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return AdmissionApplicationUpdateSerializer
        return AdmissionApplicationDetailSerializer

    def perform_create(self, serializer):
        """Set created_by and institution on creation."""
        from institution.models import get_current_institution

        application = serializer.save(
            created_by=self.request.user if self.request.user.is_authenticated else None,
            institution=get_current_institution(),
        )

        # Scenario A: notify the applicant with their application number
        notify_application_submitted(application)

    def get_permissions(self):
        """Allow anonymous access to list action for email validation."""
        if self.action == 'list':
            permission_classes = [AllowAny]
        else:
            permission_classes = [IsAuthenticated]
        return [perm() for perm in permission_classes]

    def create(self, request, *args, **kwargs):
        """Override create to include duplicate warning in response."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = self.perform_create(serializer)

        # Check if there were duplicate warnings
        duplicate_info = getattr(serializer, '_duplicate_applications', [])

        # Serialize the created application
        application = result['application'] if isinstance(result, dict) else result
        headers = self.get_success_headers(serializer.data)

        # Prepare response with duplicate warning if applicable
        response_data = AdmissionApplicationDetailSerializer(application).data

        if duplicate_info:
            # Serialize duplicate applications
            duplicate_serialized = AdmissionApplicationListSerializer(duplicate_info, many=True).data
            response_data['duplicate_warning'] = {
                'message': f'Warning: {len(duplicate_info)} similar application(s) already exist for this person in the same admission cycle.',
                'duplicates': duplicate_serialized
            }

        return Response(response_data, status=status.HTTP_201_CREATED, headers=headers)

    @action(detail=False, methods=['post'], url_path='update-status')
    def update_status(self, request):
        """Bulk update application status with state machine validation."""
        try:
            serializer = UpdateApplicationStatusSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
        except Exception as e:
            # Better error handling for validation failures
            error_detail = str(e)
            if 'application_ids' in error_detail.lower():
                return Response({
                    'success': False,
                    'error': 'Invalid application IDs provided',
                    'detail': 'Please provide a valid list of application IDs'
                }, status=status.HTTP_400_BAD_REQUEST)
            elif 'new_status' in error_detail.lower():
                return Response({
                    'success': False,
                    'error': 'Invalid status value',
                    'detail': f'Valid statuses are: applied, shortlisted, waitlisted, offered, accepted, rejected, cancelled, enrolled'
                }, status=status.HTTP_400_BAD_REQUEST)
            else:
                return Response({
                    'success': False,
                    'error': 'Validation failed',
                    'detail': error_detail
                }, status=status.HTTP_400_BAD_REQUEST)

        application_ids = serializer.validated_data['application_ids']
        new_status = serializer.validated_data['new_status']
        remarks = serializer.validated_data.get('remarks', '')

        # Check permissions
        if not request.user.is_authenticated or request.user.role.name not in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
            raise PermissionDenied("Only admins can update application status.")

        # Validate state transitions - allow forward movement and terminal statuses
        status_order = ['applied', 'shortlisted', 'waitlisted', 'offered', 'accepted', 'enrolled']
        terminal_statuses = ['rejected', 'cancelled']

        # Build valid transitions - can move to any forward status or terminal
        # NOTE: the loop variable must NOT be named `status` - it would shadow
        # the rest_framework.status module and crash the error handling above
        valid_transitions = {}
        for idx, status_value in enumerate(status_order):
            valid_transitions[status_value] = [
                *status_order[idx + 1:],  # All forward statuses
                *terminal_statuses  # Can always go to terminal
            ]

        # Terminal statuses cannot be changed
        for status_value in terminal_statuses:
            valid_transitions[status_value] = []

        # Wrap in transaction to ensure all changes are committed together
        with transaction.atomic():
            applications = AdmissionApplication.objects.filter(id__in=application_ids)
            logger.info(f"Found {applications.count()} applications out of {len(application_ids)} requested IDs")

            updated_count = 0
            enrolled_count = 0
            errors = []
            notification_ids = []

            for app in applications:
                current_status = app.status
                if new_status not in valid_transitions.get(current_status, []):
                    errors.append(
                        f"Application {app.application_number}: Cannot transition from {current_status} to {new_status}"
                    )
                    continue

                # Special check for enrollment: prevent duplicate enrollments in same cycle
                if new_status == 'enrolled':
                    # Check if the same person already has an enrolled application in this cycle
                    enrolled_duplicates = AdmissionApplication.objects.filter(
                        admission_cycle=app.admission_cycle,
                        email__iexact=app.email,
                        phone=app.phone,
                        date_of_birth=app.date_of_birth,
                        status='enrolled'
                    ).exclude(id=app.id)

                    if enrolled_duplicates.exists():
                        duplicate_apps = enrolled_duplicates.values_list('application_number', flat=True)
                        error_msg = (
                            f"Application {app.application_number}: Cannot enroll - the same person already has "
                            f"enrolled application(s) in this cycle: {', '.join(duplicate_apps)}. "
                            f"Please cancel the existing enrollment first or use a different application."
                        )
                        errors.append(error_msg)
                        logger.warning(error_msg)
                        continue

                # Special handling for enrollment - create student record
                if new_status == 'enrolled':
                    try:
                        from student.services import find_student_for_application
                        # Emails may be shared (parent email for siblings) - resolve
                        # via link/name, not email alone
                        existing_student = find_student_for_application(app)

                        # Additional check: look for any student with same email + phone + DOB in same cycle
                        if not existing_student:
                            from student.models import Student
                            # Check for students with matching email + phone + DOB in the same admission cycle
                            matching_students = Student.objects.filter(
                                user__email__iexact=app.email,
                                phone=app.phone,
                                date_of_birth=app.date_of_birth,
                                admission_cycle=app.admission_cycle,
                                institution=app.institution
                            ).exclude(status__in=['withdrawn', 'transferred'])

                            if matching_students.exists():
                                existing_student = matching_students.first()
                                logger.info(f"Found matching student {existing_student.student_id} for application {app.application_number} via email+phone+DOB match")

                        if not existing_student:
                            enrollment_service = EnrollmentService()
                            student = enrollment_service.convert_application_to_student(app)
                            # Link the admission application to the created student
                            app.student = student
                            enrolled_count += 1
                        else:
                            # Link the existing student to this application and
                            # make sure its status reflects the enrollment
                            app.student = existing_student
                            if existing_student.status != 'enrolled':
                                existing_student.status = 'enrolled'
                                existing_student.save()
                            enrolled_count += 1
                    except Exception as e:
                        import traceback
                        error_msg = f"Application {app.application_number}: Failed to create student record - {str(e)}"
                        errors.append(error_msg)
                        # Log the full traceback for debugging
                        logger.error(f"Enrollment error for application {app.application_number}:")
                        logger.error(traceback.format_exc())
                        # Skip the status flip below so a failed conversion does not
                        # leave the application half-updated (previously it was
                        # pre-flipped to 'accepted' even when enrollment failed)
                        continue

                app.status = new_status
                if remarks:
                    app.remarks = f"{app.remarks}\n" if app.remarks else ""
                    app.remarks += f"[{timezone.now().strftime('%Y-%m-%d %H:%M')}] {remarks}"
                app.save()
                logger.info(f"Updated application {app.application_number} to status {new_status}")
                if new_status == 'enrolled' and app.student:
                    notification = notify_enrollment(app)
                    if notification:
                        notification_ids.append(notification.pk)
                updated_count += 1

            logger.info(f"Transaction complete: {updated_count} applications updated, {len(errors)} errors")

            if errors:
                from rest_framework import status as rf_status
                return Response({
                    'success': updated_count > 0,
                    'updated_count': updated_count,
                    'enrolled_count': enrolled_count,
                    'notification_ids': notification_ids,
                    'errors': errors
                }, status=rf_status.HTTP_207_MULTI_STATUS if updated_count > 0 else rf_status.HTTP_400_BAD_REQUEST)

            message = f'{updated_count} applications updated successfully'
            if enrolled_count > 0:
                message += f'. {enrolled_count} student records created.'

            return Response({
                'success': True,
                'updated_count': updated_count,
                'enrolled_count': enrolled_count,
                'notification_ids': notification_ids,
                'message': message
            })

    @action(detail=True, methods=['post'], url_path='enroll')
    def enroll(self, request, pk=None):
        """Convert an accepted application to a student record."""
        application = self.get_object()

        # Check permissions
        if not request.user.is_authenticated or request.user.role.name not in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
            raise PermissionDenied("Only admins can enroll applications.")

        # Check if student record already exists for this application
        from student.models import Student
        from student.services import find_student_for_application
        # Emails may be shared (parent email for siblings) - resolve via
        # link/name, not email alone
        existing_student = find_student_for_application(application)

        if existing_student:
            # Student already exists - make sure status reflects enrollment
            if existing_student.status != 'enrolled':
                existing_student.status = 'enrolled'
                existing_student.save()
            # Link and update application status if needed
            application.student = existing_student
            notification = None
            if application.status != 'enrolled':
                application.status = 'enrolled'
                application.save()
                notification = notify_enrollment(application, existing_student)
            return Response({
                'success': True,
                'message': 'Student already exists for this application',
                'student_id': existing_student.student_id,
                'student_email': existing_student.user.email,
                'notification_id': notification.pk if notification else None,
            }, status=status.HTTP_200_OK)

        # Validate status - allow enrollment from any status except terminal 'rejected' or 'cancelled'
        if application.status == 'rejected':
            raise ValidationError("Cannot enroll a rejected application.")
        if application.status == 'cancelled':
            raise ValidationError("Cannot enroll a cancelled application.")

        # Track original status for message
        original_status = application.status

        # Use EnrollmentService to convert to student
        try:
            enrollment_service = EnrollmentService()
            student = enrollment_service.convert_application_to_student(application)

            # Update application status to enrolled
            notification = None
            if application.status != 'enrolled':
                application.status = 'enrolled'
                application.save()
                notification = notify_enrollment(application, student)

            message = f'Application enrolled successfully (progressed from {original_status})'
            if original_status == 'enrolled':
                message = 'Student record created for existing enrolled application'

            return Response({
                'success': True,
                'message': message,
                'student_id': student.student_id,
                'student_email': student.user.email,
                'notification_id': notification.pk if notification else None,
            }, status=status.HTTP_200_OK)

        except Exception as e:
            import traceback
            logger.error(f"Enrollment failed for application {application.id}: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            return Response({
                'success': False,
                'error': str(e),
                'detail': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get_permissions(self):
        """Set permissions based on action."""
        if self.action in ['create']:
            # Public access for creation (handled in serializer)
            permission_classes = [AllowAny]
        elif self.action in ['update', 'partial_update', 'destroy', 'update_status', 'enroll']:
            permission_classes = [IsAuthenticated]
            if self.request.user.is_authenticated:
                user_role = getattr(self.request.user, 'role', None)
                if not user_role or user_role.name not in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
                    raise PermissionDenied("Only admins can modify applications.")
        else:
            permission_classes = [IsAuthenticated]

        return [perm() for perm in permission_classes]


class AdmissionDocumentViewSet(viewsets.ModelViewSet):
    """ViewSet for AdmissionDocument CRUD operations."""

    queryset = AdmissionDocument.objects.select_related('application', 'verified_by').all()
    serializer_class = AdmissionDocumentSerializer

    def get_serializer_class(self):
        """Return appropriate serializer based on action."""
        if self.action == 'create':
            return AdmissionDocumentUploadSerializer
        return AdmissionDocumentSerializer

    @action(detail=True, methods=['post'], url_path='verify')
    def verify_document(self, request, pk=None):
        """Verify a document."""
        document = self.get_object()

        # Check permissions
        if not request.user.is_authenticated or request.user.role.name not in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
            raise PermissionDenied("Only admins can verify documents.")

        document.is_verified = True
        document.verified_by = request.user
        document.verified_at = timezone.now()
        document.save()

        serializer = self.get_serializer(document)
        return Response(serializer.data)

    def get_permissions(self):
        """Set permissions based on action."""
        if self.action == 'create':
            permission_classes = [AllowAny]
        elif self.action in ['update', 'partial_update', 'destroy', 'verify_document']:
            permission_classes = [IsAuthenticated]
            if self.request.user.is_authenticated and self.request.user.role.name not in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
                raise PermissionDenied("Only admins can modify documents.")
        else:
            permission_classes = [IsAuthenticated]

        return [perm() for perm in permission_classes]


class MeritListViewSet(viewsets.ReadOnlyModelViewSet):
    """ReadOnly ViewSet for MeritList operations."""

    queryset = MeritList.objects.select_related(
        'application', 'admission_cycle', 'application__admission_cycle'
    ).all()
    serializer_class = MeritListSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'], url_path='generate')
    def generate_merit_list(self, request):
        """Generate merit list for a given admission cycle."""
        serializer = GenerateMeritListSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        cycle_id = serializer.validated_data['cycle_id']

        # Check permissions
        if not request.user.is_authenticated or request.user.role.name not in ['platform_admin', 'super_admin', 'admin_staff', 'principal']:
            raise PermissionDenied("Only admins can generate merit lists.")

        try:
            cycle = AdmissionCycle.objects.get(id=cycle_id)
        except AdmissionCycle.DoesNotExist:
            return Response({
                'error': 'Admission cycle not found'
            }, status=status.HTTP_404_NOT_FOUND)

        # Get applications for this cycle with merit scores
        applications = AdmissionApplication.objects.filter(
            admission_cycle=cycle,
            status__in=['applied', 'shortlisted']
        ).exclude(merit_score__isnull=True)

        # Clear existing merit list for this cycle
        MeritList.objects.filter(admission_cycle=cycle).delete()

        # Generate merit list
        merit_entries = []
        # Sort by merit score descending
        sorted_apps = applications.order_by('-merit_score')

        for rank, app in enumerate(sorted_apps, start=1):
            merit_entry = MeritList.objects.create(
                admission_cycle=cycle,
                application=app,
                rank=rank,
                category_rank=rank  # Simplified, can be enhanced
            )
            merit_entries.append(merit_entry)

            # Update application status to shortlisted
            app.status = 'shortlisted'
            app.save()

        return Response({
            'success': True,
            'message': f'Merit list generated successfully',
            'total_ranked': len(merit_entries),
            'cycle_name': cycle.name
        }, status=status.HTTP_201_CREATED)


# =============================================================================
# Public API View (for unauthenticated application submission)
# =============================================================================

@api_view(['POST'])
@permission_classes([AllowAny])
def public_application_submit(request):
    """Public API endpoint for submitting admission applications.

    Accepts an ``institution`` short_name (in body or query param) to scope
    the submission to a specific institute. The application, its email-duplicate
    check, and program/cycle validation are all scoped to that institution.
    """
    from institution.models import Institution, set_current_institution, clear_institution

    short_name = request.data.get('institution') or request.query_params.get('institution')
    institution = None
    if short_name:
        institution = get_object_or_404(Institution, short_name=short_name, is_active=True)
        if not _allowed_institution_access(request, institution):
            raise Http404("Institution not found.")

    try:
        if institution:
            set_current_institution(institution)

        serializer = AdmissionApplicationCreateSerializer(data=request.data, context={'request': request})

        if serializer.is_valid():
            try:
                application = serializer.save(institution=institution)
                # Scenario A: notify the applicant with their application number
                notify_application_submitted(application)
                response_data = {
                    'success': True,
                    'application_number': application.application_number,
                    'message': 'Application submitted successfully'
                }
                return Response(response_data, status=status.HTTP_201_CREATED)
            except Exception as e:
                return Response({
                    'success': False,
                    'error': str(e)
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response({
            'success': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    finally:
        clear_institution()


def _allowed_institution_access(request, institution):
    """True when the authenticated user may access the given institution.

    Anonymous users and platform admins (no institution) are allowed.
    Staff users are restricted to their own institution so that College A
    staff can never see or open College B's application form/data.
    """
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return True
    user_institution = getattr(user, 'institution', None)
    if user_institution is None:
        return True
    return user_institution.id == institution.id


def _resolve_institution_from_path(short_name_or_path):
    """Return the active institution named by a short name or path-like string.

    A past bug could emit QR URLs with a doubled segment, e.g.
    "/apply-now/Mahesh PUC/apply-now/Mahesh PUC/", so the incoming string may
    contain extra path segments around the real short name. Each segment (after
    URL-decoding) is tried against active institutions so those URLs recover to
    the canonical form instead of 404ing.
    """
    from urllib.parse import unquote

    from institution.models import Institution

    exact = Institution.objects.filter(short_name=short_name_or_path, is_active=True).first()
    if exact is not None:
        return exact
    for segment in short_name_or_path.split("/"):
        segment = unquote(segment).strip()
        if not segment:
            continue
        institution = Institution.objects.filter(short_name=segment, is_active=True).first()
        if institution is not None:
            return institution
    return None


def public_admission_form(request, short_name):
    """Render the admission application form for a specific institution."""
    from urllib.parse import unquote

    from institution.models import Institution, clear_institution
    from config.authentication import InstitutionAwareJWTAuthentication

    institution = _resolve_institution_from_path(short_name)
    if institution is None:
        raise Http404("No Institution matches the given query.")

    # Old QRs can carry a doubled segment (".../apply-now/X/apply-now/X/") which
    # arrives here as a slash-containing short_name (when the deployed URL
    # pattern routes it to this view). A clean short name — decoded or still
    # percent-encoded, e.g. "Impulse PUC" or "Impulse%20PUC" — is a single
    # segment with no slash and MUST render directly. Redirecting on it is what
    # caused the old redirect loop, so only malformed slash-containing paths
    # ever redirect, once, to the canonical clean URL.
    if '/' in unquote(short_name):
        from urllib.parse import quote
        from django.http import HttpResponseRedirect

        canonical = f"/apply-now/{quote(institution.short_name, safe='')}/"
        if unquote(request.path).rstrip('/') != unquote(canonical).rstrip('/'):
            return HttpResponseRedirect(canonical)

    try:
        # Decode JWT so institute-scoped staff restrictions apply on the page too
        try:
            auth_result = InstitutionAwareJWTAuthentication().authenticate(request)
            if auth_result is not None:
                request.user, _token = auth_result
        except Exception:
            pass

        if not _allowed_institution_access(request, institution):
            raise Http404("Institution not found.")

        # Authenticated staff see the form inside the app shell; anonymous
        # students (e.g. from a QR code) get the same form on a public page.
        base_template = 'base.html' if request.user.is_authenticated else 'public_base.html'
        return render(request, 'public_admission.html', {
            'institution': institution,
            'base_template': base_template,
        })
    finally:
        clear_institution()


def public_admission_redirect(request):
    """Redirect /apply-now/ to the first active institution's application form."""
    from urllib.parse import quote

    from django.http import HttpResponseRedirect
    from institution.models import Institution

    institution = Institution.objects.filter(is_active=True).order_by('name').first()
    if institution is None:
        raise Http404("No active institutions found.")
    return HttpResponseRedirect(f"/apply-now/{quote(institution.short_name, safe='')}/")


def public_admission_legacy_redirect(request, remainder):
    """Recover old/broken QR URLs that contain a doubled "apply-now" segment.

    A previous bug could encode URLs like
    "/apply-now/Mahesh%20PUC/apply-now/Mahesh%20PUC/" (short name appended onto
    a base that already contained "/apply-now/<short_name>/"). Those URLs no
    longer match the exact route, so this catch-all inspects each segment of
    the (already URL-decoded) remainder and redirects to the canonical clean
    "/apply-now/<short_name>/" page when one segment names an active
    institution. This lets already-printed QR codes keep working.
    """
    from urllib.parse import quote

    from django.http import HttpResponseRedirect

    institution = _resolve_institution_from_path(remainder)
    if institution is not None:
        return HttpResponseRedirect(f"/apply-now/{quote(institution.short_name, safe='')}/")
    raise Http404("No active institutions found.")


@api_view(['GET'])
@permission_classes([AllowAny])
def public_admission_lookup(request, short_name):
    """Public endpoint returning active/upcoming cycles and programs for an institution.

    Anonymous requests have no institution context, so the queryset is built
    while the institution context is temporarily set to the resolved institute.
    This keeps per-institute scoping: College A never sees College B's data.
    """
    from academic.models import Program, CourseSubject
    from academic.serializers import ProgramSerializer, CourseSubjectSerializer
    from institution.models import Institution, set_current_institution, clear_institution

    institution = _resolve_institution_from_path(short_name)
    if institution is None:
        raise Http404("No Institution matches the given query.")
    if not _allowed_institution_access(request, institution):
        raise Http404("Institution not found.")

    try:
        set_current_institution(institution)

        cycles = AdmissionCycle.objects.filter(
            status__in=['active', 'upcoming']
        ).select_related('academic_year', 'program')

        programs = Program.objects.filter(is_active=True)

        # Optional language electives grouped by program, so the application
        # form can present the right choices for the selected cycle.
        elective_languages = {}
        elective_subjects = CourseSubject.objects.filter(
            is_elective=True,
            course_year__year_number=1
        ).select_related('subject', 'course_year__program').order_by('subject__name')
        for course_subject in elective_subjects:
            program_id = course_subject.course_year.program_id
            elective_languages.setdefault(program_id, []).append(
                CourseSubjectSerializer(course_subject).data
            )

        return Response({
            'institution': {
                'id': institution.id,
                'name': institution.name,
                'short_name': institution.short_name,
            },
            'cycles': AdmissionCycleListSerializer(cycles, many=True).data,
            'programs': ProgramSerializer(programs, many=True).data,
            'elective_languages': elective_languages,
        })
    finally:
        clear_institution()


@api_view(['GET'])
@permission_classes([AllowAny])
def check_email_exists(request):
    """Check if an email is already registered in any admission application."""
    email = request.GET.get('email', '').strip().lower()

    if not email:
        return Response({'exists': False, 'message': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)

    # Check if email exists in admission applications
    exists = AdmissionApplication.objects.filter(email__iexact=email).exists()

    # Also check in users table
    user_exists = CustomUser.objects.filter(email__iexact=email).exists()

    return Response({
        'exists': exists or user_exists,
        'message': 'This email is already registered' if (exists or user_exists) else 'Email is available'
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def check_phone_exists(request):
    """Check if a phone number is already registered in any admission application."""
    phone = request.GET.get('phone', '').strip()

    if not phone:
        return Response({'exists': False, 'message': 'Phone number is required'}, status=status.HTTP_400_BAD_REQUEST)

    # Check if phone exists in admission applications
    exists = AdmissionApplication.objects.filter(phone=phone).exists()

    # Also check in students table (through user relationship)
    student_exists = Student.objects.filter(phone=phone).exists()

    return Response({
        'exists': exists or student_exists,
        'message': 'This phone number is already registered' if (exists or student_exists) else 'Phone number is available'
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def check_duplicate_application(request):
    """Check if a duplicate application exists for the same person in the same admission cycle."""
    email = request.GET.get('email', '').strip().lower()
    phone = request.GET.get('phone', '').strip()
    date_of_birth = request.GET.get('date_of_birth', '')
    first_name = request.GET.get('first_name', '').strip().lower()
    last_name = request.GET.get('last_name', '').strip().lower()
    admission_cycle_id = request.GET.get('admission_cycle', '')

    if not all([email, phone, date_of_birth, first_name, last_name, admission_cycle_id]):
        return Response({
            'has_duplicates': False,
            'message': 'All fields (email, phone, date_of_birth, first_name, last_name, admission_cycle) are required'
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        admission_cycle = AdmissionCycle.objects.get(id=admission_cycle_id)
    except AdmissionCycle.DoesNotExist:
        return Response({
            'has_duplicates': False,
            'message': 'Admission cycle not found'
        }, status=status.HTTP_404_NOT_FOUND)

    # Check for duplicates in the same admission cycle
    # Match on email + phone + DOB (primary identifiers)
    duplicates = AdmissionApplication.objects.filter(
        admission_cycle=admission_cycle,
        email__iexact=email,
        phone=phone,
        date_of_birth=date_of_birth
    ).exclude(
        status__in=['rejected', 'cancelled']
    )

    if duplicates.exists():
        duplicate_data = AdmissionApplicationListSerializer(duplicates, many=True).data
        return Response({
            'has_duplicates': True,
            'message': f'{duplicates.count()} similar application(s) already exist for this person in the same admission cycle.',
            'duplicates': duplicate_data
        })

    # Check for name + DOB + phone match (for shared email scenarios)
    name_duplicates = AdmissionApplication.objects.filter(
        admission_cycle=admission_cycle,
        first_name__iexact=first_name,
        last_name__iexact=last_name,
        date_of_birth=date_of_birth,
        phone=phone
    ).exclude(
        status__in=['rejected', 'cancelled']
    )

    if name_duplicates.exists():
        duplicate_data = AdmissionApplicationListSerializer(name_duplicates, many=True).data
        return Response({
            'has_duplicates': True,
            'message': f'{name_duplicates.count()} similar application(s) already exist for this person in the same admission cycle.',
            'duplicates': duplicate_data
        })

    return Response({
        'has_duplicates': False,
        'message': 'No duplicate applications found'
    })


def application_form_qr(request):
    """Staff page shell for listing application form QR codes per institute.

    The shell is static; the actual (institution-scoped) QR data is fetched
    client-side from the authenticated API endpoint so that the JWT in the
    browser's Authorization header is actually seen by the server.
    """
    return render(request, 'admissions/application_form_qr.html')


def _qr_png_bytes(form_url):
    """Return raw PNG bytes of a QR code encoding the given URL."""
    import io

    try:
        import qrcode
    except ImportError:
        raise RuntimeError(
            "The 'qrcode' package is not installed. Run: pip install qrcode"
        ) from None

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(form_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def _qr_form_url(request, short_name):
    """Absolute application-form URL for a QR code.

    Uses the configured SITE_URL when set (for hosted deployments behind a
    proxy where the request Host may not be the public domain); otherwise falls
    back to building the URL from the current request.

    SITE_URL is normalized to its origin (scheme + host) so a value that was
    accidentally saved with a path (e.g. ".../apply-now/Mahesh PUC/") cannot
    produce a doubled "/apply-now/<short_name>/" segment in the QR. The short
    name itself is percent-encoded so spaces never reach the QR unencoded.
    """
    from urllib.parse import urlparse, quote

    base = settings.SITE_URL or request.build_absolute_uri("/")
    parsed = urlparse(base)
    if parsed.scheme and parsed.netloc:
        base = f"{parsed.scheme}://{parsed.netloc}"
    base = base.rstrip("/")
    return f"{base}/apply-now/{quote(short_name, safe='')}/"


def _qr_payload(request, institution):
    """Build the API payload (name, form URL, QR data URL) for an institution."""
    import base64

    form_url = _qr_form_url(request, institution.short_name)

    qr_data_url = "data:image/png;base64," + base64.b64encode(_qr_png_bytes(form_url)).decode("ascii")

    return {
        'name': institution.name,
        'short_name': institution.short_name,
        'form_url': form_url,
        'qr_data_url': qr_data_url,
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def application_form_qr_list(request):
    """Authenticated list of institutions with their application form QR codes.

    College staff (with an institution) only see their own institute; platform
    admins (no institution) see every active institute.
    """
    from institution.models import Institution

    institutions = Institution.objects.filter(is_active=True).order_by('name')

    user_institution = getattr(request.user, 'institution', None)
    if user_institution is not None:
        institutions = institutions.filter(id=user_institution.id)

    try:
        return Response([_qr_payload(request, inst) for inst in institutions])
    except RuntimeError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def application_form_qr_detail(request, short_name):
    """Authenticated single institution application form QR."""
    institution = _resolve_institution_from_path(short_name)
    if institution is None:
        raise Http404("No Institution matches the given query.")

    if not _allowed_institution_access(request, institution):
        raise Http404("Institution not found.")

    try:
        return Response(_qr_payload(request, institution))
    except RuntimeError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([AllowAny])
def application_form_qr_download(request, short_name):
    """Return the QR PNG as a file attachment download for an institute.

    Mirrors the project's authenticated file-download pattern (see student
    DocumentDownloadView): the JWT may be passed via ``?token=`` because an
    ``<a>``/``window.open`` download cannot send the Authorization header.
    """
    from django.http import HttpResponse
    from rest_framework_simplejwt.authentication import JWTAuthentication

    institution = _resolve_institution_from_path(short_name)
    if institution is None:
        raise Http404("No Institution matches the given query.")

    user = request.user
    token_param = request.query_params.get('token')
    if not user.is_authenticated and token_param:
        try:
            validated_token = JWTAuthentication().get_validated_token(token_param)
            user = JWTAuthentication().get_user(validated_token)
            request.user = user
        except Exception:
            return Response({"error": "Invalid or expired token"}, status=status.HTTP_401_UNAUTHORIZED)

    if not user.is_authenticated:
        return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    if not _allowed_institution_access(request, institution):
        raise Http404("Institution not found.")

    try:
        form_url = _qr_form_url(request, institution.short_name)

        response = HttpResponse(_qr_png_bytes(form_url), content_type="image/png")
        response["Content-Disposition"] = f'attachment; filename="application-form-qr-{institution.short_name}.png"'
        return response
    except RuntimeError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)