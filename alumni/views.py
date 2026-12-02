from rest_framework import generics, status, permissions, serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView
from rest_framework.exceptions import ValidationError as DRFValidationError
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Count
from django.utils import timezone
from django.core.exceptions import ValidationError as DjangoValidationError

from institution.models import Institution

from .models import (
    AlumniProfile, AlumniRegistrationRequest, AlumniEventRegistration,
    AlumniJob, AlumniMentor, MentorshipRequest, AlumniAnnouncement
)
from .serializers import (
    AlumniProfileSerializer, AlumniProfileCreateSerializer, AlumniProfileUpdateSerializer,
    AlumniRegistrationRequestSerializer, AlumniRegistrationRequestCreateSerializer,
    AlumniApplicantRegistrationSerializer,
    AlumniEventRegistrationSerializer, AlumniJobSerializer, AlumniJobCreateSerializer,
    AlumniMentorSerializer, AlumniMentorCreateSerializer,
    MentorshipRequestSerializer, MentorshipRequestCreateSerializer,
    AlumniAnnouncementSerializer
)
from .permissions import IsAlumni, IsAlumniAdmin, IsSuperAdminOrAlumniAdmin, IsOwnerOrAdmin, IsRegistrationOwnerOrAdmin
from .services import AlumniService
from .validators import validate_registration_eligibility, validate_alumni_profile_update
from accounts.models import CustomUser
from student.models import Student
from event.models import Event
from audit.utils import create_audit_log

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi


# ============================================
# Student Verification API
# ============================================

