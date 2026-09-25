from django.urls import path
from .views import (
    AssignmentListCreateView, AssignmentDetailView, AssignmentPublishView,
    AssignmentSubmissionListCreateView, AssignmentSubmissionDetailView,
    AssignmentSubmissionDownloadView, AssignmentEvaluateView, AssignmentBulkEvaluateView, StudentAssignmentView,
    AssignmentSubmissionApproveView, AssignmentSubmissionRejectView,
    SuperAdminAssignmentStatsView, SuperAdminBulkAssignmentView, SuperAdminBulkSubmissionView
)

urlpatterns = [
    path('assignments/', AssignmentListCreateView.as_view(), name='assignment-list-create'),
    path('assignments/<int:pk>/', AssignmentDetailView.as_view(), name='assignment-detail'),
    path('assignments/<int:pk>/publish/', AssignmentPublishView.as_view(), name='assignment-publish'),
    path('assignment-submissions/', AssignmentSubmissionListCreateView.as_view(), name='assignment-submission-list-create'),
    path('assignment-submissions/<int:pk>/', AssignmentSubmissionDetailView.as_view(), name='assignment-submission-detail'),
    path('assignment-submissions/<int:pk>/download/', AssignmentSubmissionDownloadView.as_view(), name='assignment-submission-download'),
    path('assignment-submissions/<int:pk>/evaluate/', AssignmentEvaluateView.as_view(), name='assignment-evaluate'),
    path('assignment-submissions/bulk-evaluate/', AssignmentBulkEvaluateView.as_view(), name='assignment-bulk-evaluate'),
    path('submissions/<int:pk>/approve/', AssignmentSubmissionApproveView.as_view(), name='assignment-submission-approve'),
    path('submissions/<int:pk>/reject/', AssignmentSubmissionRejectView.as_view(), name='assignment-submission-reject'),
    path('my-assignments/', StudentAssignmentView.as_view(), name='student-assignments'),

    # Super Admin specific endpoints
    path('admin/assignments/stats/', SuperAdminAssignmentStatsView.as_view(), name='admin-assignment-stats'),
    path('admin/assignments/bulk/', SuperAdminBulkAssignmentView.as_view(), name='admin-bulk-assignments'),
    path('admin/submissions/bulk/', SuperAdminBulkSubmissionView.as_view(), name='admin-bulk-submissions'),
]
