from rest_framework import generics, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Count, Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from .models import Assignment, AssignmentSubmission
from .serializers import (
    AssignmentListSerializer, AssignmentDetailSerializer, AssignmentCreateUpdateSerializer,
    AssignmentSubmissionListSerializer, AssignmentSubmissionCreateSerializer,
    AssignmentSubmissionEvaluateSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal
from audit.utils import create_audit_log
from academic.models import CourseSubject
from student.models import Student

class AssignmentListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['course_subject', 'section', 'faculty', 'status', 'assignment_type', 'academic_year']
    search_fields = ['title', 'description']

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return AssignmentCreateUpdateSerializer
        return AssignmentListSerializer

    def get_queryset(self):
        user = self.request.user
        queryset = Assignment.objects.all().annotate(
            total_submissions=Count('submissions', filter=Q(submissions__status__in=['submitted', 'late', 'evaluated']))
        ).select_related('course_subject__subject', 'section', 'faculty', 'academic_year')

        if user.role.name in ['super_admin', 'admin_staff']:
            return queryset
        if user.role.name == 'faculty':
            return queryset.filter(faculty=user)
        if user.role.name == 'principal':
            return queryset  # can view all
        if user.role.name == 'hod':
            # Get HOD's department - prefer employee_profile.department over headed_department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if not dept:
                # Try to find department where this user is set as HOD
                from academic.models import Department
                dept = Department.objects.filter(hod=user, is_active=True).first()
            if dept:
                return queryset.filter(course_subject__course_year__program__department=dept)
            return queryset.none()
        if user.role.name == 'student':
            student_profile = getattr(user, 'student_profile', None)
            if student_profile:
                # Filter by student's current year (course_year) to ensure they only see assignments for their year
                student_year = getattr(student_profile, 'current_year', None)
                if student_year:
                    return queryset.filter(
                        course_subject__course_year=student_year,
                        is_published=True
                    )
                # Fallback to section filter if current_year is not set
                return queryset.filter(
                    section__in=[student_profile.current_section, None],
                    is_published=True
                )
        return Assignment.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        faculty = serializer.validated_data.get('faculty')
        if user.role.name in ['faculty', 'super_admin']:
            assignment = serializer.save(faculty=faculty or user)
        else:
            assignment = serializer.save(faculty=faculty)
        create_audit_log(
            user=user,
            action='CREATE',
            module='assignment',
            description=f"Created assignment {assignment.title}",
            request=self.request,
            new_value=serializer.data
        )

class AssignmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Assignment.objects.all()

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return AssignmentCreateUpdateSerializer
        return AssignmentDetailSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        if user.role.name in ['super_admin', 'admin_staff', 'principal']:
            return obj
        if user.role.name == 'faculty' and obj.faculty == user:
            return obj
        if user.role.name == 'hod':
            # Check if HOD is authorized for this assignment's department
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept and obj.course_subject.course_year.program.department == dept:
                return obj
            self.permission_denied(self.request)
        if user.role.name == 'student':
            student_profile = user.student_profile
            if obj.is_published and (obj.section == student_profile.current_section or obj.section is None):
                return obj
        self.permission_denied(self.request)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if request.user.role.name not in ['faculty', 'super_admin']:
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
        if instance.status in ['closed', 'evaluated'] and request.user.role.name != 'super_admin':
            return Response({"error": "Cannot update closed or evaluated assignment"}, ...)
        return super().update(request, *args, **kwargs)

    def delete(self, request, *args, **kwargs):
        instance = self.get_object()
        if request.user.role.name not in ['faculty', 'super_admin']:
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
        if instance.status != 'draft' and request.user.role.name != 'super_admin':
            return Response({"error": "Only draft assignments can be deleted"}, ...)
        return super().delete(request, *args, **kwargs)

class AssignmentPublishView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin]

    def post(self, request, pk):
        assignment = get_object_or_404(Assignment, pk=pk)
        admin_roles = ['super_admin', 'admin_staff', 'principal', 'hr_manager', 'accountant']
        if assignment.faculty != request.user and request.user.role.name not in admin_roles:
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
        
        assignment.is_published = True
        assignment.status = 'published'
        assignment.save()
        
        create_audit_log(user=request.user, action='UPDATE', module='assignment', description=f"Published assignment {pk}", request=request)
        return Response({"message": "Assignment published successfully"})

class AssignmentSubmissionListCreateView(generics.ListCreateAPIView):
    def get_serializer_class(self):
        if self.request.method == 'POST':
            return AssignmentSubmissionCreateSerializer
        return AssignmentSubmissionListSerializer

    def get_queryset(self):
        user = self.request.user
        assignment_id = self.request.query_params.get('assignment')
        student_id = self.request.query_params.get('student')

        # If neither parameter is provided, return empty
        if not assignment_id and not student_id:
            return AssignmentSubmission.objects.none()

        queryset = AssignmentSubmission.objects.select_related(
            'assignment__course_subject__subject',
            'assignment__section',
            'student__user'
        )

        # Filter by assignment if provided
        if assignment_id:
            assignment = get_object_or_404(Assignment, id=assignment_id)
            queryset = queryset.filter(assignment=assignment)

            # Apply role-based permissions for assignment-specific queries
            if user.role.name in ['super_admin', 'admin_staff', 'hod', 'principal']:
                return queryset
            if user.role.name == 'faculty':
                if assignment.faculty == user:
                    return queryset
            if user.role.name == 'student':
                return queryset.filter(student__user=user)
            return AssignmentSubmission.objects.none()

        # Filter by student if provided (for students viewing their submissions)
        if student_id:
            # Only allow students to view their own submissions
            if user.role.name == 'student':
                return queryset.filter(student__user=user)
            # Admin/faculty can view any student's submissions
            if user.role.name in ['super_admin', 'admin_staff', 'hod', 'principal', 'faculty']:
                return queryset.filter(student_id=student_id)
            return AssignmentSubmission.objects.none()

    def perform_create(self, serializer):
        submission = serializer.save()
        create_audit_log(user=self.request.user, action='CREATE', module='assignment_submission', description=f"Submitted assignment {submission.assignment_id}", request=self.request)

