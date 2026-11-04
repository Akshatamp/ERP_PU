from django.urls import path
from .views import (
    AttendanceListCreateView, AttendanceDetailView, AttendanceSubmitView,
    AttendanceApproveView, AttendanceByDateView, StudentAttendanceSummaryView,
    AttendanceDefaulterListView, AttendanceDefaulterNotifyView,
    AttendanceNotifyAbsentView, MonthWiseAttendanceView, AllStudentsAttendanceSummaryView,
    FacultyAttendanceSummaryView, FacultyMarkDailyAttendanceView, FacultyDailyAttendanceListView,
    DailyAttendanceSummaryView, MonthlyAttendanceReportView, MonthlyAttendanceNotifyView,
    FacultyDailyAttendanceSummaryView,
    FacultyMonthlyAttendanceReportView
)

urlpatterns = [
    path('', AttendanceListCreateView.as_view(), name='attendance-list-create'),
    path('<int:pk>/', AttendanceDetailView.as_view(), name='attendance-detail'),
    path('<int:pk>/submit/', AttendanceSubmitView.as_view(), name='attendance-submit'),
    path('<int:pk>/approve/', AttendanceApproveView.as_view(), name='attendance-approve'),
    path('<int:pk>/notify-absent/', AttendanceNotifyAbsentView.as_view(), name='attendance-notify-absent'),
    path('by-date/', AttendanceByDateView.as_view(), name='attendance-by-date'),
    path('student-summary/', StudentAttendanceSummaryView.as_view(), name='student-attendance-summary'),
    path('all-students-summary/', AllStudentsAttendanceSummaryView.as_view(), name='all-students-attendance-summary'),
    path('defaulter-list/', AttendanceDefaulterListView.as_view(), name='attendance-defaulter-list'),
    path('defaulter-notify/', AttendanceDefaulterNotifyView.as_view(), name='attendance-defaulter-notify'),
    path('month-wise/', MonthWiseAttendanceView.as_view(), name='attendance-month-wise'),
    path('faculty-summary/', FacultyAttendanceSummaryView.as_view(), name='faculty-attendance-summary'),
    path('faculty/daily-mark/', FacultyMarkDailyAttendanceView.as_view(), name='faculty-daily-attendance'),
    path('faculty/daily-attendance/', FacultyDailyAttendanceListView.as_view(), name='faculty-daily-attendance-list'),
    path('faculty-daily-summary/', FacultyDailyAttendanceSummaryView.as_view(), name='faculty-daily-attendance-summary'),
    path('faculty-monthly-report/', FacultyMonthlyAttendanceReportView.as_view(), name='faculty-monthly-attendance-report'),
    path('daily-summary/', DailyAttendanceSummaryView.as_view(), name='daily-attendance-summary'),
    path('monthly-report/', MonthlyAttendanceReportView.as_view(), name='monthly-attendance-report'),
    path('monthly-report/notify/', MonthlyAttendanceNotifyView.as_view(), name='monthly-attendance-notify'),
]
