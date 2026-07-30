from django.urls import path
from .views import (
    PlatformAdminDashboardView, SuperAdminDashboardView, PrincipalDashboardView, HODDashboardView,
    FacultyDashboardView, StudentDashboardView, AdminDashboardView,
    AccountantDashboardView, HRDashboardView,
    StudentStatisticsReportView, AttendanceReportView, ResultAnalysisReportView,
    HODMarksVerificationView, HODLeaveApprovalView, HODDepartmentStatsView,
    EnrollmentByProgramReportView, EnrollmentBySemesterReportView
)

urlpatterns = [
    path('dashboard/platform-admin/', PlatformAdminDashboardView.as_view(), name='platform-admin-dashboard'),
    path('dashboard/super-admin/', SuperAdminDashboardView.as_view(), name='super-admin-dashboard'),
    path('dashboard/principal/', PrincipalDashboardView.as_view(), name='principal-dashboard'),
    path('dashboard/hod/', HODDashboardView.as_view(), name='hod-dashboard'),
    path('dashboard/faculty/', FacultyDashboardView.as_view(), name='faculty-dashboard'),
    path('dashboard/student/', StudentDashboardView.as_view(), name='student-dashboard'),
    path('dashboard/admin/', AdminDashboardView.as_view(), name='admin-dashboard'),
    path('dashboard/accountant/', AccountantDashboardView.as_view(), name='accountant-dashboard'),
    path('dashboard/hr/', HRDashboardView.as_view(), name='hr-dashboard'),
    path('student-statistics/', StudentStatisticsReportView.as_view(), name='student-statistics-report'),
    path('attendance/', AttendanceReportView.as_view(), name='attendance-report'),
    path('result-analysis/', ResultAnalysisReportView.as_view(), name='result-analysis-report'),
    # HOD-specific views
    path('hod/marks-verification/', HODMarksVerificationView.as_view(), name='hod-marks-verification'),
    path('hod/leave-approval/', HODLeaveApprovalView.as_view(), name='hod-leave-approval'),
    path('hod/department-stats/', HODDepartmentStatsView.as_view(), name='hod-department-stats'),
    # Enrollment status endpoints
    path('enrollment/by-program/', EnrollmentByProgramReportView.as_view(), name='enrollment-by-program'),
    path('enrollment/by-semester/', EnrollmentBySemesterReportView.as_view(), name='enrollment-by-semester'),
]
