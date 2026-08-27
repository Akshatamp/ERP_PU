from rest_framework import generics, permissions, status, filters, views
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django.db import IntegrityError
from django_filters.rest_framework import DjangoFilterBackend
from datetime import timedelta
from academic.models import AcademicYear
from .models import ParentInfo, Student, StudentAcademicRecord, StudentSubjectRegistration, Document, StudentLeave
from .serializers import (
    StudentListSerializer, StudentDetailSerializer, StudentCreateSerializer, StudentUpdateSerializer,
    StudentAcademicRecordSerializer, StudentSubjectRegistrationSerializer, StudentSubjectRegistrationManageSerializer,
    DocumentSerializer, DocumentUploadSerializer, StudentAdmissionCancelSerializer,
    StudentLeaveSerializer
)
from accounts.permissions import (
    IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsHRManager,
    IsSuperAdminOrAdminStaff, IsSuperAdminOrHODOrAdminStaff
)
from audit.utils import create_audit_log
from config.authentication import QueryParamsJWTAuthentication
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from academic.models import FacultySubjectAllocation, CourseSubject, AcademicYear
from timetable.models import TimetableEntry
from enrollment.models import ElectiveSelection
import os

class StudentListCreateView(generics.ListCreateAPIView):
    """
    GET: List students with specific access rules.
    POST: Create a student (SuperAdmin/AdminStaff only).
    """
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['department', 'program', 'current_year', 'current_section', 'status', 'admission_type', 'is_active']
    search_fields = ['student_id', 'user__first_name', 'user__last_name', 'roll_number']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return StudentCreateSerializer
        return StudentListSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        # Order by most recently created students first
        queryset = Student.objects.all().order_by('-id')

        # Optional language (elective) filter by subject code, e.g. HIN/KAN/SAN
        language = self.request.query_params.get('language')
        if language:
            queryset = queryset.filter(
                subject_registrations__course_subject__is_elective=True,
                subject_registrations__course_subject__subject__code=language,
            ).distinct()

        if user.role.name == 'super_admin' or user.role.name == 'admin_staff' or user.role.name == 'platform_admin':
            return queryset

        if user.role.name == 'principal' or user.role.name == 'accountant':
            return queryset

        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(department=dept)
            return queryset.none()

        if user.role.name == 'faculty':
            allocations = FacultySubjectAllocation.objects.filter(faculty=user, is_active=True)
            sections = allocations.values_list('section', flat=True)
            subjects = allocations.values_list('course_subject', flat=True)
            return queryset.filter(Q(current_section__in=sections) | Q(subject_registrations__course_subject__in=subjects)).distinct()

        if user.role.name == 'student':
            return queryset.filter(user=user)

        return queryset.none()
        
        return Student.objects.none()

    def perform_create(self, serializer):
        # Get program and academic year for student_id generation
        program = serializer.validated_data.get('program')
        academic_year = serializer.validated_data.get('academic_year')

        if not program or not academic_year:
            raise ValidationError("Program and Academic Year are required for student_id generation")

        if not serializer.validated_data.get('student_id'):
            serializer.validated_data['student_id'] = self.generate_student_id(program, academic_year)

        try:
            student = serializer.save(created_by=self.request.user)
        except IntegrityError:
            serializer.validated_data['student_id'] = self.generate_student_id(program, academic_year)
            student = serializer.save(created_by=self.request.user)

        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='student',
            description=f"Created student profile for {student.student_id}",
            request=self.request,
            new_value=serializer.data
        )

    def generate_student_id(self, program, academic_year):
        """
        Generate a unique student_id.

        Format: {program_short_name}{year_last_2_digits}{sequence:04d}
        Example: BCA260001 for BCA program, 2026, first student
        """
        from django.db import connection

        year_suffix = str(academic_year.year)[-2:]
        program_code = program.short_name[:3].upper().strip()
        prefix = f"{program_code}{year_suffix}"

        # Use raw SQL to get all existing student_ids with this prefix
        existing_sequences = []
        with connection.cursor() as cursor:
            cursor.execute('''
                SELECT student_id
                FROM student_student
                WHERE student_id LIKE %s
            ''', [f'{prefix}%'])
            results = cursor.fetchall()

        for result in results:
            student_id = result[0]
            # Extract the sequence number (last 4 digits)
            try:
                sequence = int(student_id[-4:])
                existing_sequences.append(sequence)
            except (ValueError, IndexError):
                continue

        # Find the next available sequence
        sequence = 1
        while sequence in existing_sequences:
            sequence += 1
            # Safety check to prevent infinite loop
            if sequence > 10000:
                raise ValidationError("Unable to generate unique student_id after many attempts")

        return f"{prefix}{sequence:04d}"

class StudentDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET: Detail student view with RBAC.
    PUT/PATCH: Update student profile.
    DELETE: Soft delete student.
    """
    queryset = Student.objects.all()
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return StudentUpdateSerializer
        return StudentDetailSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'DELETE':
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        
        if user.role.name in ['super_admin', 'admin_staff', 'principal', 'platform_admin']:
            return obj
        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if obj.department == dept:
                return obj
        if user.role.name == 'student' and obj.user == user:
            return obj
        if user.role.name == 'faculty':
            is_allocated = FacultySubjectAllocation.objects.filter(
                faculty=user,
                is_active=True
            ).filter(
                Q(section=obj.current_section) | Q(course_subject__student_registrations__student=obj)
            ).exists()
            if is_allocated:
                return obj
                
        self.permission_denied(self.request)

    # Fields that place a student academically. These are locked once the
    # student has a promotion record, because editing them would desync the
    # student from their promotion history (from_year/to_year).
    PROMOTION_LOCKED_FIELDS = [
        'student_id', 'department', 'program', 'current_year',
        'current_section', 'academic_year', 'admission_cycle', 'status',
    ]

    def _check_promotion_lock(self, obj, data):
        """Block CHANGES (not resubmissions of unchanged values) to academic
        fields while a non-rejected promotion record exists for the student."""
        from result.models import StudentPromotion

        promotion = StudentPromotion.objects.filter(
            student=obj
        ).exclude(status='rejected').select_related('to_year').first()
        if not promotion:
            return

        changed = []
        for field in self.PROMOTION_LOCKED_FIELDS:
            if field not in data:
                continue
            new_value = data.get(field)
            if field.endswith('_id') or field in (
                    'department', 'program', 'current_year', 'current_section',
                    'academic_year', 'admission_cycle'):
                try:
                    current = getattr(obj, f'{field}_id')
                    incoming = int(new_value) if new_value is not None else None
                except (TypeError, ValueError):
                    changed.append(field)
                    continue
            else:
                current = str(getattr(obj, field) or '')
                incoming = str(new_value) if new_value is not None else ''
            if incoming != current:
                changed.append(field)

        if changed:
            status_label = promotion.get_status_display()
            raise ValidationError(
                f"{obj.student_id} has a {status_label} promotion record to "
                f"{promotion.to_year.name}. Academic details are locked — "
                "reject/delete the promotion record (Promotions > Approval Queue) "
                f"to edit them. Locked fields: {', '.join(changed)}."
            )

    def update(self, request, *args, **kwargs):
        user = request.user
        obj = self.get_object()

        if user.role.name == 'student':
            restricted_fields = ['student_id', 'department', 'program', 'current_year', 'current_section', 'status', 'is_active', 'academic_year']
            for field in restricted_fields:
                if field in request.data:
                    return Response({"error": f"Students cannot update {field}"}, status=status.HTTP_403_FORBIDDEN)
        elif user.role.name not in ['super_admin', 'admin_staff', 'platform_admin']:
             return Response({"error": "Only admins can update student profiles"}, status=status.HTTP_403_FORBIDDEN)

        # Graduated students (status='passed', set when a graduation is
        # approved): the record is final and entirely read-only.
        if obj.status == 'passed':
            return Response(
                {"error": (
                    f"{obj.student_id} has passed and completed the course. "
                    "The student record is read-only and cannot be edited."
                )},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Promoted students: academic placement fields are read-only
        self._check_promotion_lock(obj, request.data)

        old_value = StudentDetailSerializer(obj).data
        response = super().update(request, *args, **kwargs)

        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='student',
            description=f"Updated student profile {obj.student_id}",
            request=request,
            old_value=old_value,
            new_value=response.data
        )
        return response

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()

        # A graduated student's record is final - it must not be soft-deleted
        # (withdrawn) either, or the graduation history loses its student.
        if obj.status == 'passed':
            return Response(
                {"error": (
                    f"{obj.student_id} has passed and completed the course. "
                    "The student record is read-only and cannot be deleted."
                )},
                status=status.HTTP_400_BAD_REQUEST
            )

        return super().destroy(request, *args, **kwargs)

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.status = 'withdrawn'
        instance.save()
        
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='student',
            description=f"Soft deleted student {instance.student_id}",
            request=self.request
        )

class StudentAcademicRecordListCreateView(generics.ListCreateAPIView):
    serializer_class = StudentAcademicRecordSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'course_year', 'status', 'academic_year']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        queryset = StudentAcademicRecord.objects.all()

        if user.role.name in ['super_admin', 'admin_staff']:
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
        if user.role.name == 'faculty':
            return queryset.filter(Q(section__faculty_allocations__faculty=user) | Q(student__subject_registrations__course_subject__faculty_allocations__faculty=user)).distinct()
        if user.role.name == 'student':
            return queryset.filter(student__user=user)
        return StudentAcademicRecord.objects.none()

    def perform_create(self, serializer):
        record = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='student_academic_record',
            description=f"Created academic record for {record.student.student_id}",
            request=self.request,
            new_value=serializer.data
        )

class StudentAcademicRecordDetailView(generics.RetrieveUpdateAPIView):
    queryset = StudentAcademicRecord.objects.all()
    serializer_class = StudentAcademicRecordSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return [IsSuperAdminOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        return obj

    def perform_update(self, serializer):
        old_value = StudentAcademicRecordSerializer(self.get_object()).data
        record = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='student_academic_record',
            description=f"Updated academic record for {record.student.student_id}",
            request=self.request,
            old_value=old_value,
            new_value=serializer.data
        )

class StudentSubjectRegistrationListView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'course_subject', 'status', 'academic_year']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return StudentSubjectRegistrationManageSerializer
        return StudentSubjectRegistrationSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [permissions.IsAuthenticated(), IsSuperAdminOrHODOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        queryset = StudentSubjectRegistration.objects.select_related(
            'student', 'student__user', 'course_subject__subject', 'course_subject__course_year__program'
        )

        if user.role.name in ['super_admin', 'admin_staff']:
            pass
        elif user.role.name == 'student':
            queryset = queryset.filter(student__user=user)
        elif user.role.name == 'faculty':
            queryset = queryset.filter(course_subject__faculty_allocations__faculty=user)
        elif user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                queryset = queryset.filter(student__department=dept)
            else:
                return StudentSubjectRegistration.objects.none()
        else:
            return StudentSubjectRegistration.objects.none()

        student_param = self.request.query_params.get('student_id') or self.request.query_params.get('student')
        if student_param:
            queryset = queryset.filter(student_id=student_param)
            student = Student.objects.filter(pk=student_param).first()
            if student:
                queryset = queryset.filter(course_subject__course_year__program=student.program)
                # Show only the student's CURRENT academic-year registrations
                # on the profile unless an explicit academic_year filter is
                # given - legacy rows from earlier years no longer double up
                explicit_ay = self.request.query_params.get('academic_year')
                if not explicit_ay and student.academic_year_id:
                    queryset = queryset.filter(academic_year=student.academic_year_id)
            else:
                return StudentSubjectRegistration.objects.none()

        # Order subjects: Elective first, then English, then others by code
        from django.db.models import Case, When, Value, BooleanField
        return queryset.annotate(
            is_elective_flag=Case(
                When(course_subject__is_elective=True, then=Value(True)),
                default=Value(False),
                output_field=BooleanField()
            ),
            is_english_flag=Case(
                When(course_subject__subject__code__istartswith='ENG', then=Value(True)),
                default=Value(False),
                output_field=BooleanField()
            )
        ).order_by('-is_elective_flag', '-is_english_flag', 'course_subject__subject__code')

    def perform_create(self, serializer):
        registration = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='student_subject_registration',
            description=f"Registered {registration.course_subject} for {registration.student.student_id}",
            request=self.request,
            new_value=StudentSubjectRegistrationSerializer(registration).data
        )


class StudentSubjectRegistrationDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = StudentSubjectRegistrationSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'DELETE':
            return [permissions.IsAuthenticated(), IsSuperAdminOrHODOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        queryset = StudentSubjectRegistration.objects.select_related(
            'student', 'student__user', 'course_subject__subject'
        )

        if user.role.name in ['super_admin', 'admin_staff']:
            return queryset
        if user.role.name == 'student':
            return queryset.filter(student__user=user)
        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(student__department=dept)
            return queryset.none()
        return StudentSubjectRegistration.objects.none()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        create_audit_log(
            user=request.user,
            action='DELETE',
            module='student_subject_registration',
            description=f"Unregistered {instance.course_subject} for {instance.student.student_id}",
            request=request
        )


class CarryForwardSubjectsView(APIView):
    """API endpoint to trigger carry-forward of failed subjects"""
    permission_classes = [permissions.IsAuthenticated, IsSuperAdminOrHODOrAdminStaff]

    def post(self, request):
        """Trigger carry-forward process for students with failed subjects"""
        from student.services import CarryForwardService

        data = request.data
        student_id = data.get('student_id')
        academic_year_id = data.get('academic_year_id')
        dry_run = data.get('dry_run', False)

        # Get target academic year
        if academic_year_id:
            try:
                academic_year = AcademicYear.objects.get(id=academic_year_id)
            except AcademicYear.DoesNotExist:
                return Response({'error': 'Academic year not found'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            academic_year = AcademicYear.objects.filter(is_current=True).first()
            if not academic_year:
                return Response({'error': 'No current academic year found'}, status=status.HTTP_400_BAD_REQUEST)

        # Process specific student or all students
        if student_id:
            try:
                student = Student.objects.get(student_id=student_id)
                results = CarryForwardService.carry_forward_all_failed_subjects(
                    student, academic_year, dry_run
                )

                # Log the action
                create_audit_log(
                    user=request.user,
                    action='CARRY_FORWARD',
                    module='student_subject_registration',
                    description=f"Carry-forward for student {student.student_id}: "
                                f"{results.get('carried_forward', 0)} subjects carried forward",
                    request=request
                )

                return Response({
                    'student': student_id,
                    'academic_year': academic_year.year,
                    'dry_run': dry_run,
                    'results': results
                })

            except Student.DoesNotExist:
                return Response({'error': 'Student not found'}, status=status.HTTP_404_NOT_FOUND)
        else:
            # Process all students
            results = CarryForwardService.process_all_students(academic_year, dry_run)

            # Log the action
            create_audit_log(
                user=request.user,
                action='CARRY_FORWARD_ALL',
                module='student_subject_registration',
                description=f"Bulk carry-forward for {results.get('total_students', 0)} students: "
                            f"{results.get('total_carried_forward', 0)} subjects carried forward",
                request=request
            )

            return Response({
                'academic_year': academic_year.year,
                'dry_run': dry_run,
                'results': results
            })

    def get(self, request):
        """Get carry-forward status for students"""
        student_id = request.query_params.get('student_id')

        if student_id:
            try:
                student = Student.objects.get(student_id=student_id)
                failed_subjects = StudentSubjectRegistration.objects.filter(
                    student=student,
                    status__in=['failed', 'withdrew'],
                    is_carry_forward=False
                ).select_related('course_subject__subject', 'academic_year')

                carry_forwards = StudentSubjectRegistration.objects.filter(
                    student=student,
                    is_carry_forward=True
                ).select_related('course_subject__subject', 'academic_year', 'original_registration')

                return Response({
                    'student_id': student_id,
                    'student_name': student.user.get_full_name(),
                    'failed_subjects_count': failed_subjects.count(),
                    'failed_subjects': StudentSubjectRegistrationSerializer(failed_subjects, many=True).data,
                    'carry_forwards_count': carry_forwards.count(),
                    'carry_forwards': StudentSubjectRegistrationSerializer(carry_forwards, many=True).data,
                })

            except Student.DoesNotExist:
                return Response({'error': 'Student not found'}, status=status.HTTP_404_NOT_FOUND)
        else:
            # Get summary for all students
            from django.db.models import Count, Q

            students_with_failures = Student.objects.filter(
                subject_registrations__status__in=['failed', 'withdrew'],
                subject_registrations__is_carry_forward=False
            ).annotate(
                failed_count=Count('subject_registrations', filter=Q(
                    subject_registrations__status__in=['failed', 'withdrew'],
                    subject_registrations__is_carry_forward=False
                ))
            ).distinct()

            summary = []
            for student in students_with_failures:
                summary.append({
                    'student_id': student.student_id,
                    'student_name': student.user.get_full_name(),
                    'current_year': student.current_year.name if student.current_year else 'Not assigned',
                    'academic_year': student.academic_year.year if student.academic_year else 'Not assigned',
                    'failed_count': student.failed_count
                })

            return Response({
                'total_students_with_failures': len(summary),
                'students': summary
            })
        return super().destroy(request, *args, **kwargs)

class MySubjectsListView(APIView):
    """
    GET: For the logged-in student, their registered subjects UNION the
    subjects allocated to their section via the published timetable, plus the
    approved elective. A partially published timetable must not hide the
    student's registrations, and stale registrations must not duplicate
    subjects - so both sources are merged and rendered once per Subject.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user = request.user
        subjects = []

        if user.role.name == 'student' and hasattr(user, 'student_profile') and user.student_profile:
            profile = user.student_profile
            subject_ids = set()

            # Timetable contributions (non-elective, published, AY-scoped)
            if profile.current_section:
                te_qs = TimetableEntry.objects.filter(
                    section=profile.current_section,
                    is_published=True,
                    course_subject__is_elective=False,
                )
                academic_year = profile.academic_year or AcademicYear.objects.filter(is_current=True).first()
                if academic_year:
                    te_qs = te_qs.filter(academic_year=academic_year)
                subject_ids.update(te_qs.values_list('course_subject_id', flat=True).distinct())

            # Add elective selections
            elective = profile.elective_selections.filter(
                is_approved=True
            ).select_related('chosen_elective_subject__subject').first()
            if elective:
                subject_ids.add(elective.chosen_elective_subject_id)

            # Always merge in the student's registrations: the section
            # timetable may be missing or only partially published, in which
            # case an exclusive either/or would hide subjects the student is
            # genuinely registered for.
            from student.models import StudentSubjectRegistration
            from datetime import date as _date
            # Promoted students accumulate registrations across years:
            # Year-1 rows, Year-2 twin rows (different CourseSubject, same
            # Subject) when twins exist, and carried rows that keep the
            # Year-1 CourseSubject when they do not. Pick ONE
            # CourseSubject per distinct Subject - preferring the one on
            # the student's current course year, else the newest
            # registration - so no subject is listed twice and none
            # disappears for want of a current-year twin.
            current_year_id = profile.current_year_id
            chosen = {}  # subject_id -> (priority tuple, course_subject_id)
            registrations = StudentSubjectRegistration.objects.filter(
                student=profile
            ).select_related('course_subject', 'academic_year')
            for reg in registrations:
                cs = reg.course_subject
                if cs is None:
                    continue
                is_current = bool(current_year_id) and cs.course_year_id == current_year_id
                ay_start = reg.academic_year.start_date if reg.academic_year else _date.min
                candidate = ((1 if is_current else 0, ay_start, reg.id), cs.id)
                existing = chosen.get(cs.subject_id)
                if existing is None or candidate[0] > existing[0]:
                    chosen[cs.subject_id] = candidate
            subject_ids.update(cs_id for _, cs_id in chosen.values())

            course_subjects = CourseSubject.objects.filter(
                id__in=subject_ids
            ).select_related('subject').order_by('subject__code')

            seen_subject_ids = set()
            for cs in course_subjects:
                # Final guard: the timetable and the registration dedupe can
                # contribute different CourseSubject rows for the SAME
                # Subject (e.g. a Year-1 timetable entry alongside a Year-2
                # twin registration) - render each Subject only once
                if cs.subject_id in seen_subject_ids:
                    continue
                if cs.is_elective and (not elective or elective.chosen_elective_subject_id != cs.id):
                    continue
                seen_subject_ids.add(cs.subject_id)
                subjects.append({
                    'id': cs.id,
                    'course_subject': cs.id,
                    'subject_code': cs.subject.code,
                    'subject_name': cs.subject.name,
                    'is_elective': cs.is_elective,
                    'status': 'approved' if cs.is_elective else 'registered',
                })

        return Response(subjects)

class DocumentListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['doc_for', 'student', 'employee', 'document_type', 'is_verified']
    search_fields = ['student__student_id', 'employee__employee_profile__employee_id', 'employee__username']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return DocumentUploadSerializer
        return DocumentSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Document.objects.select_related(
            'student__user',
            'employee__employee_profile',
            'verified_by'
        ).all()

        if user.role.name in ['super_admin', 'admin_staff', 'hr_manager']:
            return queryset
        if user.role.name == 'student':
            return queryset.filter(student__user=user)
        return queryset.filter(employee=user)

    def perform_create(self, serializer):
        user = self.request.user
        if user.role.name == 'student':
            student_profile = getattr(user, 'student_profile', None)
            student_id = serializer.validated_data.get('student')
            if not student_profile or (not student_id or student_id != student_profile.id) or serializer.validated_data.get('doc_for') != 'student':
                raise permissions.exceptions.PermissionDenied("Students can only upload their own student documents")

        doc = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='document',
            description=f"Uploaded document {doc.document_type} for {doc.doc_for}",
            request=self.request,
            new_value=serializer.data
        )

class DocumentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Document.objects.select_related(
        'student__user',
        'employee__employee_profile',
        'verified_by'
    ).all()

    def get_serializer_class(self):
        return DocumentSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        if user.role.name in ['super_admin', 'admin_staff', 'hr_manager']:
            return obj
        if obj.doc_for == 'student' and obj.student.user == user:
            return obj
        if obj.doc_for == 'employee' and obj.employee == user:
            return obj
        self.permission_denied(self.request)

    def update(self, request, *args, **kwargs):
        user = request.user
        instance = self.get_object()

        return super().update(request, *args, **kwargs)

    def perform_destroy(self, instance):
        user = self.request.user
        can_delete = False
        if user.role.name in ['super_admin', 'admin_staff']:
            can_delete = True
        elif instance.doc_for == 'student' and instance.student.user == user:
            can_delete = True
        elif instance.doc_for == 'employee' and instance.employee == user:
            can_delete = True

        if not can_delete:
            raise permissions.exceptions.PermissionDenied("You do not have permission to delete this document")

        if instance.file:
            instance.file.delete(save=False)
            
        instance.delete()
        
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='document',
            description=f"Deleted document {instance.document_type}",
            request=self.request
        )


