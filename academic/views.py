import os
import mimetypes
import logging
from django.shortcuts import get_object_or_404
from rest_framework import generics, status, permissions, views, filters
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q
from django.db import IntegrityError
from config.pagination import CustomPageNumberPagination

from .models import (
    AcademicYear, Department, Program, CourseYear,
    Section, SubjectMaster, CourseSubject, FacultySubjectAllocation, StudyMaterial
)
from .filters import StudyMaterialFilter
from .serializers import (
    AcademicYearSerializer, DepartmentSerializer,
    ProgramSerializer, ProgramDetailSerializer, CourseYearSerializer,
    CourseYearDetailSerializer, SectionSerializer, SubjectMasterSerializer,
    CourseSubjectSerializer, CourseSubjectDetailSerializer,
    FacultySubjectAllocationSerializer, FacultySubjectAllocationDetailSerializer,
    StudyMaterialSerializer, StudyMaterialUploadSerializer
)
from accounts.permissions import (
    IsSuperAdmin, IsHOD, IsPrincipal, IsSuperAdminOrPrincipal, IsAdminStaff,
    IsSuperAdminOrAdminStaff, IsSuperAdminOrHODOrAdminStaff, IsSuperAdminOrPrincipalOrAdminStaff,
    IsFaculty, IsFacultyOrAdmin
)
from audit.utils import create_audit_log
from rest_framework.exceptions import PermissionDenied

logger = logging.getLogger(__name__)


class AcademicYearListCreateView(generics.ListCreateAPIView):
    queryset = AcademicYear.objects.all()
    serializer_class = AcademicYearSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_current', 'status']
    search_fields = ['year']
    pagination_class = CustomPageNumberPagination
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def get_queryset(self):
        queryset = AcademicYear.objects.all()
        user = self.request.user
        # Institution scoping - all roles except super admin see only their institution's data
        if getattr(user, 'institution', None):
            queryset = queryset.filter(institution=user.institution)
        return queryset

    def perform_create(self, serializer):
        try:
            academic_year = serializer.save(created_by=self.request.user)
        except IntegrityError:
            raise ValidationError({'year': 'An academic year with this name already exists for this institution.'})
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='academic_year',
            description=f'Created academic year {academic_year.year}',
            request=self.request,
            new_value={'year': academic_year.year}
        )
        return academic_year


class AcademicYearDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = AcademicYear.objects.all()
    serializer_class = AcademicYearSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def perform_update(self, serializer):
        academic_year = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='academic_year',
            description=f'Updated academic year {academic_year.year}',
            request=self.request
        )
        return academic_year
    
    def perform_destroy(self, instance):
        # Soft delete (temporary delete) by setting status to completed
        # This can be reactivated by updating status back
        instance.status = 'completed'
        instance.is_current = False
        instance.save()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='academic_year',
            description=f'Temporarily deleted (deactivated) academic year {instance.year}',
            request=self.request,
            old_value={'year': instance.year, 'status': instance.status}
        )
        return Response({
            'message': 'Academic year temporarily deleted (deactivated). It can be reactivated by updating the status.',
            'delete_type': 'temporary',
            'note': 'Use permanent-delete endpoint to remove from database entirely.'
        }, status=status.HTTP_200_OK)


class DepartmentListCreateView(generics.ListCreateAPIView):
    queryset = Department.objects.select_related('hod__role', 'created_by')
    serializer_class = DepartmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['is_active']
    search_fields = ['name', 'code', 'short_name']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrPrincipal()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        queryset = Department.objects.select_related('hod__role', 'created_by')
        user = self.request.user
        # Institution scoping - all roles except super admin see only their institution's data
        if getattr(user, 'institution', None):
            queryset = queryset.filter(institution=user.institution)
        return queryset

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            headers = self.get_success_headers(serializer.data)
            return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)
        except Exception as e:
            # Log the error for debugging
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Department creation failed: {str(e)}")
            logger.error(f"Request data: {request.data}")
            if hasattr(e, 'detail'):
                logger.error(f"Error detail: {e.detail}")
            raise

    def perform_create(self, serializer):
        try:
            department = serializer.save(created_by=self.request.user)
        except IntegrityError:
            raise ValidationError({'code': 'A department with this code already exists.'})
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='department',
            description=f'Created department {department.code}',
            request=self.request,
            new_value={'code': department.code, 'name': department.name}
        )
        return department


class DepartmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Department.objects.select_related('hod__role', 'created_by')
    serializer_class = DepartmentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrPrincipal()]
        return [permissions.IsAuthenticated()]
    
    def perform_update(self, serializer):
        department = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='department',
            description=f'Updated department {department.code}',
            request=self.request
        )
        return department
    
    def perform_destroy(self, instance):
        # Soft delete (temporary delete) - deactivates the record
        # Can be reactivated by setting is_active=True
        instance.is_active = False
        instance.save()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='department',
            description=f'Temporarily deleted (deactivated) department {instance.code}',
            request=self.request
        )
        return Response({
            'message': 'Department temporarily deleted (deactivated). It can be reactivated by setting is_active=True.',
            'delete_type': 'temporary',
            'note': 'Use permanent-delete endpoint to remove from database entirely.'
        }, status=status.HTTP_200_OK)


class ProgramListCreateView(generics.ListCreateAPIView):
    serializer_class = ProgramSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['department', 'is_active']
    search_fields = ['name', 'code', 'short_name']

    def get_queryset(self):
        queryset = Program.objects.all()
        user = self.request.user

        # Institution scoping - all roles except super admin see only their institution's data
        if user.institution:
            queryset = queryset.filter(institution=user.institution)

        # HOD sees only their department's programs
        if hasattr(user, 'role') and user.role and user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                queryset = queryset.filter(department=dept)
            else:
                queryset = queryset.none()

        # Handle academic_year filter from query params
        academic_year_id = self.request.query_params.get('academic_year')
        if academic_year_id:
            # Prefer programs that have course_years for the given academic_year, but
            # never return an empty list just because some programs lack course_years
            # for that year. The downstream Year/Section dropdowns already scope by
            # academic year, so the Program dropdown must always stay populated.
            with_year = queryset.filter(course_years__academic_year_id=academic_year_id).distinct()
            if with_year.exists():
                queryset = with_year

        return queryset

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'GET':
           return [permissions.AllowAny()]
        return [IsSuperAdminOrAdminStaff()]

    def perform_create(self, serializer):
        program = serializer.save(created_by=self.request.user)
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='program',
            description=f'Created program {program.code}',
            request=self.request,
            new_value={'code': program.code, 'name': program.name}
        )
        return program


class ProgramDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = Program.objects.all()
        user = self.request.user

        # HOD sees only their department's programs
        if hasattr(user, 'role') and user.role and user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                queryset = queryset.filter(department=dept)
            else:
                queryset = queryset.none()

        return queryset

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'GET':
            return ProgramDetailSerializer
        return ProgramSerializer
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def perform_update(self, serializer):
        program = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='program',
            description=f'Updated program {program.code}',
            request=self.request
        )
        return program
    
    def perform_destroy(self, instance):
        # Soft delete (temporary delete) - deactivates the record
        # Can be reactivated by setting is_active=True
        instance.is_active = False
        instance.save()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='program',
            description=f'Temporarily deleted (deactivated) program {instance.code}',
            request=self.request
        )
        return Response({
            'message': 'Program temporarily deleted (deactivated). It can be reactivated by setting is_active=True.',
            'delete_type': 'temporary',
            'note': 'Use permanent-delete endpoint to remove from database entirely.'
        }, status=status.HTTP_200_OK)


class CourseYearListCreateView(generics.ListCreateAPIView):
    serializer_class = CourseYearSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['program', 'is_current', 'status', 'academic_year']
    search_fields = ['name', 'program__name', 'program__code', 'program__short_name']

    def get_queryset(self):
        queryset = CourseYear.objects.all()
        user = self.request.user

        # Institution scoping - all roles except super admin see only their institution's data
        if user.institution:
            queryset = queryset.filter(institution=user.institution)

        # HOD sees only their department's course years
        if hasattr(user, 'role') and user.role and user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                queryset = queryset.filter(program__department=dept)
            else:
                queryset = queryset.none()

        return queryset
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def perform_create(self, serializer):
        course_year = serializer.save()

        # A newly created Year-2 year inherits Year 1's subject mapping so
        # programs mapped before Year 2 existed don't need remapping
        if course_year.year_number == 2:
            from .services import sync_year1_subjects_to_year2
            sync_year1_subjects_to_year2(course_year)

        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='course_year',
            description=f'Created course year {course_year.name}',
            request=self.request,
            new_value={'program': course_year.program.code, 'year': course_year.year_number}
        )
        return course_year


class CourseYearDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = CourseYear.objects.all()
        user = self.request.user

        # HOD sees only their department's course years
        if hasattr(user, 'role') and user.role and user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                queryset = queryset.filter(program__department=dept)
            else:
                queryset = queryset.none()

        return queryset

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'GET':
            return CourseYearDetailSerializer
        return CourseYearSerializer
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def perform_update(self, serializer):
        course_year = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='course_year',
            description=f'Updated course year {course_year.name}',
            request=self.request
        )
        return course_year
    
    def perform_destroy(self, instance):
        instance.delete()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='course_year',
            description=f'Deleted course year {instance.name}',
            request=self.request
        )
        return Response({'message': 'Course year deleted successfully'}, status=status.HTTP_200_OK)


class SectionListCreateView(generics.ListCreateAPIView):
    serializer_class = SectionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['course_year', 'is_active']

    def get_queryset(self):
        queryset = Section.objects.all()
        user = self.request.user

        # Institution scoping - all roles except super admin see only their institution's data
        if user.institution:
            queryset = queryset.filter(institution=user.institution)

        # HOD sees only their department's sections
        if hasattr(user, 'role') and user.role and user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                queryset = queryset.filter(course_year__program__department=dept)
            else:
                queryset = queryset.none()

        # Handle academic_year_id parameter for filtering
        academic_year_id = self.request.query_params.get('academic_year_id')
        if academic_year_id:
            queryset = queryset.filter(course_year__academic_year_id=academic_year_id)

        # Handle program parameter for filtering
        program_id = self.request.query_params.get('program')
        if program_id:
            queryset = queryset.filter(course_year__program_id=program_id)

        return queryset.select_related('course_year', 'class_teacher')

    def list(self, request, *args, **kwargs):
        """
        Override list method to include current student count for each section
        """
        from student.models import Student

        queryset = self.get_queryset()
        queryset = self.filter_queryset(queryset)

        # Get serialized data
        serializer = self.get_serializer(queryset, many=True)
        sections_data = serializer.data

        # Add current_count and is_full to each section
        for section_data in sections_data:
            section_id = section_data.get('id')
            try:
                current_count = Student.objects.filter(
                    current_section_id=section_id
                ).count()
                capacity = section_data.get('capacity', 0)

                section_data['current_count'] = current_count
                section_data['available_seats'] = capacity - current_count
                section_data['is_full'] = current_count >= capacity
            except Exception as e:
                # In case of any error, set default values
                section_data['current_count'] = 0
                section_data['available_seats'] = section_data.get('capacity', 0)
                section_data['is_full'] = False

        return Response({
            'results': sections_data,
            'count': len(sections_data)
        })

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        section = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='section',
            description=f'Created section {section.name}',
            request=self.request,
            new_value={'name': section.name, 'course_year': str(section.course_year)}
        )
        return section


class SectionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Section.objects.all()
    serializer_class = SectionSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def perform_update(self, serializer):
        section = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='section',
            description=f'Updated section {section.name}',
            request=self.request
        )
        return section
    
    def perform_destroy(self, instance):
        # Soft delete (temporary delete) - deactivates the record
        # Can be reactivated by setting is_active=True
        instance.is_active = False
        instance.save()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='section',
            description=f'Temporarily deleted (deactivated) section {instance.name}',
            request=self.request
        )
        return Response({
            'message': 'Section temporarily deleted (deactivated). It can be reactivated by setting is_active=True.',
            'delete_type': 'temporary',
            'note': 'Use permanent-delete endpoint to remove from database entirely.'
        }, status=status.HTTP_200_OK)


