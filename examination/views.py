from rest_framework import generics, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from config.pagination import CustomPageNumberPagination
from .models import ExamType, ExamSchedule, HallTicket, SeatingArrangement, InvigilatorAssignment, MarksEntry
from .serializers import (
    ExamTypeSerializer, ExamScheduleListSerializer, ExamScheduleDetailSerializer,
    ExamScheduleCreateUpdateSerializer, HallTicketSerializer, SeatingArrangementSerializer,
    InvigilatorAssignmentSerializer, MarksEntryListSerializer, MarksEntryCreateSerializer,
    MarksEntryBulkCreateSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal, IsSuperAdminOrHODOrAdminStaffOrPrincipal, IsSuperAdminOrHODOrPrincipal
from audit.utils import create_audit_log
from academic.models import CourseSubject, Section
from student.models import Student
import random

class ExamTypeListCreateView(generics.ListCreateAPIView):
    queryset = ExamType.objects.all()
    serializer_class = ExamTypeSerializer
    
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save()
        create_audit_log(user=self.request.user, action='CREATE', module='exam_type', description=f"Created exam type {serializer.data['code']}", request=self.request)

class ExamTypeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ExamType.objects.all()
    serializer_class = ExamTypeSerializer

    def get_permissions(self):
        if self.request.method in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

class ExamScheduleListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['exam_type', 'course_year', 'course_subject', 'section', 'academic_year', 'status']

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return ExamScheduleCreateUpdateSerializer
        return ExamScheduleListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = ExamSchedule.objects.all().select_related('exam_type', 'course_subject__subject', 'section', 'classroom')

        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            return queryset
        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(course_year__program__department=dept)
            return queryset.none()
        if user.role.name == 'faculty':
            return queryset.filter(course_subject__faculty_allocations__faculty=user).distinct()
        if user.role.name == 'student':
            student_profile = getattr(user, 'student_profile', None)
            if student_profile:
                return queryset.filter(section=student_profile.current_section, course_year=student_profile.current_section.course_year)
        return ExamSchedule.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role.name == 'hod':
            course_year = serializer.validated_data.get('course_year')
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if course_year.program.department != dept:
                raise permissions.exceptions.PermissionDenied("You can only schedule exams for your department.")
        elif user.role.name not in ['super_admin', 'admin_staff', 'principal']:
            raise permissions.exceptions.PermissionDenied("Access denied.")

        schedule = serializer.save(created_by=user)
        create_audit_log(user=user, action='CREATE', module='exam_schedule', description=f"Scheduled exam {schedule}", request=self.request)

class ExamScheduleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ExamSchedule.objects.all().select_related(
        'exam_type',
        'course_subject__subject',
        'section',
        'classroom',
        'course_year__program__department',
        'academic_year'
    )

    def get_permissions(self):
        if self.request.method in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHODOrPrincipal()]
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return ExamScheduleCreateUpdateSerializer
        return ExamScheduleDetailSerializer

    def update(self, request, *args, **kwargs):
        user = request.user
        instance = self.get_object()
        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if instance.course_year.program.department != dept:
                return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