class DocumentDownloadView(views.APIView):
    # Accepts the JWT via ?token= (downloads can't send Authorization
    # headers). This runs BEFORE the handler, so request.user is resolved
    # and the institution context is set correctly for the object lookup.
    permission_classes = [permissions.AllowAny]
    authentication_classes = [QueryParamsJWTAuthentication]

    def get(self, request, pk):
        user = request.user

        # Fallback token validation (e.g. if the authentication class did
        # not run); also fixes the institution context from the token user
        token_param = request.query_params.get('token')
        if not user.is_authenticated and token_param:
            from rest_framework_simplejwt.authentication import JWTAuthentication
            from rest_framework_simplejwt.exceptions import InvalidToken
            from institution.models import set_current_institution, set_allow_all
            try:
                validated_token = JWTAuthentication().get_validated_token(token_param)
                user = JWTAuthentication().get_user(validated_token)
                if getattr(user, 'institution', None):
                    set_current_institution(user.institution)
                elif getattr(user, 'student_profile', None) and user.student_profile.institution:
                    set_current_institution(user.student_profile.institution)
                elif getattr(user, 'employee_profile', None) and getattr(user.employee_profile, 'institution', None):
                    set_current_institution(user.employee_profile.institution)
                else:
                    set_allow_all(True)
            except (InvalidToken, Exception):
                return Response({"error": "Invalid or expired token"}, status=status.HTTP_401_UNAUTHORIZED)

        if not user.is_authenticated:
            return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

        # Institution-aware lookup happens AFTER the user is resolved so the
        # scoping uses the downloader's institution, not the anonymous default
        doc = get_object_or_404(
            Document.objects.select_related('student__user', 'employee'),
            pk=pk
        )

        if user.role.name not in ['super_admin', 'admin_staff', 'hr_manager']:
            if doc.doc_for == 'student' and doc.student and doc.student.user == user:
                pass
            elif doc.doc_for == 'employee' and doc.employee == user:
                pass
            else:
                return Response({"error": "You do not have permission to download this document"}, status=status.HTTP_403_FORBIDDEN)

        if not doc.file:
            return Response({"error": "File not found"}, status=status.HTTP_404_NOT_FOUND)

        from django.http import FileResponse
        import mimetypes

        file_path = doc.file.path
        if not os.path.exists(file_path):
            return Response({"error": "File not found on disk"}, status=status.HTTP_404_NOT_FOUND)

        content_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
        filename = doc.file_name or doc.file.name.split('/')[-1]

        response = FileResponse(open(file_path, 'rb'), content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


class StudentLeaveListCreateView(generics.ListCreateAPIView):
    serializer_class = StudentLeaveSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, 'student_profile'):
            return StudentLeave.objects.filter(student=user.student_profile)
        return StudentLeave.objects.none()

    def perform_create(self, serializer):
        serializer.save()


class StudentLeaveDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = StudentLeaveSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, 'student_profile'):
            return StudentLeave.objects.filter(student=user.student_profile)
        return StudentLeave.objects.none()

    def perform_update(self, serializer):
        if self.request.data.get('status') == 'cancelled':
            serializer.save(status='cancelled')
        else:
            serializer.save()


class StudentLeavePendingListView(generics.ListAPIView):
    serializer_class = StudentLeaveSerializer
    permission_classes = [permissions.IsAuthenticated, IsFaculty]

    def get_queryset(self):
        user = self.request.user
        try:
            employee = user.employee_profile
            sections = employee.mentored_sections.all()
            return StudentLeave.objects.filter(
                student__current_section__in=sections,
                status='pending'
            ).select_related('student', 'student__user', 'student__current_section')
        except:
            return StudentLeave.objects.none()


class StudentLeaveApproveView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsFaculty]

    def patch(self, request, pk):
        leave = get_object_or_404(StudentLeave, pk=pk, status='pending')
        try:
            employee = request.user.employee_profile
        except:
            return Response({"error": "Faculty profile not found"}, status=status.HTTP_403_FORBIDDEN)

        if not leave.student.current_section or leave.student.current_section.class_teacher != employee:
            return Response({"error": "You are not the class teacher for this student"}, status=status.HTTP_403_FORBIDDEN)

        leave.status = 'approved'
        leave.approved_by = request.user
        leave.approved_at = timezone.now()
        leave.save()

        from attendance.models import AttendanceRecord
        current = leave.from_date
        while current <= leave.to_date:
            AttendanceRecord.objects.filter(
                student=leave.student,
                attendance__date=current
            ).exclude(status='leave').update(status='leave')
            current += timedelta(days=1)

        return Response(StudentLeaveSerializer(leave).data)


class StudentLeaveRejectView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsFaculty]

    @swagger_auto_schema(request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={'rejection_reason': openapi.Schema(type=openapi.TYPE_STRING)},
        example={'rejection_reason': 'Insufficient documentation attached'}
    ))
    def patch(self, request, pk):
        leave = get_object_or_404(StudentLeave, pk=pk, status='pending')
        try:
            employee = request.user.employee_profile
        except:
            return Response({"error": "Faculty profile not found"}, status=status.HTTP_403_FORBIDDEN)

        if not leave.student.current_section or leave.student.current_section.class_teacher != employee:
            return Response({"error": "You are not the class teacher for this student"}, status=status.HTTP_403_FORBIDDEN)

        leave.status = 'rejected'
        leave.rejection_reason = request.data.get('rejection_reason', '')
        leave.save()

        return Response(StudentLeaveSerializer(leave).data)