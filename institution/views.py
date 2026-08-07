import secrets
import string
from django.db.models import Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView as DRFAPIView
from .models import Institution
from .serializers import InstitutionSerializer


def _generate_password(length=12):
    chars = string.ascii_letters + string.digits + "!@#$%"
    return ''.join(secrets.choice(chars) for _ in range(length))


class InstitutionListCreateView(generics.ListCreateAPIView):
    queryset = Institution.objects.all()
    serializer_class = InstitutionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Institution.objects.all()
        if not (hasattr(user, 'role') and user.role and user.role.name == 'platform_admin'):
            qs = qs.filter(id=getattr(user, 'institution_id', None))
        search = self.request.query_params.get('search', '')
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(short_name__icontains=search))
        return qs

    def perform_create(self, serializer):
        institution = serializer.save()

        from accounts.models import CustomUser, Role
        role = Role.objects.filter(name='super_admin').first()
        if not role:
            role = Role.objects.create(
                name='super_admin',
                display_name='Super Admin',
                hierarchy_level=99
            )

        password = _generate_password()
        username = 'admin_' + institution.short_name.lower().replace(' ', '_')

        CustomUser.objects.create_user(
            email=institution.email,
            username=username,
            first_name='Admin',
            last_name=institution.name,
            role=role,
            password=password,
            institution=institution,
        )

        # Attach credentials to the response so the frontend can display them
        self._admin_credentials = {
            'email': institution.email,
            'username': username,
            'password': password,
        }

    def create(self, request, *args, **kwargs):
        self._admin_credentials = None
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        data = serializer.data
        if self._admin_credentials:
            data['admin_credentials'] = self._admin_credentials
        return Response(data, status=status.HTTP_201_CREATED, headers=headers)


class InstitutionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Institution.objects.all()
    serializer_class = InstitutionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, 'role') and user.role and user.role.name == 'platform_admin':
            return Institution.objects.all()
        return Institution.objects.filter(id=getattr(user, 'institution_id', None))

    def destroy(self, request, *args, **kwargs):
        institution = self.get_object()
        # Check if permanent delete is requested
        permanent = request.query_params.get('permanent', 'false').lower() == 'true'

        if permanent:
            # Only platform admin can permanently delete
            if not (hasattr(request.user, 'role') and request.user.role and request.user.role.name == 'platform_admin'):
                return Response({'error': 'Only platform admin can permanently delete institutions'},
                              status=status.HTTP_403_FORBIDDEN)

            # Cascade delete all related records
            try:
                # Delete in order to avoid foreign key violations
                # Start with most dependent records
                from accounts.models import CustomUser
                from academic.models import AcademicYear, Department, Program, SubjectMaster, CourseYear, Section, CourseSubject, FacultySubjectAllocation, StudyMaterial
                from examination.models import ExamType, ExamSchedule, HallTicket, SeatingArrangement, MarksEntry, InvigilatorAssignment
                from fees.models import FeeComponent, FeeStructure, FeeAssignment, FeePayment
                from hr.models import Designation, LeaveType, SalaryStructure, Employee, LeaveApplication, LeaveBalance, Payroll, Recruitment
                from admissions.models import AdmissionCycle, AdmissionApplication
                from student.models import Student, Document, StudentAcademicRecord, StudentSubjectRegistration, StudentLeave, ParentInfo
                from attendance.models import Attendance, AttendanceRecord, FacultyDailyAttendance
                from assignment.models import Assignment, AssignmentSubmission
                from result.models import Result, GradeCard, StudentPromotion
                from enrollment.models import EnrollmentSession, CourseEnrollment
                from timetable.models import TimetableEntry

                # Get all departments, programs, and academic years for this institution
                departments = Department.objects.filter(institution=institution)
                programs = Program.objects.filter(institution=institution)
                academic_years = AcademicYear.objects.filter(institution=institution)
                course_years = CourseYear.objects.filter(program__in=programs)
                sections = Section.objects.filter(course_year__in=course_years)

                # Delete most dependent records first
                # Results and examination
                exam_schedules = ExamSchedule.objects.filter(institution=institution)
                HallTicket.objects.filter(exam_schedule__in=exam_schedules).delete()
                SeatingArrangement.objects.filter(exam_schedule__in=exam_schedules).delete()
                MarksEntry.objects.filter(exam_schedule__in=exam_schedules).delete()
                InvigilatorAssignment.objects.filter(exam_schedule__in=exam_schedules).delete()
                Result.objects.filter(exam_schedule__in=exam_schedules).delete()
                GradeCard.objects.filter(student__institution=institution).delete()
                StudentPromotion.objects.filter(student__institution=institution).delete()

                # Attendance
                AttendanceRecord.objects.filter(attendance__institution=institution).delete()
                FacultyDailyAttendance.objects.filter(institution=institution).delete()
                Attendance.objects.filter(institution=institution).delete()

                # Assignments
                AssignmentSubmission.objects.filter(student__institution=institution).delete()
                AssignmentSubmission.objects.filter(assignment__institution=institution).delete()
                Assignment.objects.filter(institution=institution).delete()

                # Timetable
                TimetableEntry.objects.filter(institution=institution).delete()

                # Faculty allocations and study materials
                StudyMaterial.objects.filter(institution=institution).delete()
                FacultySubjectAllocation.objects.filter(institution=institution).delete()

                # Course subjects, sections, course years
                ExamSchedule.objects.filter(course_subject__course_year__program__in=programs).delete()
                CourseSubject.objects.filter(course_year__program__in=programs).delete()
                Section.objects.filter(course_year__program__in=programs).delete()
                # Delete StudentAcademicRecord before CourseYear
                from student.models import StudentAcademicRecord
                course_years = CourseYear.objects.filter(program__in=programs)
                StudentAcademicRecord.objects.filter(course_year__in=course_years).delete()
                CourseYear.objects.filter(program__in=programs).delete()

                # Students and all student-related records
                AssignmentSubmission.objects.filter(student__institution=institution).delete()
                AttendanceRecord.objects.filter(student__institution=institution).delete()
                FeePayment.objects.filter(student__institution=institution).delete()
                FeeAssignment.objects.filter(student__institution=institution).delete()
                StudentLeave.objects.filter(student__institution=institution).delete()
                StudentSubjectRegistration.objects.filter(student__institution=institution).delete()
                StudentAcademicRecord.objects.filter(student__institution=institution).delete()
                Document.objects.filter(student__institution=institution).delete()
                CourseEnrollment.objects.filter(student__institution=institution).delete()
                Student.objects.filter(institution=institution).delete()
                ParentInfo.objects.filter(institution=institution).delete()

                # Admissions - delete before programs since they reference programs
                AdmissionApplication.objects.filter(program_preference_1__institution=institution).delete()
                AdmissionApplication.objects.filter(program_preference_2__institution=institution).delete()
                AdmissionApplication.objects.filter(admission_cycle__institution=institution).delete()
                AdmissionCycle.objects.filter(institution=institution).delete()

                # Fees
                FeePayment.objects.filter(fee_assignment__institution=institution).delete()
                FeeAssignment.objects.filter(institution=institution).delete()
                FeeStructure.objects.filter(institution=institution).delete()
                FeeComponent.objects.filter(institution=institution).delete()

                # HR
                LeaveBalance.objects.filter(employee__institution=institution).delete()
                LeaveApplication.objects.filter(employee__institution=institution).delete()
                Payroll.objects.filter(employee__institution=institution).delete()
                Employee.objects.filter(institution=institution).delete()
                SalaryStructure.objects.filter(institution=institution).delete()
                LeaveType.objects.filter(institution=institution).delete()
                # Delete Recruitment before Designation (Recruitment references Designation)
                Recruitment.objects.filter(institution=institution).delete()
                Designation.objects.filter(institution=institution).delete()

                # Users
                CustomUser.objects.filter(institution=institution).delete()

                # Academic records
                SubjectMaster.objects.filter(institution=institution).delete()
                Program.objects.filter(institution=institution).delete()
                Department.objects.filter(institution=institution).delete()
                AcademicYear.objects.filter(institution=institution).delete()

                # Examination records
                ExamSchedule.objects.filter(institution=institution).delete()
                ExamType.objects.filter(institution=institution).delete()

                # Enrollment sessions
                EnrollmentSession.objects.filter(institution=institution).delete()

                # Finally delete the institution
                self.perform_destroy(institution)
                return Response({'message': 'Institution permanently deleted successfully'}, status=status.HTTP_200_OK)

            except Exception as e:
                return Response({'error': f'Failed to delete institution: {str(e)}'},
                              status=status.HTTP_400_BAD_REQUEST)
        else:
            # Soft delete: deactivate instead of hard delete
            institution.is_active = False
            institution.save()
            return Response({'message': 'Institution deactivated successfully'}, status=status.HTTP_200_OK)


class ResetAdminPasswordView(DRFAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role.name != 'platform_admin':
            return Response({'error': 'Only platform admin can reset admin passwords'}, status=status.HTTP_403_FORBIDDEN)

        from accounts.models import CustomUser
        try:
            institution = Institution.objects.get(pk=pk)
        except Institution.DoesNotExist:
            return Response({'error': 'Institution not found'}, status=status.HTTP_404_NOT_FOUND)

        admin = CustomUser.objects.filter(role__name='super_admin', institution=institution).first()
        if not admin:
            return Response({'error': 'No super admin found for this institution'}, status=status.HTTP_404_NOT_FOUND)

        password = _generate_password()
        admin.set_password(password)
        admin.save()

        return Response({
            'email': admin.email,
            'username': admin.username,
            'password': password,
        })