class HallTicketGenerateView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    @transaction.atomic
    def post(self, request):
        schedule_id = request.data.get('exam_schedule') or request.data.get('exam_schedule_id')

        if not schedule_id:
            return Response(
                {
                    "error": "exam_schedule or exam_schedule_id is required"
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        schedule = get_object_or_404(
            ExamSchedule,
            id=schedule_id
        )

        if schedule.section:
            students = Student.objects.filter(current_section=schedule.section)
        else:
            students = Student.objects.filter(current_section__course_year=schedule.course_year)

        if not students.exists():
            return Response(
                {"error": "No students found for this exam schedule. Please check the section and course year."},
                status=status.HTTP_400_BAD_REQUEST
            )

        count = 0
        existing_count = 0
        error_count = 0
        seat_counter = 1

        students = students.order_by('student_id')

        for student in students:
            try:
                ht_number = f"HT-{schedule.academic_year.start_date.year}-{schedule.id}-{student.id}"
                seat_number = f"Seat-{seat_counter:03d}"

                ticket, created = HallTicket.objects.get_or_create(
                    student=student,
                    exam_schedule=schedule,
                    defaults={
                        'hall_ticket_number': ht_number,
                        'classroom': schedule.classroom,
                        'seat_number': seat_number
                    }
                )
                if created:
                    count += 1
                    if not ticket.seat_number:
                        ticket.seat_number = seat_number
                        ticket.save()
                else:
                    existing_count += 1

                SeatingArrangement.objects.update_or_create(
                    exam_schedule=schedule,
                    student=student,
                    defaults={
                        'hall_ticket': ticket,
                        'classroom': schedule.classroom,
                        'seat_number': ticket.seat_number or seat_number
                    }
                )
            except Exception as e:
                error_count += 1
                print(f"Error creating hall ticket for student {student.id}: {e}")
            seat_counter += 1

        create_audit_log(user=request.user, action='CREATE', module='hall_ticket', description=f"Generated {count} hall tickets for {schedule}", request=request)

        message = f"Successfully generated {count} hall tickets."
        if existing_count > 0:
            message += f" {existing_count} tickets already existed."
        if error_count > 0:
            message += f" {error_count} tickets failed to create."

        return Response({"message": message, "created": count, "existing": existing_count, "errors": error_count})

class HallTicketListView(generics.ListAPIView):
    serializer_class = HallTicketSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'exam_schedule', 'hall_ticket_number']
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'student':
            return HallTicket.objects.filter(student__user=user)
        return HallTicket.objects.all()

class HallTicketDownloadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        ticket = get_object_or_404(HallTicket, pk=pk)
        if request.user.role.name == 'student' and ticket.student.user != request.user:
             return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
             
        serializer = HallTicketSerializer(ticket)
        return Response(serializer.data)

class SeatingArrangementCreateView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    @transaction.atomic
    def post(self, request):
        schedule_id = request.data.get('exam_schedule') or request.data.get('exam_schedule_id')
        arrangements = request.data.get('arrangements', [])
        
        schedule = get_object_or_404(ExamSchedule, id=schedule_id)
        
        created_count = 0
        for arr in arrangements:
            student = get_object_or_404(Student, student_id=arr['student_id'])
            seating, _ = SeatingArrangement.objects.update_or_create(
                exam_schedule=schedule,
                student=student,
                defaults={
                    'classroom_id': arr['classroom_id'],
                    'seat_number': arr['seat_number']
                }
            )
            if seating.hall_ticket:
                seating.hall_ticket.seat_number = seating.seat_number
                seating.hall_ticket.classroom_id = arr.get('classroom_id')
                seating.hall_ticket.save()
            created_count += 1
            
        create_audit_log(user=request.user, action='CREATE', module='seating_arrangement', description=f"Created {created_count} seating arrangements", request=request)
        return Response({"message": f"Created {created_count} arrangements."})

class SeatingArrangementListView(generics.ListAPIView):
    serializer_class = SeatingArrangementSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['exam_schedule', 'classroom']
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'student':
            return SeatingArrangement.objects.filter(student__user=user)
        return SeatingArrangement.objects.select_related(
            'student__user', 'classroom', 'exam_schedule__exam_type',
            'exam_schedule__course_subject__subject', 'exam_schedule__section'
        ).all()

    def paginate_queryset(self, queryset):
        if self.paginator is None:
            self.paginator = CustomPageNumberPagination()
        self.paginator.page_size = 100
        return super().paginate_queryset(queryset)

class InvigilatorAssignmentListCreateView(generics.ListCreateAPIView):
    queryset = InvigilatorAssignment.objects.all()
    serializer_class = InvigilatorAssignmentSerializer
    
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsHOD() | IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

class MarksEntryListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['exam_schedule', 'student', 'status']

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsFaculty() | IsSuperAdmin()]
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return MarksEntryCreateSerializer
        return MarksEntryListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = MarksEntry.objects.all().select_related('student__user', 'exam_schedule__exam_type')

        if user.role.name == 'student':
            return queryset.filter(student__user=user, status='approved')
        if user.role.name == 'faculty':
            return queryset.filter(exam_schedule__course_subject__faculty_allocations__faculty=user).distinct()
        if user.role.name == 'hod':
            return queryset.filter(exam_schedule__course_year__program__department__hod=user)
        return queryset

class MarksEntryBulkCreateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin]

    def post(self, request):
        serializer = MarksEntryBulkCreateSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        entries = serializer.save()
        create_audit_log(user=request.user, action='CREATE', module='marks_entry', description=f"Bulk created {len(entries)} marks", request=request)
        return Response({"message": f"Successfully created {len(entries)} marks entries."})

class MarksEntryBulkUpdateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin]

    def put(self, request):
        return self.post(request)

class MarksEntryVerifyView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin]

    def post(self, request):
        entry_ids = request.data.get('marks_entry_ids', [])
        schedule_id = request.data.get('exam_schedule_id')
        
        if schedule_id:
            entries = MarksEntry.objects.filter(exam_schedule_id=schedule_id, status='entered')
        else:
            entries = MarksEntry.objects.filter(id__in=entry_ids, status='entered')
            
        count = entries.update(status='verified', verified_by=request.user, verified_at=timezone.now())
        create_audit_log(user=request.user, action='UPDATE', module='marks_entry', description=f"Verified {count} marks entries", request=request)
        return Response({"message": f"Verified {count} entries."})