class SubjectMasterListCreateView(generics.ListCreateAPIView):
    queryset = SubjectMaster.objects.all()
    serializer_class = SubjectMasterSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['subject_type', 'is_active']
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        queryset = SubjectMaster.objects.all()
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(code__icontains=search)
            )
        return queryset

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHODOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        try:
            subject = serializer.save()
        except IntegrityError:
            raise ValidationError({'code': 'A subject with this code already exists.'})
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='subject_master',
            description=f'Created subject {subject.code}',
            request=self.request,
            new_value={'code': subject.code, 'name': subject.name}
        )
        return subject


class SubjectMasterDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = SubjectMaster.objects.all()
    serializer_class = SubjectMasterSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHODOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def perform_update(self, serializer):
        subject = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='subject_master',
            description=f'Updated subject {subject.code}',
            request=self.request
        )
        return subject
    
    def perform_destroy(self, instance):
        # Soft delete (temporary delete) - deactivates the record
        # Can be reactivated by setting is_active=True
        instance.is_active = False
        instance.save()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='subject_master',
            description=f'Temporarily deleted (deactivated) subject {instance.code}',
            request=self.request
        )
        return Response({
            'message': 'Subject temporarily deleted (deactivated). It can be reactivated by setting is_active=True.',
            'delete_type': 'temporary',
            'note': 'Use permanent-delete endpoint to remove from database entirely.'
        }, status=status.HTTP_200_OK)


class CourseSubjectListCreateView(generics.ListCreateAPIView):
    serializer_class = CourseSubjectSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['course_year', 'is_elective', 'is_practical']

    def get_queryset(self):
        queryset = CourseSubject.objects.all()
        user = self.request.user

        # Institution scoping - all roles except super admin see only their institution's data
        if user.institution:
            queryset = queryset.filter(institution=user.institution)

        # HOD sees only their department's course subjects
        if hasattr(user, 'role') and user.role and user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                queryset = queryset.filter(course_year__program__department=dept)
            else:
                queryset = queryset.none()

        subject_type = self.request.query_params.get('subject_type')
        if subject_type:
            queryset = queryset.filter(subject__subject_type=subject_type)

        academic_year = self.request.query_params.get('academic_year')
        if academic_year:
            queryset = queryset.filter(course_year__academic_year_id=academic_year)
        return queryset
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHODOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        user = self.request.user

        # HOD can only create course subjects for their own department
        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            course_year = serializer.validated_data.get('course_year')
            if not dept or (course_year and course_year.program.department != dept):
                raise permissions.exceptions.PermissionDenied(
                    "You can only create course subjects for your department."
                )

        course_subject = serializer.save()

        # Year 2 keeps Year 1's subject mapping - mirror the new row to the
        # program's Year 2 (creating that year when missing)
        from .services import mirror_course_subject_to_year2
        mirror_course_subject_to_year2(course_subject)

        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='course_subject',
            description=f'Created course subject {course_subject.subject.code}',
            request=self.request,
            new_value={'subject': course_subject.subject.code, 'course_year': str(course_subject.course_year)}
        )
        return course_subject


class CourseSubjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = CourseSubject.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'GET':
            return CourseSubjectDetailSerializer
        return CourseSubjectSerializer
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def perform_update(self, serializer):
        course_subject = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='course_subject',
            description=f'Updated course subject {course_subject.subject.code}',
            request=self.request
        )
        return course_subject
    
    def perform_destroy(self, instance):
        instance.delete()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='course_subject',
            description=f'Deleted course subject {instance.subject.code}',
            request=self.request
        )
        return Response({'message': 'Course subject deleted successfully'}, status=status.HTTP_200_OK)


