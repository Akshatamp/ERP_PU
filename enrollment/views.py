from django.shortcuts import render
from django.db.models import Count
from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser

from student.models import Student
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
)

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


class EnrollStudentsView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request):
        serializer = EnrollStudentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        session_id = serializer.validated_data['session_id']
        student_ids = serializer.validated_data['student_ids']
        remarks = serializer.validated_data.get('remarks', '')

        session = EnrollmentSession.objects.get(id=session_id)
        enrolled_count = 0
        errors = []

        with transaction.atomic():
            for student_id in student_ids:
                try:
                    student = Student.objects.get(id=student_id, status='admitted')

                    enrollment, created = CourseEnrollment.objects.get_or_create(
                        student=student,
                        enrollment_session=session,
                        defaults={
                            'status': 'enrolled',
                            'approved_by': request.user,
                            'remarks': remarks,
                        }
                    )

                    if created:
                        student.status = 'enrolled'
                        student.save(update_fields=['status'])
                        enrolled_count += 1
                    elif enrollment.status != 'enrolled':
                        enrollment.status = 'enrolled'
                        enrollment.save(update_fields=['status'])
                        student.status = 'enrolled'
                        student.save(update_fields=['status'])
                        enrolled_count += 1

                except Student.DoesNotExist:
                    errors.append({'student_id': student_id, 'error': 'Student not found or not in admitted status'})
                except Exception as e:
                    errors.append({'student_id': student_id, 'error': str(e)})

        return Response({
            'enrolled_count': enrolled_count,
            'errors': errors,
            'message': f'Successfully enrolled {enrolled_count} students',
        }, status=status.HTTP_200_OK)