class MarksEntryApproveView(APIView):
    permission_classes = [IsSuperAdmin | IsPrincipal]

    def post(self, request):
        entry_ids = request.data.get('marks_entry_ids', [])
        schedule_id = request.data.get('exam_schedule_id')
        
        if schedule_id:
            entries = MarksEntry.objects.filter(exam_schedule_id=schedule_id, status='verified')
        else:
            entries = MarksEntry.objects.filter(id__in=entry_ids, status='verified')
            
        count = entries.update(status='approved', approved_by=request.user, approved_at=timezone.now())
        create_audit_log(user=request.user, action='UPDATE', module='marks_entry', description=f"Approved {count} marks entries", request=request)
        return Response({"message": f"Approved {count} entries."})

class MarksEntryRejectView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin]

    def post(self, request):
        entry_ids = request.data.get('marks_entry_ids', [])
        remarks = request.data.get('remarks', '')
        entries = MarksEntry.objects.filter(id__in=entry_ids)
        count = entries.update(status='rejected', remarks=remarks)
        return Response({"message": f"Rejected {count} entries."})

from django.db.models import Q
from assignment.models import Assignment, AssignmentSubmission

class UnifiedMarksVerificationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role.name not in ['hod', 'super_admin', 'admin_staff', 'principal']:
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

        dept = None
        if user.role.name == 'hod':
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if not dept:
                from academic.models import Department
                dept = Department.objects.filter(hod=user, is_active=True).first()

        exam_marks_queryset = MarksEntry.objects.all().select_related(
            'student__user', 'exam_schedule__exam_type', 'exam_schedule__course_subject__subject'
        )

        if dept:
            exam_marks_queryset = exam_marks_queryset.filter(
                exam_schedule__course_year__program__department=dept
            )

        assignment_marks_queryset = AssignmentSubmission.objects.filter(
            status='evaluated'
        ).select_related(
            'assignment__course_subject__subject',
            'assignment__course_subject__course_year__program__department',
            'student__user'
        )

        if dept:
            assignment_marks_queryset = assignment_marks_queryset.filter(
                assignment__course_subject__course_year__program__department=dept
            )

        exam_marks = []
        for entry in exam_marks_queryset:
            exam_marks.append({
                'id': entry.id,
                'type': 'exam',
                'student_id': entry.student.student_id,
                'student_name': entry.student.user.full_name,
                'subject_code': entry.exam_schedule.course_subject.subject.code,
                'subject_name': entry.exam_schedule.course_subject.subject.name,
                'exam_type': entry.exam_schedule.exam_type.name,
                'marks_obtained': float(entry.marks_obtained),
                'max_marks': entry.exam_schedule.exam_type.max_marks,
                'is_absent': entry.is_absent,
                'status': entry.status,
                'entered_by': getattr(entry.entered_by, 'full_name', 'System') if entry.entered_by else 'System',
                'verified_by': getattr(entry.verified_by, 'full_name', None) if entry.verified_by else None,
                'approved_by': getattr(entry.approved_by, 'full_name', None) if entry.approved_by else None,
                'entered_at': entry.entered_at.isoformat() if entry.entered_at else None,
                'verified_at': entry.verified_at.isoformat() if entry.verified_at else None,
                'approved_at': entry.approved_at.isoformat() if entry.approved_at else None,
                'remarks': entry.remarks
            })

        assignment_marks = []
        for submission in assignment_marks_queryset:
            assignment_marks.append({
                'id': submission.id,
                'type': 'assignment',
                'student_id': submission.student.student_id,
                'student_name': submission.student.user.full_name,
                'subject_code': submission.assignment.course_subject.subject.code,
                'subject_name': submission.assignment.course_subject.subject.name,
                'assignment_title': submission.assignment.title,
                'assignment_type': submission.assignment.assignment_type,
                'marks_obtained': float(submission.marks) if submission.marks else 0,
                'max_marks': submission.assignment.max_marks,
                'status': 'approved' if submission.is_approved else 'evaluated',
                'entered_by': getattr(submission.evaluated_by, 'full_name', 'System') if submission.evaluated_by else 'System',
                'evaluated_by': getattr(submission.evaluated_by, 'full_name', None) if submission.evaluated_by else None,
                'evaluated_at': submission.evaluated_at.isoformat() if submission.evaluated_at else None,
                'feedback': submission.feedback,
                'is_approved': submission.is_approved
            })

        return Response({
            'exam_marks': exam_marks,
            'assignment_marks': assignment_marks,
            'total': len(exam_marks) + len(assignment_marks)
        })
