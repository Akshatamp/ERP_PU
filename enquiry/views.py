from rest_framework import generics, permissions, filters, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from .models import Enquiry
from .serializers import (
    EnquiryListSerializer, EnquiryDetailSerializer,
    EnquiryCreateSerializer, EnquiryUpdateSerializer,
    ConvertEnquiryToApplicationSerializer
)
from accounts.permissions import IsSuperAdmin
from audit.utils import create_audit_log


class EnquiryListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['puc_course', 'date']
    search_fields = ['student_name', 'parent_name', 'contact_no_1', 'email_id', 'school_name', 'enquiry_no']
    ordering_fields = ['date', 'created_at', 'student_name']
    ordering = ['-date', '-created_at']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return EnquiryCreateSerializer
        return EnquiryListSerializer

    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'super_admin':
            return Enquiry.objects.all()
        return Enquiry.objects.none()

    def perform_create(self, serializer):
        enquiry = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='enquiry',
            description=f"Created enquiry {enquiry.enquiry_no} for {enquiry.student_name}",
            request=self.request,
            new_value=serializer.data
        )


class EnquiryDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return EnquiryUpdateSerializer
        return EnquiryDetailSerializer

    def get_queryset(self):
        return Enquiry.objects.all()

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='enquiry',
            description=f"Updated enquiry {instance.enquiry_no}",
            request=request
        )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        create_audit_log(
            user=request.user,
            action='DELETE',
            module='enquiry',
            description=f"Deleted enquiry {instance.enquiry_no}",
            request=request
        )
        return super().destroy(request, *args, **kwargs)


@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated, IsSuperAdmin])
def convert_enquiry_to_application(request, pk):
    """Convert an enquiry to an admission application"""
    try:
        enquiry = Enquiry.objects.get(pk=pk)
    except Enquiry.DoesNotExist:
        return Response({
            'success': False,
            'error': 'Enquiry not found'
        }, status=status.HTTP_404_NOT_FOUND)

    # Check if enquiry is already converted
    if enquiry.status == 'converted':
        return Response({
            'success': False,
            'error': 'This enquiry has already been converted to an application.'
        }, status=status.HTTP_400_BAD_REQUEST)

    serializer = ConvertEnquiryToApplicationSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    from admissions.models import AdmissionCycle, AdmissionApplication
    from academic.models import Program

    admission_cycle = AdmissionCycle.objects.get(
        id=serializer.validated_data['admission_cycle']
    )
    program_preference_1 = Program.objects.get(
        id=serializer.validated_data['program_preference_1']
    )
    program_preference_2 = None
    if serializer.validated_data.get('program_preference_2'):
        program_preference_2 = Program.objects.get(
            id=serializer.validated_data['program_preference_2']
        )

    # Split student name into first and last name
    name_parts = enquiry.student_name.split()
    first_name = name_parts[0] if name_parts else ''
    last_name = ' '.join(name_parts[1:]) if len(name_parts) > 1 else ''

    # Create admission application
    # Note: AdmissionApplication uses InstitutionAwareModel so institution will be set automatically
    application = AdmissionApplication.objects.create(
        admission_cycle=admission_cycle,
        first_name=first_name,
        last_name=last_name,
        email=enquiry.email_id or '',
        phone=enquiry.contact_no_1,
        date_of_birth=serializer.validated_data['date_of_birth'],
        gender=serializer.validated_data['gender'],
        category=serializer.validated_data['category'],
        program_preference_1=program_preference_1,
        program_preference_2=program_preference_2,
        previous_school=enquiry.school_name,
        previous_board=serializer.validated_data.get('previous_board', ''),
        previous_qualification=serializer.validated_data.get('previous_qualification', ''),
        previous_percentage=enquiry.percentage,
        status='enrolled',
        created_by=request.user
    )

    # Update enquiry status to converted
    enquiry.status = 'converted'
    enquiry.save()

    # Create student record since status is 'enrolled'
    from student.services import EnrollmentService
    enrollment_service = EnrollmentService()
    student = enrollment_service.convert_application_to_student(application, admission_cycle=admission_cycle)
    
    # Link student to the application
    application.student = student
    application.save()

    create_audit_log(
        user=request.user,
        action='CONVERT',
        module='enquiry',
        description=f"Converted enquiry {enquiry.enquiry_no} to application {application.application_number} and enrolled student {student.student_id}",
        request=request
    )

    return Response({
        'success': True,
        'message': 'Enquiry converted to admission application and student enrolled successfully',
        'application_number': application.application_number,
        'application_id': application.id,
        'student_id': student.student_id
    }, status=status.HTTP_201_CREATED)