class FacultySubjectAllocationListCreateView(generics.ListCreateAPIView):
    serializer_class = FacultySubjectAllocationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['faculty', 'course_subject', 'section', 'academic_year', 'is_active']
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        # Use the default manager (InstitutionAwareManager) which automatically filters by current institution
        queryset = FacultySubjectAllocation.objects.select_related(
            'course_subject',
            'course_subject__subject',
            'faculty',
            'section',
            'academic_year',
            'allocated_by'
        )
        user = self.request.user

        # Handle course_year filter from query params
        course_year_id = self.request.query_params.get('course_year')
        if course_year_id:
            queryset = queryset.filter(course_subject__course_year_id=course_year_id)

        # Faculty can see only their own allocations
        if hasattr(user, 'role') and user.role and user.role.name == 'faculty':
            queryset = queryset.filter(faculty=user)
        # HOD can see allocations for their department
        elif hasattr(user, 'role') and user.role and user.role.name == 'hod':
            if hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department:
                dept_programs = user.employee_profile.department.programs.all()
                dept_course_years = CourseYear.objects.filter(program__in=dept_programs)
                dept_course_subjects = CourseSubject.objects.filter(course_year__in=dept_course_years)
                queryset = queryset.filter(course_subject__in=dept_course_subjects)

        return queryset
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHODOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def perform_create(self, serializer):
        user = self.request.user
        course_subject = serializer.validated_data.get('course_subject')

        # perform_create's return value is ignored by DRF - validation
        # failures MUST raise, otherwise serializer.data crashes (no instance)
        if not hasattr(user, 'role') or not user.role:
            raise permissions.exceptions.PermissionDenied('User must have a role assigned')

        # Check if user is HOD of the department or super admin
        if user.role.name not in ['super_admin', 'admin_staff']:
            if user.role.name != 'hod':
                raise permissions.exceptions.PermissionDenied(
                    'Only HOD, Admin or super admin can allocate subjects'
                )

            # Check if HOD is of the correct department
            if not (hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department):
                raise permissions.exceptions.PermissionDenied(
                    'You are not assigned as HOD to any department'
                )

            if course_subject.course_year.program.department != user.employee_profile.department:
                raise permissions.exceptions.PermissionDenied(
                    'You can only allocate subjects for your department'
                )

        # Validate academic year is active
        academic_year = serializer.validated_data.get('academic_year')
        if academic_year and academic_year.status != 'active':
            raise permissions.exceptions.ValidationError(
                {'academic_year': 'Can only allocate subjects for active academic years'}
            )

        allocation = serializer.save(allocated_by=user)
        create_audit_log(
            user=user,
            action='CREATE',
            module='faculty_allocation',
            description=f'Allocated {allocation.faculty.email} to {allocation.course_subject.subject.code}',
            request=self.request,
            new_value={'faculty': allocation.faculty.email, 'subject': allocation.course_subject.subject.code}
        )
        return allocation


class FacultySubjectAllocationDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = FacultySubjectAllocation.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'GET':
            return FacultySubjectAllocationDetailSerializer
        return FacultySubjectAllocationSerializer
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHODOrAdminStaff()]
        return [permissions.IsAuthenticated()]
    
    def get_queryset(self):

        if getattr(self, "swagger_fake_view", False):
            return FacultySubjectAllocation.objects.none()

        user = self.request.user

        if not user.is_authenticated:
            return FacultySubjectAllocation.objects.none()

        queryset = FacultySubjectAllocation.objects.select_related(
            'course_subject',
            'course_subject__subject',
            'faculty',
            'section',
            'academic_year',
            'allocated_by'
        )

        if hasattr(user, 'role') and user.role and user.role.name == "faculty":
            queryset = queryset.filter(faculty=user)
        elif hasattr(user, 'role') and user.role and user.role.name == 'hod':
            if hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department:
                dept_programs = user.employee_profile.department.programs.all()
                dept_course_years = CourseYear.objects.filter(program__in=dept_programs)
                dept_course_subjects = CourseSubject.objects.filter(course_year__in=dept_course_years)
                queryset = queryset.filter(course_subject__in=dept_course_subjects)

        return queryset
    
    def perform_update(self, serializer):
        user = self.request.user

        # Check if user has a role
        if not hasattr(user, 'role') or not user.role:
            raise permissions.exceptions.PermissionDenied('User must have a role assigned')

        # Check permissions
        if user.role.name not in ['super_admin', 'admin_staff']:
            if user.role.name != 'hod':
                raise permissions.exceptions.PermissionDenied(
                    'Only HOD, Admin or super admin can update allocations'
                )

            if not (hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department):
                raise permissions.exceptions.PermissionDenied(
                    'You are not assigned as HOD to any department'
                )

        allocation = serializer.save()
        create_audit_log(
            user=user,
            action='UPDATE',
            module='faculty_allocation',
            description=f'Updated allocation for {allocation.faculty.email}',
            request=self.request
        )
        return allocation

    def perform_destroy(self, instance):
        user = self.request.user

        # Check if user has a role
        if not hasattr(user, 'role') or not user.role:
            raise permissions.exceptions.PermissionDenied('User must have a role assigned')

        # Check permissions
        if user.role.name not in ['super_admin', 'admin_staff']:
            if user.role.name != 'hod':
                raise permissions.exceptions.PermissionDenied(
                    'Only HOD, Admin or super admin can delete allocations'
                )

        # Soft delete (temporary delete) - deactivates the record
        # Can be reactivated by setting is_active=True
        instance.is_active = False
        instance.save()
        create_audit_log(
            user=user,
            action='DELETE',
            module='faculty_allocation',
            description=f'Temporarily deleted (deactivated) allocation for {instance.faculty.email}',
            request=self.request
        )
        return Response({
            'message': 'Allocation temporarily deleted (deactivated). It can be reactivated by setting is_active=True.',
            'delete_type': 'temporary',
            'note': 'Use permanent-delete endpoint to remove from database entirely.'
        }, status=status.HTTP_200_OK)


