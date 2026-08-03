from django.shortcuts import render, get_object_or_404
from django.db.models import Count, Q, F, Exists, OuterRef
from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework.exceptions import ValidationError, PermissionDenied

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


def admissions_dashboard(request):
    """Admissions dashboard view."""
    from django.db.models import Count
    from institution.models import set_current_institution, set_allow_all, clear_institution

    # Set institution context from logged-in user
    user_institution = getattr(request.user, 'institution', None)
    if user_institution:
        set_current_institution(user_institution)
    else:
        # If user has no institution, allow all (for platform admins)
        set_allow_all(True)
    try:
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
    finally:
        clear_institution()


def admissions_statistics(request):
    """Detailed admission statistics view."""
    from django.db.models import Count, Sum, Case, When, IntegerField
    from academic.models import Department, Program
    from institution.models import set_current_institution, set_allow_all, clear_institution

    # Set institution context from logged-in user
    user_institution = getattr(request.user, 'institution', None)
    if user_institution:
        set_current_institution(user_institution)
    else:
        # If user has no institution, allow all (for platform admins)
        set_allow_all(True)
    try:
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
    finally:
        clear_institution()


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
        institution = getattr(self.request.user, 'institution', None)
        serializer.save(created_by=self.request.user, institution=institution)

    def get_permissions(self):
        """Restrict modifications to admin users only."""
        if self.action == 'list':
            permission_classes = [AllowAny]
        elif self.action in ['create', 'update', 'partial_update', 'destroy']:
            permission_classes = [IsAuthenticated]
            # Check if user has admin role (only if authenticated)
            if self.request.user.is_authenticated and self.request.user.role.name not in ['super_admin', 'admin_staff', 'principal']:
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
        institution = getattr(self.request.user, 'institution', None)
        # For public applications, created_by can be None
        serializer.save(
            created_by=self.request.user if self.request.user.is_authenticated else None,
            institution=institution
        )

    def get_permissions(self):
        """Allow anonymous access to list action for email validation."""
        if self.action == 'list':
            permission_classes = [AllowAny]
        else:
            permission_classes = [IsAuthenticated]
        return [perm() for perm in permission_classes]

    @action(detail=False, methods=['post'], url_path='update-status')
    def update_status(self, request):
        """Bulk update application status with state machine validation."""
        serializer = UpdateApplicationStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        application_ids = serializer.validated_data['application_ids']
        new_status = serializer.validated_data['new_status']
        remarks = serializer.validated_data.get('remarks', '')

        # Check permissions
        if not request.user.is_authenticated or request.user.role.name not in ['super_admin', 'admin_staff', 'principal']:
            raise PermissionDenied("Only admins can update application status.")

        # Validate state transitions - allow forward movement and terminal statuses
        status_order = ['applied', 'shortlisted', 'waitlisted', 'offered', 'accepted', 'enrolled']
        terminal_statuses = ['rejected', 'cancelled']

        # Build valid transitions - can move to any forward status or terminal
        valid_transitions = {}
        for idx, status in enumerate(status_order):
            valid_transitions[status] = [
                *status_order[idx + 1:],  # All forward statuses
                *terminal_statuses  # Can always go to terminal
            ]

        # Terminal statuses cannot be changed
        for status in terminal_statuses:
            valid_transitions[status] = []

        applications = AdmissionApplication.objects.filter(id__in=application_ids)

        updated_count = 0
        enrolled_count = 0
        errors = []

        for app in applications:
            current_status = app.status
            if new_status not in valid_transitions.get(current_status, []):
                errors.append(
                    f"Application {app.application_number}: Cannot transition from {current_status} to {new_status}"
                )
                continue

            # Special handling for enrollment - create student record
            if new_status == 'enrolled':
                try:
                    # Check if student already exists
                    from student.models import Student
                    existing_student = Student.objects.filter(
                        user__email=app.email
                    ).first()

                    if not existing_student:
                        enrollment_service = EnrollmentService()
                        student = enrollment_service.convert_application_to_student(app)
                        enrolled_count += 1
                except Exception as e:
                    errors.append(
                        f"Application {app.application_number}: Failed to create student record - {str(e)}"
                    )
                    continue

            app.status = new_status
            if remarks:
                app.remarks = f"{app.remarks}\n" if app.remarks else ""
                app.remarks += f"[{timezone.now().strftime('%Y-%m-%d %H:%M')}] {remarks}"
            app.save()
            updated_count += 1

        if errors:
            return Response({
                'success': updated_count > 0,
                'updated_count': updated_count,
                'enrolled_count': enrolled_count,
                'errors': errors
            }, status=status.HTTP_207_MULTI_STATUS if updated_count > 0 else status.HTTP_400_BAD_REQUEST)

        message = f'{updated_count} applications updated successfully'
        if enrolled_count > 0:
            message += f'. {enrolled_count} student records created.'

        return Response({
            'success': True,
            'updated_count': updated_count,
            'enrolled_count': enrolled_count,
            'message': message
        })

    @action(detail=True, methods=['post'], url_path='enroll')
    def enroll(self, request, pk=None):
        """Convert an accepted application to a student record."""
        application = self.get_object()

        # Check permissions
        if not request.user.is_authenticated or request.user.role.name not in ['super_admin', 'admin_staff', 'principal']:
            raise PermissionDenied("Only admins can enroll applications.")

        # Check if student record already exists for this application
        from student.models import Student
        existing_student = Student.objects.filter(
            user__email=application.email
        ).first()

        if existing_student:
            # Student already exists, just update application status if needed
            if application.status != 'enrolled':
                application.status = 'enrolled'
                application.save()
            return Response({
                'success': True,
                'message': 'Student already exists for this application',
                'student_id': existing_student.student_id,
                'student_email': existing_student.user.email
            }, status=status.HTTP_200_OK)

        # Validate status - allow enrollment from 'offered', 'accepted', or 'enrolled' (for retroactive enrollment)
        # If status is 'offered', automatically accept it first
        if application.status == 'offered':
            application.status = 'accepted'
            application.save()
        elif application.status not in ['accepted', 'enrolled']:
            raise ValidationError(
                f"Cannot enroll application with status '{application.status}'. "
                "Application must be 'offered', 'accepted', or 'enrolled' to enroll."
            )

        # If status is already 'enrolled' but no student exists, proceed to create one
        # Use EnrollmentService to convert to student
        try:
            enrollment_service = EnrollmentService()
            student = enrollment_service.convert_application_to_student(application)

            # Update application status if not already enrolled
            if application.status != 'enrolled':
                application.status = 'enrolled'
                application.save()

            return Response({
                'success': True,
                'message': 'Application enrolled successfully',
                'student_id': student.student_id,
                'student_email': student.user.email
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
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
                if not user_role or user_role.name not in ['super_admin', 'admin_staff', 'principal']:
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

    def perform_create(self, serializer):
        """Set institution from the associated application."""
        # Get the application from validated data to set institution
        application = serializer.validated_data.get('application')
        institution = application.institution if application else getattr(self.request.user, 'institution', None)
        serializer.save(institution=institution)

    @action(detail=True, methods=['post'], url_path='verify')
    def verify_document(self, request, pk=None):
        """Verify a document."""
        document = self.get_object()

        # Check permissions
        if not request.user.is_authenticated or request.user.role.name not in ['super_admin', 'admin_staff', 'principal']:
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
            if self.request.user.is_authenticated and self.request.user.role.name not in ['super_admin', 'admin_staff', 'principal']:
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
        if not request.user.is_authenticated or request.user.role.name not in ['super_admin', 'admin_staff', 'principal']:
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
                category_rank=rank,  # Simplified, can be enhanced
                institution=cycle.institution  # Set institution from admission cycle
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
    """Public API endpoint for submitting admission applications."""
    serializer = AdmissionApplicationCreateSerializer(data=request.data, context={'request': request})

    if serializer.is_valid():
        try:
            application = serializer.save()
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
