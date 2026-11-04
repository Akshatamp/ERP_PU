from django.urls import path
from .views import (
    StudentListCreateView, StudentDetailView, StudentWelcomeWhatsAppView, StudentBulkWelcomeWhatsAppView,
    StudentAcademicRecordListCreateView, StudentAcademicRecordDetailView,
    StudentSubjectRegistrationListView, StudentSubjectRegistrationDetailView,
    MySubjectsListView, CarryForwardSubjectsView,
    DocumentListCreateView, DocumentDetailView, DocumentDownloadView, DocumentReviewView,
    StudentLeaveListCreateView, StudentLeaveDetailView,
    StudentLeavePendingListView, StudentLeaveApproveView, StudentLeaveRejectView
)
from .imports import StudentImportView

urlpatterns = [
    path('students/', StudentListCreateView.as_view(), name='student-list-create'),
    path('students/import/template/', StudentImportView.as_view(), name='student-import-template'),
    path('students/import/', StudentImportView.as_view(), name='student-import'),
    path('students/<int:pk>/', StudentDetailView.as_view(), name='student-detail'),
    path('students/<int:pk>/send-welcome-whatsapp/', StudentWelcomeWhatsAppView.as_view(), name='student-send-welcome-whatsapp'),
    path('students/send-bulk-welcome-whatsapp/', StudentBulkWelcomeWhatsAppView.as_view(), name='student-send-bulk-welcome-whatsapp'),
    # path('students/<int:student_id>/cancel-admission/', StudentAdmissionCancelView.as_view(), name='student-cancel-admission'),  # TODO: Implement view
    # path('students/<int:student_id>/refund-eligibility/', StudentRefundEligibilityView.as_view(), name='student-refund-eligibility'),  # TODO: Implement view
    path('student-academic-records/', StudentAcademicRecordListCreateView.as_view(), name='academic-record-list-create'),
    path('student-academic-records/<int:pk>/', StudentAcademicRecordDetailView.as_view(), name='academic-record-detail'),
    path('student-subject-registrations/', StudentSubjectRegistrationListView.as_view(), name='subject-registration-list'),
    path('student-subject-registrations/<int:pk>/', StudentSubjectRegistrationDetailView.as_view(), name='subject-registration-detail'),
    path('student-subject-registrations/carry-forward/', CarryForwardSubjectsView.as_view(), name='carry-forward-subjects'),
    path('my-subjects/', MySubjectsListView.as_view(), name='my-subjects'),
    path('documents/', DocumentListCreateView.as_view(), name='document-list-create'),
    path('documents/<int:pk>/download/', DocumentDownloadView.as_view(), name='document-download'),
    path('documents/<int:pk>/verify/', DocumentReviewView.as_view(), name='document-review'),
    path('documents/<int:pk>/', DocumentDetailView.as_view(), name='document-detail'),
    path('leaves/', StudentLeaveListCreateView.as_view(), name='student-leave-list-create'),
    path('leaves/pending/', StudentLeavePendingListView.as_view(), name='student-leave-pending'),
    path('leaves/<int:pk>/', StudentLeaveDetailView.as_view(), name='student-leave-detail'),
    path('leaves/<int:pk>/approve/', StudentLeaveApproveView.as_view(), name='student-leave-approve'),
    path('leaves/<int:pk>/reject/', StudentLeaveRejectView.as_view(), name='student-leave-reject'),
    # Admission and Enrollment endpoints - TODO: Implement views
    # path('admissions/', AdmissionStatusListView.as_view(), name='admission-status-list'),
    # path('admissions/statistics/', AdmissionStatisticsView.as_view(), name='admission-statistics'),
    # path('enrollment/status/', EnrollmentStatusListView.as_view(), name='enrollment-status-list'),
]
