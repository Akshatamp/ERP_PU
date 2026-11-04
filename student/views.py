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
from accounts.models import CustomUser
from utils.whatsapp_templates import WELCOME_STUDENT
from audit.utils import create_audit_log
from config.authentication import QueryParamsJWTAuthentication
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from academic.models import FacultySubjectAllocation, CourseSubject, AcademicYear
from timetable.models import TimetableEntry
from enrollment.models import ElectiveSelection
from .services import filter_students_for_course_subject, get_registered_subjects
import os
import logging

logger = logging.getLogger(__name__)


def _send_email_for_notification(notification):
    """Best-effort auto-send of a notification over email. Never raises."""
    from utils.notify import send_email_auto
    return send_email_auto(notification)

class StudentListCreateView(generics.ListCreateAPIView):
    """
    GET: List students with specific access rules.
    POST: Create a student (SuperAdmin/AdminStaff only).
    """
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['department', 'program', 'current_year', 'current_section', 'status', 'admission_type', 'is_active', 'academic_year']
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
        # Deactivated students are hidden by default; an explicit
        # ?is_active=false filter still works through DjangoFilterBackend.
        base = Student.objects.all().order_by('-id')
        if self.request.query_params.get('is_active') is None:
            base = base.filter(is_active=True)
        queryset = base

        # Optional language (elective) filter by subject code, e.g. HIN/KAN/SAN
        language = self.request.query_params.get('language')
        if language:
            queryset = queryset.filter(
                subject_registrations__course_subject__is_elective=True,
                subject_registrations__course_subject__subject__code=language,
            ).distinct()

        # Elective roster filter by course_subject id: when marking
        # attendance for an elective subject, only students registered
        # for that elective should be listed. Delegates to the canonical
        # service so the legacy approved-ElectiveSelection path (no
        # registration row) is honored too, exactly like exam seating.
        elective_subject = self.request.query_params.get('elective_subject')
        if elective_subject:
            try:
                cs = CourseSubject.objects.filter(
                    id=elective_subject, is_elective=True
                ).first()
            except (ValueError, TypeError):
                cs = None
            if cs:
                queryset = filter_students_for_course_subject(queryset, cs)
            else:
                # An explicit elective roster was requested but the id is
                # not an elective subject - return nobody rather than
                # leaking the whole section. The caller asked for a
                # subject-specific roster, not everyone.
                queryset = queryset.none()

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
        # for the current institution (avoids overlapping sequence across institutions)
        institution_id = self.request.user.institution_id
        existing_sequences = []
        with connection.cursor() as cursor:
            cursor.execute('''
                SELECT student_id
                FROM student_student
                WHERE student_id LIKE %s
                AND institution_id = %s
            ''', [f'{prefix}%', institution_id])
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