class StudentVerificationView(GenericAPIView):
    """
    API endpoint to verify a student by student_id and date_of_birth.
    This is used during alumni registration.
    """
    permission_classes = [permissions.AllowAny]
    
    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'student_id': openapi.Schema(type=openapi.TYPE_STRING, description='Student ID'),
                'date_of_birth': openapi.Schema(type=openapi.TYPE_STRING, description='Date of birth (YYYY-MM-DD)')
            },
            required=['student_id', 'date_of_birth']
        )
    )
    def post(self, request):
        student_id = request.data.get('student_id')
        date_of_birth = request.data.get('date_of_birth')
        
        if not student_id or not date_of_birth:
            return Response(
                {'success': False, 'message': 'student_id and date_of_birth are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        student_data = AlumniService.verify_student(student_id, date_of_birth)
        
        if student_data:
            return Response({'success': True, 'student': student_data}, status=status.HTTP_200_OK)
        else:
            return Response(
                {
                    'success': False,
                    'message': (
                        'No student record matched the Student ID and date of birth. '
                        'Check that both match the records held by your institution.'
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST
            )


# ============================================
# Registration API
# ============================================

class AlumniRegistrationView(GenericAPIView):
    """
    Public alumni application. The applicant's date of birth is used as the
    initial password; the created account remains disabled until approval.
    """
    permission_classes = [permissions.AllowAny]

    @swagger_auto_schema(
        request_body=AlumniApplicantRegistrationSerializer,
    )
    def post(self, request):
        serializer = AlumniApplicantRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            registration = AlumniService.create_applicant_registration(
                serializer.validated_data,
            )
        except ValueError as error:
            return Response(
                {'success': False, 'message': str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        create_audit_log(
            user=None,
            action='ALUMNI_REGISTERED',
            module='alumni',
            description=f'Alumni registration submitted by {registration.email}',
            request=request,
            new_value={'registration_id': registration.id, 'email': registration.email},
        )

        return Response({
            'success': True,
            'message': 'Application submitted. Your account will be available after admin approval.',
            'registration_id': registration.id,
            'username': registration.applicant_user.username,
        }, status=status.HTTP_201_CREATED)


class RegistrationStatusView(GenericAPIView):
    """
    API endpoint to check registration status.
    """
    permission_classes = [permissions.AllowAny]
    
    def get(self, request):
        student_id = request.query_params.get('student_id')
        
        if not student_id:
            return Response(
                {'success': False, 'message': 'student_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            student = Student.objects.get(student_id=student_id)
        except Student.DoesNotExist:
            return Response(
                {'success': False, 'message': 'Student not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if alumni profile exists
        if AlumniProfile.objects.filter(student=student).exists():
            alumni = AlumniProfile.objects.get(student=student)
            return Response({
                'success': True,
                'status': alumni.status,
                'alumni_id': alumni.alumni_id if alumni.status == 'approved' else None
            })
        
        # Check if registration request exists
        if AlumniRegistrationRequest.objects.filter(student=student).exists():
            registration = AlumniRegistrationRequest.objects.filter(student=student).first()
            return Response({
                'success': True,
                'status': registration.status,
                'alumni_id': None
            })
        
        return Response({
            'success': True,
            'status': 'not_registered',
            'alumni_id': None
        })


# ============================================
# Profile API
# ============================================

class AlumniProfileView(APIView):
    """
    API endpoint for alumni profile (current user).
    """
    permission_classes = [IsAlumni]
    
    def get(self, request):
        try:
            profile = request.user.alumni_profile
            serializer = AlumniProfileSerializer(profile)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except AlumniProfile.DoesNotExist:
            return Response(
                {'error': 'Alumni profile not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    def put(self, request):
        try:
            profile = request.user.alumni_profile
            validate_alumni_profile_update(request.user)
            
            serializer = AlumniProfileUpdateSerializer(profile, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            
            # Log audit
            create_audit_log(
                user=request.user,
                action='PROFILE_UPDATED',
                module='alumni',
                description=f'Alumni {profile.alumni_id} updated profile',
                request=request
            )
            
            return Response(serializer.data, status=status.HTTP_200_OK)
        except AlumniProfile.DoesNotExist:
            return Response(
                {'error': 'Alumni profile not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


# ============================================
# Directory API
# ============================================

class AlumniDirectoryView(generics.ListAPIView):
    """
    API endpoint for alumni directory.
    """
    queryset = AlumniProfile.objects.filter(status='approved', is_profile_public=True)
    serializer_class = AlumniProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['current_city', 'current_company', 'industry']
    pagination_class = None  # Return all results without pagination
    
    def get_queryset(self):
        queryset = super().get_queryset()
        search = self.request.query_params.get('search')
        
        if search:
            queryset = queryset.filter(
                Q(user__first_name__icontains=search) |
                Q(user__last_name__icontains=search) |
                Q(current_company__icontains=search) |
                Q(designation__icontains=search)
            )
        
        # Fix: Student model doesn't have direct department/program fields
        # Remove invalid select_related fields
        return queryset.select_related('user', 'student')


class AlumniDetailView(generics.RetrieveAPIView):
    """
    API endpoint for alumni detail view.
    """
    queryset = AlumniProfile.objects.filter(status='approved', is_profile_public=True)
    serializer_class = AlumniProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'alumni_id'

    def get_queryset(self):
        queryset = super().get_queryset()
        role_name = getattr(getattr(self.request.user, 'role', None), 'name', None)
        if role_name in {'super_admin', 'alumni_admin'}:
            return AlumniProfile.objects.all()
        return queryset.select_related('user', 'student__department', 'student__program')


# ============================================
# Events API
# ============================================

class AlumniEventsView(generics.ListAPIView):
    """
    API endpoint for alumni events.
    """
    queryset = Event.objects.none()
    serializer_class = None  # Use existing Event serializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        events = Event.objects.filter(
            status='published',
            is_active=True,
        ).prefetch_related('images')
        events_data = []
        
        for event in events:
            events_data.append({
                'id': event.id,
                'title': event.title,
                'description': event.description,
                'start_at': event.start_at,
                'end_at': event.end_at,
                'venue': event.venue,
                'images': [
                    {
                        'id': image.id,
                        'image': request.build_absolute_uri(image.image.url),
                    }
                    for image in event.images.all()
                    if image.image
                ],
            })
        
        return Response(events_data, status=status.HTTP_200_OK)


class AlumniEventRegistrationView(APIView):
    """
    API endpoint for alumni event registration.
    """
    permission_classes = [IsAlumni]
    
    def post(self, request, event_id):
        try:
            event = Event.objects.get(id=event_id, status='published', is_active=True)
        except Event.DoesNotExist:
            return Response(
                {'error': 'Event not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Check if already registered
        if AlumniEventRegistration.objects.filter(
            event=event,
            alumni=request.user.alumni_profile
        ).exists():
            return Response(
                {'error': 'Already registered for this event'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create registration
        registration = AlumniEventRegistration.objects.create(
            event=event,
            alumni=request.user.alumni_profile
        )
        
        # Log audit
        create_audit_log(
            user=request.user,
            action='EVENT_REGISTERED',
            module='alumni',
            description=f'Alumni {request.user.alumni_profile.alumni_id} registered for event {event.title}',
            request=request
        )
        
        return Response({
            'success': True,
            'message': 'Successfully registered for event'
        }, status=status.HTTP_201_CREATED)
    
    def delete(self, request, event_id):
        try:
            event = Event.objects.get(id=event_id)
            registration = AlumniEventRegistration.objects.get(
                event=event,
                alumni=request.user.alumni_profile
            )
            registration.delete()
            
            # Log audit
            create_audit_log(
                user=request.user,
                action='EVENT_UNREGISTERED',
                module='alumni',
                description=f'Alumni {request.user.alumni_profile.alumni_id} unregistered from event {event.title}',
                request=request
            )
            
            return Response({
                'success': True,
                'message': 'Successfully unregistered from event'
            }, status=status.HTTP_200_OK)
        except (Event.DoesNotExist, AlumniEventRegistration.DoesNotExist):
            return Response(
                {'error': 'Registration not found'},
                status=status.HTTP_404_NOT_FOUND
            )


# ============================================
# Jobs API
# ============================================

class AlumniJobsView(generics.ListCreateAPIView):
    """
    API endpoint for alumni jobs.
    """
    queryset = AlumniJob.objects.none()
    serializer_class = AlumniJobSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['company', 'location', 'employment_type']
    pagination_class = None  # Return all results without pagination

    def get_queryset(self):
        queryset = AlumniJob.objects.filter(status='approved')
        if getattr(getattr(self.request.user, 'role', None), 'name', None) == 'alumni':
            queryset = AlumniJob.objects.filter(
                Q(status='approved') | Q(posted_by__user=self.request.user)
            )
        return queryset.select_related('posted_by__user')
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return AlumniJobCreateSerializer
        return AlumniJobSerializer
    
    def perform_create(self, serializer):
        if not hasattr(self.request.user, 'alumni_profile'):
            raise serializers.ValidationError("User does not have an alumni profile")
        
        alumni = self.request.user.alumni_profile
        if alumni.status != 'approved':
            raise serializers.ValidationError("Only approved alumni can post jobs")
        
        serializer.save(posted_by=alumni)
        
        # Log audit
        create_audit_log(
            user=self.request.user,
            action='JOB_POSTED',
            module='alumni',
            description=f'Alumni {alumni.alumni_id} posted job {serializer.validated_data.get("title")}',
            request=self.request
        )


class AlumniJobDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    API endpoint for alumni job detail.
    """
    queryset = AlumniJob.objects.all()
    serializer_class = AlumniJobSerializer
    permission_classes = [IsOwnerOrAdmin]
    lookup_field = 'id'

    def get_serializer_class(self):
        if self.request.method in {'PUT', 'PATCH'}:
            return AlumniJobCreateSerializer
        return AlumniJobSerializer

    def perform_update(self, serializer):
        if getattr(getattr(self.request.user, 'role', None), 'name', None) == 'alumni':
            serializer.save(status='pending', approved_by=None, approved_at=None)
        else:
            serializer.save()


# ============================================
# Mentorship API
# ============================================

class AlumniMentorsView(generics.ListAPIView):
    """
    API endpoint for alumni mentors.
    """
    queryset = AlumniMentor.objects.filter(is_active=True)
    serializer_class = AlumniMentorSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None  # Return all results without pagination
    
    def get_queryset(self):
        return super().get_queryset().select_related('alumni__user', 'alumni__student')


class MentorshipRequestsView(generics.ListCreateAPIView):
    """
    API endpoint for mentorship requests.
    """
    queryset = MentorshipRequest.objects.all()
    serializer_class = MentorshipRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = None  # Return all results without pagination
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return MentorshipRequestCreateSerializer
        return MentorshipRequestSerializer
    
    def get_queryset(self):
        if hasattr(self.request.user, 'alumni_profile'):
            # If alumni, show requests for their mentor profile
            try:
                mentor = self.request.user.alumni_profile.mentor_profile
                return self.queryset.filter(mentor=mentor)
            except AlumniMentor.DoesNotExist:
                return self.queryset.none()
        return self.queryset.filter(requester_email=self.request.user.email)
    
    def perform_create(self, serializer):
        mentor_id = self.request.data.get('mentor_id')
        try:
            mentor = AlumniMentor.objects.get(id=mentor_id, is_active=True)
        except AlumniMentor.DoesNotExist:
            raise serializers.ValidationError("Mentor not found or not active")
        
        serializer.save(mentor=mentor)
        
        # Log audit
        create_audit_log(
            user=self.request.user,
            action='MENTORSHIP_REQUESTED',
            module='alumni',
            description=f'Mentorship request sent to {mentor.alumni.alumni_id}',
            request=self.request
        )


class MentorshipRequestDetailView(generics.RetrieveUpdateAPIView):
    """
    API endpoint for mentorship request detail.
    """
    queryset = MentorshipRequest.objects.all()
    serializer_class = MentorshipRequestSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'id'
    
    def update(self, request, *args, **kwargs):
        # Only mentors can update their requests
        request_obj = self.get_object()
        if not hasattr(request.user, 'alumni_profile'):
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        try:
            mentor = request.user.alumni_profile.mentor_profile
            if request_obj.mentor != mentor:
                return Response(
                    {'error': 'Not authorized to update this request'},
                    status=status.HTTP_403_FORBIDDEN
                )
        except AlumniMentor.DoesNotExist:
            return Response(
                {'error': 'Not authorized'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        return super().update(request, *args, **kwargs)


# ============================================
# Announcements API
# ============================================

class AlumniAnnouncementsView(generics.ListAPIView):
    """
    API endpoint for alumni announcements.
    """
    serializer_class = AlumniAnnouncementSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None  # Return all results without pagination
    
    def get_queryset(self):
        queryset = AlumniAnnouncement.objects.filter(is_active=True)
        
        student = getattr(self.request.user, 'student_profile', None)
        if student is None:
            alumni = getattr(self.request.user, 'alumni_profile', None)
            student = alumni.student if alumni else None

        if not self.request.user.is_authenticated or student is None:
            return queryset.filter(target_audience='all')

        audience_filter = Q(target_audience='all')
        if student.current_year_id:
            audience_filter |= Q(
                target_audience='specific_batch',
                target_value=str(student.current_year.academic_year.year),
            )
        if student.program_id:
            audience_filter |= Q(
                target_audience='specific_course',
                target_value=student.program.code,
            )
        if student.department_id:
            audience_filter |= Q(
                target_audience='specific_department',
                target_value=student.department.code,
            )

        return queryset.filter(audience_filter).distinct()


class AdminAlumniAnnouncementsView(generics.ListCreateAPIView):
    serializer_class = AlumniAnnouncementSerializer
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    pagination_class = None

    def get_queryset(self):
        queryset = AlumniAnnouncement.objects.select_related(
            'created_by', 'institution'
        )
        institution_id = self.request.query_params.get('institution_id')
        if institution_id and self.request.user.role.name == 'platform_admin':
            queryset = queryset.filter(institution_id=institution_id)
        return queryset

    def perform_create(self, serializer):
        user = self.request.user
        if user.role.name == 'platform_admin':
            institution_id = self.request.data.get('institution_id')
            if not institution_id:
                raise DRFValidationError({
                    'institution_id': 'Select an institution for this announcement.'
                })
            try:
                institution = Institution.objects.get(
                    pk=institution_id,
                    is_active=True,
                )
            except (Institution.DoesNotExist, ValueError, TypeError):
                raise DRFValidationError({
                    'institution_id': 'Select a valid active institution.'
                })
        else:
            institution = getattr(user, 'institution', None)
            if institution is None:
                raise DRFValidationError({
                    'institution_id': 'Your account is not linked to an institution.'
                })

        serializer.save(institution=institution, created_by=user)


class AdminAlumniAnnouncementDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = AlumniAnnouncementSerializer
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    lookup_url_kwarg = 'announcement_id'

    def get_queryset(self):
        return AlumniAnnouncement.objects.select_related('created_by', 'institution')


# ============================================
# Admin API
# ============================================

class AdminRegistrationsView(generics.ListAPIView):
    """
    API endpoint for admin to view registration requests.
    """
    serializer_class = AlumniRegistrationRequestSerializer
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status']
    pagination_class = None  # Return all results without pagination
    
    def get_queryset(self):
        # Filter by current institution
        from institution.models import get_current_institution
        institution = get_current_institution()
        if institution:
            queryset = AlumniRegistrationRequest.objects.filter(institution=institution)
        else:
            # If no institution (shouldn't happen in production), return empty
            return AlumniRegistrationRequest.objects.none()

        academic_year = self.request.query_params.get('academic_year')
        if academic_year:
            queryset = queryset.filter(
                Q(academic_year=academic_year)
                | Q(student__academic_year__year=academic_year)
                | Q(student__current_year__academic_year__year=academic_year)
            ).distinct()
        return queryset


class AdminRegistrationDetailView(generics.RetrieveAPIView):
    """
    API endpoint for admin to view registration request detail.
    """
    serializer_class = AlumniRegistrationRequestSerializer
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    lookup_field = 'id'
    
    def get_queryset(self):
        # Filter by current institution
        from institution.models import get_current_institution
        institution = get_current_institution()
        if institution:
            return AlumniRegistrationRequest.objects.filter(institution=institution)
        # If no institution (shouldn't happen in production), return empty
        return AlumniRegistrationRequest.objects.none()


class AdminApproveRegistrationView(APIView):
    """
    API endpoint for admin to approve registration.
    """
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    
    def post(self, request, registration_id):
        try:
            alumni_profile = AlumniService.approve_registration(request, registration_id)
            serializer = AlumniProfileSerializer(alumni_profile)
            return Response({
                'success': True,
                'message': 'Registration approved successfully',
                'alumni': serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'success': False, 'message': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class AdminRejectRegistrationView(APIView):
    """
    API endpoint for admin to reject registration.
    """
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    
    def post(self, request, registration_id):
        rejection_reason = request.data.get('rejection_reason', '')
        
        try:
            registration = AlumniService.reject_registration(request, registration_id, rejection_reason)
            serializer = AlumniRegistrationRequestSerializer(registration)
            return Response({
                'success': True,
                'message': 'Registration rejected successfully',
                'registration': serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'success': False, 'message': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class AdminAlumniListView(generics.ListAPIView):
    """
    API endpoint for admin to view all alumni.
    """
    queryset = AlumniProfile.objects.all()
    serializer_class = AlumniProfileSerializer
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status']
    pagination_class = None  # Return all results without pagination

    def get_queryset(self):
        queryset = super().get_queryset().select_related(
            'user', 'student', 'student__academic_year', 'student__current_year__academic_year'
        )
        academic_year = self.request.query_params.get('academic_year')
        if academic_year:
            queryset = queryset.filter(
                Q(academic_year=academic_year)
                | Q(student__academic_year__year=academic_year)
                | Q(student__current_year__academic_year__year=academic_year)
            ).distinct()
        return queryset


class AdminAlumniDetailView(generics.RetrieveAPIView):
    """
    API endpoint for admin to view alumni detail.
    """
    queryset = AlumniProfile.objects.all()
    serializer_class = AlumniProfileSerializer
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    lookup_field = 'alumni_id'


class AdminSuspendAlumniView(APIView):
    """
    API endpoint for admin to suspend alumni.
    """
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    
    def post(self, request, alumni_id):
        reason = request.data.get('reason', '')
        
        try:
            alumni = AlumniService.suspend_alumni(request, alumni_id, reason)
            serializer = AlumniProfileSerializer(alumni)
            return Response({
                'success': True,
                'message': 'Alumni suspended successfully',
                'alumni': serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'success': False, 'message': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class AdminRestoreAlumniView(APIView):
    """
    API endpoint for admin to restore alumni.
    """
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    
    def post(self, request, alumni_id):
        try:
            alumni = AlumniService.restore_alumni(request, alumni_id)
            serializer = AlumniProfileSerializer(alumni)
            return Response({
                'success': True,
                'message': 'Alumni restored successfully',
                'alumni': serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {'success': False, 'message': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class AdminPendingJobsView(generics.ListAPIView):
    """
    API endpoint for admin to view pending job postings.
    """
    queryset = AlumniJob.objects.none()
    serializer_class = AlumniJobSerializer
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    pagination_class = None  # Return all results without pagination

    def get_queryset(self):
        return AlumniJob.objects.filter(status='pending')


class AdminApproveJobView(APIView):
    """
    API endpoint for admin to approve job posting.
    """
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    
    def post(self, request, job_id):
        try:
            job = AlumniJob.objects.get(id=job_id, status='pending')
            job.status = 'approved'
            job.approved_by = request.user
            job.approved_at = timezone.now()
            job.save()
            
            # Log audit
            create_audit_log(
                user=request.user,
                action='JOB_APPROVED',
                module='alumni',
                description=f'Approved job posting {job.title}',
                request=request
            )
            
            serializer = AlumniJobSerializer(job)
            return Response({
                'success': True,
                'message': 'Job approved successfully',
                'job': serializer.data
            }, status=status.HTTP_200_OK)
        except AlumniJob.DoesNotExist:
            return Response(
                {'success': False, 'message': 'Job not found or already processed'},
                status=status.HTTP_404_NOT_FOUND
            )


class AdminRejectJobView(APIView):
    """
    API endpoint for admin to reject job posting.
    """
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    
    def post(self, request, job_id):
        try:
            job = AlumniJob.objects.get(id=job_id, status='pending')
            job.status = 'rejected'
            job.save()
            
            # Log audit
            create_audit_log(
                user=request.user,
                action='JOB_REJECTED',
                module='alumni',
                description=f'Rejected job posting {job.title}',
                request=request
            )
            
            serializer = AlumniJobSerializer(job)
            return Response({
                'success': True,
                'message': 'Job rejected successfully',
                'job': serializer.data
            }, status=status.HTTP_200_OK)
        except AlumniJob.DoesNotExist:
            return Response(
                {'success': False, 'message': 'Job not found or already processed'},
                status=status.HTTP_404_NOT_FOUND
            )


class AlumniDashboardStatsView(APIView):
    """
    API endpoint for alumni dashboard statistics.
    """
    permission_classes = [IsSuperAdminOrAlumniAdmin]
    
    def get(self, request):
        stats = {
            'total_alumni': AlumniProfile.objects.count(),
            'approved_alumni': AlumniProfile.objects.filter(status='approved').count(),
            'pending_registrations': AlumniRegistrationRequest.objects.filter(status='pending').count(),
            'rejected_registrations': AlumniRegistrationRequest.objects.filter(status='rejected').count(),
            'suspended_alumni': AlumniProfile.objects.filter(status='suspended').count(),
            'pending_jobs': AlumniJob.objects.filter(status='pending').count(),
            'approved_jobs': AlumniJob.objects.filter(status='approved').count(),
        }
        
        # Alumni by department
        alumni_by_department = AlumniProfile.objects.filter(status='approved').values(
            'student__department__name'
        ).annotate(count=Count('id'))
        
        stats['alumni_by_department'] = list(alumni_by_department)
        
        return Response(stats, status=status.HTTP_200_OK)
