from django.urls import path
from .views import (
    ExamTypeListCreateView, ExamTypeDetailView,
    ExamScheduleListCreateView, ExamScheduleDetailView, ExamScheduleStudentsView,
    ExamScheduleNotifyView,
    HallTicketGenerateView, HallTicketListView, HallTicketDownloadView,
    SeatingArrangementCreateView, SeatingArrangementListView,
    InvigilatorAssignmentListCreateView,
    MarksEntryListCreateView, MarksEntryBulkCreateView, MarksEntryBulkUpdateView,
    MarksEntryVerifyView, MarksEntryApproveView, MarksEntryRejectView,
    UnifiedMarksVerificationView
)

urlpatterns = [
    path('exam-types/', ExamTypeListCreateView.as_view(), name='exam-type-list-create'),
    path('exam-types/<int:pk>/', ExamTypeDetailView.as_view(), name='exam-type-detail'),
    path('exam-schedules/', ExamScheduleListCreateView.as_view(), name='exam-schedule-list-create'),
    path('exam-schedules/<int:pk>/', ExamScheduleDetailView.as_view(), name='exam-schedule-detail'),
    path('exam-schedules/<int:pk>/students/', ExamScheduleStudentsView.as_view(), name='exam-schedule-students'),
    path('exam-schedules/<int:pk>/notify/', ExamScheduleNotifyView.as_view(), name='exam-schedule-notify'),
    path('hall-tickets/generate/', HallTicketGenerateView.as_view(), name='hall-ticket-generate'),
    path('hall-tickets/', HallTicketListView.as_view(), name='hall-ticket-list'),
    path('hall-tickets/<int:pk>/', HallTicketDownloadView.as_view(), name='hall-ticket-detail'),
    path('seating-arrangements/', SeatingArrangementListView.as_view(), name='seating-arrangement-list'),
    path('seating-arrangements/create/', SeatingArrangementCreateView.as_view(), name='seating-arrangement-create'),
    path('invigilator-assignments/', InvigilatorAssignmentListCreateView.as_view(), name='invigilator-assignment-list-create'),
    path('marks-entries/', MarksEntryListCreateView.as_view(), name='marks-entry-list-create'),
    path('marks-entries/bulk-create/', MarksEntryBulkCreateView.as_view(), name='marks-entry-bulk-create'),
    path('marks-entries/bulk-update/', MarksEntryBulkUpdateView.as_view(), name='marks-entry-bulk-update'),
    path('marks-entries/verify/', MarksEntryVerifyView.as_view(), name='marks-entry-verify'),
    path('marks-entries/approve/', MarksEntryApproveView.as_view(), name='marks-entry-approve'),
    path('marks-entries/reject/', MarksEntryRejectView.as_view(), name='marks-entry-reject'),
    path('marks-verification/', UnifiedMarksVerificationView.as_view(), name='marks-verification'),
    # Debug endpoint
    path('debug/students-by-section/<int:section_id>/', HallTicketGenerateView.as_view(), name='debug-students-by-section'),
]