class AssignmentSubmissionDetailView(generics.RetrieveAPIView):
    queryset = AssignmentSubmission.objects.all()
    serializer_class = AssignmentSubmissionListSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        if user.role.name in ['super_admin', 'admin_staff', 'hod', 'principal']:
            return obj
        if user.role.name == 'faculty' and obj.assignment.faculty == user:
            return obj
        if user.role.name == 'student' and obj.student.user == user:
            return obj
        self.permission_denied(self.request)

class AssignmentEvaluateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin]

    def post(self, request, pk):
        submission = get_object_or_404(AssignmentSubmission, pk=pk)
        if submission.assignment.faculty != request.user and request.user.role.name != 'super_admin':
            return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)
            
        serializer = AssignmentSubmissionEvaluateSerializer(submission, data=request.data, partial=True, context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission', description=f"Evaluated submission {pk}", request=request)
        return Response(serializer.data)

class AssignmentBulkEvaluateView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin]

    def post(self, request):
        evaluations = request.data.get('evaluations', [])
        if not evaluations:
            return Response({"error": "evaluations list is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        results = []
        for eval_data in evaluations:
            submission_id = eval_data.get('submission_id')
            submission = get_object_or_404(AssignmentSubmission, pk=submission_id)
            if submission.assignment.faculty != request.user and request.user.role.name != 'super_admin':
                continue
                
            serializer = AssignmentSubmissionEvaluateSerializer(submission, data=eval_data, partial=True, context={'request': request})
            if serializer.is_valid():
                serializer.save()
                results.append(serializer.data)
        
        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission', description=f"Bulk evaluated {len(results)} submissions", request=request)
        return Response(results)

class StudentAssignmentView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # Only students can access this endpoint
        if request.user.role.name != 'student':
            return Response({"error": "Only students can access this endpoint"}, status=status.HTTP_403_FORBIDDEN)
        
        student = request.user.student_profile
        status_filter = request.query_params.get('status')

        # Filter by student's current year (course_year) to ensure they only see assignments for their year
        student_year = getattr(student, 'current_year', None)
        if student_year:
            assignments = Assignment.objects.filter(
                course_subject__course_year=student_year,
                is_published=True
            )
        else:
            # Fallback to section filter if current_year is not set
            assignments = Assignment.objects.filter(
                section__in=[student.current_section, None],
                is_published=True
            )
        
        data = []
        for assignment in assignments:
            submission = AssignmentSubmission.objects.filter(assignment=assignment, student=student).first()
            sub_status = submission.status if submission else 'not_submitted'
            
            if status_filter and sub_status != status_filter:
                continue
                
            data.append({
                "id": assignment.id,
                "title": assignment.title,
                "description": assignment.description,
                "subject_code": assignment.course_subject.subject.code,
                "subject_name": assignment.course_subject.subject.name,
                "section_name": assignment.section.name if assignment.section else None,
                "assignment_type": assignment.assignment_type,
                "due_date": assignment.due_date,
                "max_marks": assignment.max_marks,
                "submission_status": sub_status,
                "marks_obtained": submission.marks if submission else None,
                "feedback": submission.feedback if submission else ""
            })

        return Response(data)

class AssignmentSubmissionApproveView(APIView):
    """
    Approve an evaluated assignment submission (for HOD/Principal verification)
    """
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    def post(self, request, pk):
        submission = get_object_or_404(AssignmentSubmission, pk=pk)

        if submission.status != 'evaluated':
            return Response({"error": "Only evaluated submissions can be approved"}, status=status.HTTP_400_BAD_REQUEST)

        submission.is_approved = True
        submission.approved_by = request.user
        submission.approved_at = timezone.now()
        submission.save()

        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission', description=f"Approved submission {pk}", request=request)
        return Response({"message": "Submission approved successfully"})

class AssignmentSubmissionRejectView(APIView):
    """
    Reject an evaluated assignment submission (for HOD/Principal verification)
    """
    permission_classes = [IsHOD | IsSuperAdmin | IsPrincipal]

    def post(self, request, pk):
        submission = get_object_or_404(AssignmentSubmission, pk=pk)
        rejection_reason = request.data.get('rejection_reason', '')

        submission.is_approved = False
        submission.rejection_reason = rejection_reason
        submission.approved_by = request.user
        submission.approved_at = timezone.now()
        submission.save()

        create_audit_log(user=request.user, action='UPDATE', module='assignment_submission', description=f"Rejected submission {pk}", request=request)
        return Response({"message": "Submission rejected successfully"})