class FacultyAllocatedSectionsView(APIView):
    """
    API endpoint for faculty to get their allocated sections.
    Returns only sections where the logged-in faculty has active subject allocations.
    Super admin and admin staff can see all sections.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        academic_year_id = request.query_params.get('academic_year')
        program_id = request.query_params.get('program')
        course_year_id = request.query_params.get('course_year')

        # Get sections based on user role
        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            # Admins can see all sections
            sections_query = Section.objects.filter(is_active=True)
            if course_year_id:
                sections_query = sections_query.filter(course_year_id=course_year_id)
            if academic_year_id:
                sections_query = sections_query.filter(course_year__academic_year_id=academic_year_id)
            if program_id:
                sections_query = sections_query.filter(course_year__program_id=program_id)
        elif user.role.name == 'hod':
            # HOD can see sections in their department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department

            if dept:
                sections_query = Section.objects.filter(
                    is_active=True,
                    course_year__program__department=dept
                )
                if course_year_id:
                    sections_query = sections_query.filter(course_year_id=course_year_id)
                if academic_year_id:
                    sections_query = sections_query.filter(course_year__academic_year_id=academic_year_id)
                if program_id:
                    sections_query = sections_query.filter(course_year__program_id=program_id)
            else:
                sections_query = Section.objects.none()
        elif user.role.name == 'faculty':
            # Faculty can only see sections they are allocated to
            allocated_sections = FacultySubjectAllocation.objects.filter(
                faculty=user,
                is_active=True
            ).values_list('section_id', flat=True).distinct()

            sections_query = Section.objects.filter(
                id__in=allocated_sections,
                is_active=True
            )
            if course_year_id:
                sections_query = sections_query.filter(course_year_id=course_year_id)
            if academic_year_id:
                sections_query = sections_query.filter(course_year__academic_year_id=academic_year_id)
            if program_id:
                sections_query = sections_query.filter(course_year__program_id=program_id)
        else:
            sections_query = Section.objects.none()

        # Select related data and order
        sections = sections_query.select_related(
            'course_year__program'
        ).order_by('course_year__program__name', 'course_year__year_number', 'name')

        # Build response with current student count
        from student.models import Student
        results = []
        for section in sections:
            # Get current student count for this section (all students, not just active)
            # Capacity should consider all enrolled students
            current_count = Student.objects.filter(
                current_section=section
            ).count()

            results.append({
                'id': section.id,
                'name': section.name,
                'capacity': section.capacity,
                'current_count': current_count,
                'available_seats': section.capacity - current_count,
                'is_full': current_count >= section.capacity,
                'is_active': section.is_active,
                'course_year_id': section.course_year.id,
                'course_year_name': section.course_year.name,
                'course_year_year_number': section.course_year.year_number,
                'course_year_program': section.course_year.program.short_name or section.course_year.program.name,
                'program_name': section.course_year.program.name,
                'program_id': section.course_year.program_id,
                'year_name': f"Year {section.course_year.year_number or ''}",
                'academic_year': section.course_year.academic_year_id,
            })

        return Response({
            'results': results,
            'count': len(results)
        })


class StudyMaterialListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsFacultyOrAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_class = StudyMaterialFilter
    search_fields = ['title', 'description']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return StudyMaterialUploadSerializer
        return StudyMaterialSerializer

    def get_queryset(self):
        # Faculty manage their own materials; admins manage all of them
        role_name = getattr(getattr(self.request.user, 'role', None), 'name', None)
        if role_name in ['super_admin', 'platform_admin', 'admin_staff', 'principal']:
            queryset = StudyMaterial.objects.filter(is_active=True)
        else:
            queryset = StudyMaterial.objects.filter(
                faculty=self.request.user,
                is_active=True
            )

        queryset = queryset.select_related(
            'course_subject__subject',
            'section',
            'academic_year',
            'faculty'
        )

        # Apply additional filters from query params
        section = self.request.query_params.get('section')
        if section:
            queryset = queryset.filter(section_id=section)

        return queryset

    def perform_create(self, serializer):
        material = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='study_material',
            description=f'Uploaded study material {material.title}',
            request=self.request,
            new_value=serializer.data
        )


class StudyMaterialViewOnlyView(generics.ListAPIView):
    """
    API endpoint for students to view study materials
    """
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = StudyMaterialSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = StudyMaterialFilter
    search_fields = ['title', 'description']

    def get_queryset(self):
        queryset = StudyMaterial.objects.filter(
            is_active=True
        ).select_related(
            'course_subject__subject',
            'section',
            'academic_year',
            'faculty'
        )

        # For students, apply section filter from query params
        # Don't automatically filter by student's section - let them choose
        section = self.request.query_params.get('section')
        if section:
            queryset = queryset.filter(section_id=section)

        return queryset.order_by('-uploaded_at')

class StudyMaterialDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        material = get_object_or_404(StudyMaterial, pk=pk)

        if not material.file:
            return Response({"error": "File not found"}, status=status.HTTP_404_NOT_FOUND)

        try:
            file_path = material.file.path
        except Exception:
            return Response({"error": "File storage path unavailable"}, status=status.HTTP_404_NOT_FOUND)

        if not os.path.exists(file_path):
            return Response({"error": "File not found on disk"}, status=status.HTTP_404_NOT_FOUND)

        content_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
        filename = material.file_name or material.file.name.split('/')[-1]
        # Sanitize filename for Content-Disposition header
        safe_filename = filename.replace('"', '\\"').replace(',', '_')

        from django.http import FileResponse
        try:
            response = FileResponse(open(file_path, 'rb'), content_type=content_type)
            response['Content-Disposition'] = f'attachment; filename="{safe_filename}"'
            return response
        except Exception as exc:
            logger.exception("Failed to serve file %s: %s", file_path, exc)
            return Response({"error": "Unable to serve file"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class StudyMaterialDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = StudyMaterial.objects.all()
    serializer_class = StudyMaterialSerializer
    permission_classes = [permissions.IsAuthenticated, IsFacultyOrAdmin]

    def get_queryset(self):
        # Faculty manage their own materials; admins manage all of them
        role_name = getattr(getattr(self.request.user, 'role', None), 'name', None)
        if role_name in ['super_admin', 'platform_admin', 'admin_staff', 'principal']:
            return StudyMaterial.objects.filter(is_active=True)
        return StudyMaterial.objects.filter(
            faculty=self.request.user,
            is_active=True
        )

    def perform_update(self, serializer):
        material = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='study_material',
            description=f'Updated study material {material.title}',
            request=self.request
        )
        return material

    def perform_destroy(self, instance):
        # Soft delete (temporary delete) - deactivates the record
        # Can be reactivated by setting is_active=True
        instance.is_active = False
        instance.save()
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='study_material',
            description=f'Temporarily deleted (deactivated) study material {instance.title}',
            request=self.request
        )
        return Response({
            'message': 'Study material temporarily deleted (deactivated). It can be reactivated by setting is_active=True.',
            'delete_type': 'temporary',
            'note': 'Use permanent-delete endpoint to remove from database entirely.'
        }, status=status.HTTP_200_OK)


# Permanent Delete Views - Only Super Admin can permanently delete records
class AcademicYearPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete an academic year.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = AcademicYear.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            year = instance.year
            instance_id = instance.id

            # Check for dependencies before deleting
            if instance.course_years.exists():
                return Response(
                    {'error': 'Cannot permanently delete academic year with existing course years. Delete course years first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='academic_year',
                description=f'Permanently deleted academic year {year}',
                request=request,
                old_value={'id': instance_id, 'year': year}
            )

            return Response(
                {'message': f'Academic year {year} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting academic year: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class DepartmentPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete a department.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = Department.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            code = instance.code
            instance_id = instance.id

            # Check for dependencies before deleting
            if instance.programs.exists():
                return Response(
                    {'error': 'Cannot permanently delete department with existing programs. Delete programs first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='department',
                description=f'Permanently deleted department {code}',
                request=request,
                old_value={'id': instance_id, 'code': code, 'name': instance.name}
            )

            return Response(
                {'message': f'Department {code} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting department: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ProgramPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete a program.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = Program.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            code = instance.code
            instance_id = instance.id

            # Check for dependencies before deleting
            if instance.course_years.exists():
                return Response(
                    {'error': 'Cannot permanently delete program with existing course years. Delete course years first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='program',
                description=f'Permanently deleted program {code}',
                request=request,
                old_value={'id': instance_id, 'code': code, 'name': instance.name}
            )

            return Response(
                {'message': f'Program {code} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting program: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class CourseYearPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete a course year.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = CourseYear.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            name = instance.name
            instance_id = instance.id

            # Check for dependencies before deleting
            if instance.sections.exists():
                return Response(
                    {'error': 'Cannot permanently delete course year with existing sections. Delete sections first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if instance.subjects.exists():
                return Response(
                    {'error': 'Cannot permanently delete course year with existing subjects. Delete subjects first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='course_year',
                description=f'Permanently deleted course year {name}',
                request=request,
                old_value={'id': instance_id, 'name': name}
            )

            return Response(
                {'message': f'Course year {name} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting course year: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SectionPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete a section.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = Section.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            name = instance.name
            instance_id = instance.id

            # Check for dependencies before deleting
            from student.models import Student
            if Student.objects.filter(current_section=instance).exists():
                return Response(
                    {'error': 'Cannot permanently delete section with existing students. Reassign students first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='section',
                description=f'Permanently deleted section {name}',
                request=request,
                old_value={'id': instance_id, 'name': name}
            )

            return Response(
                {'message': f'Section {name} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting section: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class SubjectMasterPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete a subject master.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = SubjectMaster.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            code = instance.code
            instance_id = instance.id

            # Check for dependencies before deleting
            if instance.course_subjects.exists():
                return Response(
                    {'error': 'Cannot permanently delete subject with existing course subjects. Delete course subjects first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='subject_master',
                description=f'Permanently deleted subject {code}',
                request=request,
                old_value={'id': instance_id, 'code': code, 'name': instance.name}
            )

            return Response(
                {'message': f'Subject {code} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting subject: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class CourseSubjectPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete a course subject.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = CourseSubject.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            subject_code = instance.subject.code
            instance_id = instance.id

            # Check for dependencies before deleting
            if instance.faculty_allocations.exists():
                return Response(
                    {'error': 'Cannot permanently delete course subject with existing faculty allocations. Delete allocations first.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='course_subject',
                description=f'Permanently deleted course subject {subject_code}',
                request=request,
                old_value={'id': instance_id, 'subject_code': subject_code}
            )

            return Response(
                {'message': f'Course subject {subject_code} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting course subject: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class FacultySubjectAllocationPermanentDeleteView(generics.DestroyAPIView):
    """
    Permanently delete a faculty subject allocation.
    Only accessible by super admin.
    This is a hard delete - the record will be removed from the database.
    """
    queryset = FacultySubjectAllocation.objects.all()
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            instance_id = instance.id
            faculty_email = instance.faculty.email
            subject_code = instance.course_subject.subject.code

            # Perform hard delete
            instance.delete()

            create_audit_log(
                user=request.user,
                action='PERMANENT_DELETE',
                module='faculty_allocation',
                description=f'Permanently deleted allocation for {faculty_email} - {subject_code}',
                request=request,
                old_value={'id': instance_id, 'faculty': faculty_email, 'subject': subject_code}
            )

            return Response(
                {'message': f'Faculty allocation for {faculty_email} - {subject_code} has been permanently deleted from the database'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': f'Error deleting faculty allocation: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