class StudentWelcomeWhatsAppView(APIView):
    """Send welcome WhatsApp message to a newly created student."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        student = get_object_or_404(Student, pk=pk)
        user = request.user

        if not student.user_id:
            return Response(
                {"error": "This student has no linked user account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        phone = getattr(student.user, 'phone', None)
        if not phone:
            return Response(
                {"error": "This student has no phone number on file."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            from utils.whatsapp import send_whatsapp_template

            def _welcome_params(student):
                # welcome_student body: "Welcome to {{1}}, {{2}}! Your
                # admission to {{3}} is confirmed."
                institution_label = (
                    student.institution.name if getattr(student, 'institution', None)
                    else "CampusOS"
                )
                program_label = (
                    student.program.short_name
                    if student.program else "N/A"
                )
                return [
                    institution_label,
                    student.user.first_name or student.student_id,
                    program_label,
                ]

            result = send_whatsapp_template(
                phone=phone,
                template_name=WELCOME_STUDENT,
                params=_welcome_params(student),
            )
            if result.get("success"):
                create_audit_log(
                    user=user,
                    action='SEND',
                    module='student_whatsapp',
                    description=f"Sent welcome WhatsApp to {student.student_id}",
                    request=request,
                )
                return Response({
                    "message": "Welcome WhatsApp sent successfully.",
                    "student_id": student.student_id,
                    "phone": phone,
                })
            else:
                return Response(
                    {"error": result.get("error", "Failed to send WhatsApp")},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
        except Exception as e:
            logger.exception("Welcome WhatsApp failed for student %s", student.student_id)
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class StudentBulkWelcomeWhatsAppView(APIView):
    """Send welcome WhatsApp message to multiple selected students in bulk."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        student_ids = request.data.get('student_ids', [])

        if not student_ids or not isinstance(student_ids, list):
            return Response(
                {"error": "student_ids list is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        students = Student.objects.filter(id__in=student_ids)
        sent_count = 0
        errors = []

        for student in students:
            if not student.user_id:
                errors.append(f"{student.student_id}: no linked user account")
                continue

            phone = getattr(student.user, 'phone', None)
            if not phone:
                errors.append(f"{student.student_id}: no phone number")
                continue

            try:
                from utils.whatsapp import send_whatsapp_template
                result = send_whatsapp_template(
                    phone=phone,
                    template_name=WELCOME_STUDENT,
                    params=[
                        student.institution.name if getattr(student, 'institution', None) else "CampusOS",
                        student.user.first_name or student.student_id,
                        student.program.short_name if getattr(student, 'program', None) else "N/A",
                    ],
                )
                if result.get("success"):
                    sent_count += 1
                    create_audit_log(
                        user=user,
                        action='SEND',
                        module='student_whatsapp_bulk',
                        description=f"Sent welcome WhatsApp to {student.student_id} (bulk)",
                        request=request,
                    )
                else:
                    errors.append(f"{student.student_id}: {result.get('error', 'failed')}")
            except Exception as e:
                logger.exception("Bulk welcome WhatsApp failed for student %s", student.student_id)
                errors.append(f"{student.student_id}: {str(e)}")

        message = f"Welcome WhatsApp sent to {sent_count} student(s)"
        if errors:
            message += f". {len(errors)} failed."

        return Response({
            "message": message,
            "sent_count": sent_count,
            "failed_count": len(errors),
            "errors": errors[:10]
        })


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

    Staff roles (super_admin / admin_staff / hod / principal / accountant /
    faculty) may pass ?student_id=<id> to fetch any student's subject list
    (used by the Attendance Summary drill-down).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user = request.user
        role_name = user.role.name if user.role else None

        if role_name == 'student':
            if not hasattr(user, 'student_profile') or not user.student_profile:
                return Response([])
            profile = user.student_profile
        else:
            student_id = request.query_params.get('student_id')
            if student_id:
                if role_name not in ('super_admin', 'admin_staff', 'hod', 'principal', 'accountant', 'platform_admin', 'faculty'):
                    return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
                profile = get_object_or_404(Student, pk=student_id)
            else:
                return Response([])

        return Response(get_registered_subjects(profile))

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

        # Notify the review staff (super_admin / admin_staff / hr_manager) so
        # uploaded documents get verified promptly. When a super_admin or
        # admin_staff performs the upload, EVERYONE gets notified instead.
        try:
            from notification.models import Notification
            owner_label = None
            if doc.doc_for == 'student' and doc.student:
                owner_label = doc.student.user.get_full_name() if doc.student.user_id else doc.student.student_id
            elif doc.doc_for == 'employee' and doc.employee:
                owner_label = doc.employee.get_full_name()

            if user.role.name in ['super_admin', 'admin_staff']:
                notification = Notification.objects.create(
                    title=f"Document Uploaded: {doc.document_type}",
                    message=(
                        f"{user.get_full_name()} uploaded {doc.document_type} "
                        f"({doc.doc_for}{' - ' + owner_label if owner_label else ''}). "
                        "Please review it."
                    ),
                    notification_type='document',
                    priority='high',
                    sent_by=user,
                    is_global=True,
                    sent_at=timezone.now(),
                )
                _send_email_for_notification(notification)
                return

            staff_ids = list(
                CustomUser.objects.filter(
                    role__name__in=['super_admin', 'admin_staff', 'hr_manager'],
                    is_active=True,
                ).exclude(id=user.id).values_list('id', flat=True)
            )
            if staff_ids:
                notification = Notification.objects.create(
                    title=f"Document Uploaded: {doc.document_type}",
                    message=(
                        f"{user.get_full_name()} uploaded {doc.document_type} "
                        f"({doc.doc_for}{' - ' + owner_label if owner_label else ''}). "
                        "Please review it."
                    ),
                    notification_type='document',
                    priority='medium',
                    sent_by=user,
                    target_users=staff_ids,
                    sent_at=timezone.now(),
                )
                _send_email_for_notification(notification)

            # Acknowledge the upload to the uploader (owner) as well
            owner_notification = Notification.objects.create(
                title=f"Document Uploaded: {doc.document_type}",
                message=(
                    f"Your document ({doc.document_type}) for {doc.doc_for}"
                    f"{' - ' + owner_label if owner_label else ''} has been uploaded successfully."
                ),
                notification_type='document',
                priority='low',
                sent_by=user,
                target_users=[user.id],
                sent_at=timezone.now(),
            )
            _send_email_for_notification(owner_notification)
        except Exception:
            logger.exception("Document upload notification failed for %s", doc.pk)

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


class DocumentReviewView(APIView):
    """Verify or reject a submitted document and notify its owner."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        document = get_object_or_404(Document, pk=pk)

        if request.user.role.name not in ['super_admin', 'admin_staff', 'hr_manager']:
            raise permissions.exceptions.PermissionDenied(
                "You do not have permission to review documents."
            )

        value = request.data.get('is_verified')
        if isinstance(value, str):
            is_verified = value.strip().lower() in ('true', '1', 'yes')
        else:
            is_verified = bool(value)
        remarks = request.data.get('remarks', '')

        document.is_verified = is_verified
        document.verified_by = request.user
        document.verified_at = timezone.now()
        document.remarks = remarks
        document.save()

        # Notify the document owner (student flow from the scenarios)
        try:
            owner_user_id = None
            if document.doc_for == 'student' and document.student and document.student.user_id:
                owner_user_id = document.student.user_id
            if owner_user_id:
                from notification.models import Notification
                if is_verified:
                    message = f"Your document ({document.document_type}) has been verified."
                    title = f"Document Verified: {document.document_type}"
                    notification_type = 'general'
                    priority = 'medium'
                else:
                    message = (
                        f"Your document ({document.document_type}) was rejected. "
                        "Please re-upload a clear copy."
                    )
                    if remarks:
                        message += f" Reason: {remarks}"
                    title = f"Document Rejected: {document.document_type}"
                    notification_type = 'general'
                    priority = 'high'
                notification = Notification.objects.create(
                    title=title,
                    message=message,
                    notification_type=notification_type,
                    priority=priority,
                    sent_by=request.user,
                    target_users=[owner_user_id],
                    sent_at=timezone.now(),
                )
                _send_email_for_notification(notification)
        except Exception:
            logger.exception("Document review notification failed for %s", document.pk)

        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='document',
            description=f"{'Verified' if is_verified else 'Rejected'} document {document.document_type}",
            request=request
        )

        serializer = DocumentSerializer(document)
        return Response(serializer.data)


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
        leave = serializer.save()

        # Notify the class teacher (the section's designated approver) so the
        # pending leave gets reviewed promptly.
        try:
            from notification.models import Notification
            section = getattr(leave.student, 'current_section', None)
            class_teacher = getattr(section, 'class_teacher', None)
            if class_teacher and class_teacher.user_id:
                leave_days = (leave.to_date - leave.from_date).days + 1
                notification = Notification.objects.create(
                    title=f"New Leave Request: {leave.leave_type}",
                    message=(
                        f"{leave.student.user.get_full_name()} ({leave.student.student_id}) "
                        f"applied for {leave.leave_type} leave ({leave_days} day(s), "
                        f"{leave.from_date} to {leave.to_date}). Reason: {leave.reason or 'N/A'}."
                    ),
                    notification_type='leave',
                    priority='medium',
                    sent_by=self.request.user,
                    target_users=[class_teacher.user_id, leave.student.user_id],
                    sent_at=timezone.now(),
                )
                _send_email_for_notification(notification)
        except Exception:
            logger.exception("Student leave application notification failed for %s", leave.pk)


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

        # Notify the student that their leave was approved
        try:
            from notification.models import Notification
            if leave.student.user_id:
                notification = Notification.objects.create(
                    title=f"Leave Approved: {leave.leave_type}",
                    message=(
                        f"Your {leave.leave_type} leave ({leave.from_date} to {leave.to_date}) "
                        f"has been approved by {request.user.get_full_name()}."
                    ),
                    notification_type='leave',
                    priority='medium',
                    sent_by=request.user,
                    target_users=[leave.student.user_id],
                    sent_at=timezone.now(),
                )
                _send_email_for_notification(notification)
        except Exception:
            logger.exception("Student leave approval notification failed for %s", leave.pk)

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

        # Notify the student that their leave was rejected
        try:
            from notification.models import Notification
            if leave.student.user_id:
                notification = Notification.objects.create(
                    title=f"Leave Rejected: {leave.leave_type}",
                    message=(
                        f"Your {leave.leave_type} leave ({leave.from_date} to {leave.to_date}) "
                        f"was rejected."
                        + (f" Reason: {leave.rejection_reason}" if leave.rejection_reason else "")
                    ),
                    notification_type='leave',
                    priority='medium',
                    sent_by=request.user,
                    target_users=[leave.student.user_id],
                    sent_at=timezone.now(),
                )
                _send_email_for_notification(notification)
        except Exception:
            logger.exception("Student leave rejection notification failed for %s", leave.pk)

        return Response(StudentLeaveSerializer(leave).data)