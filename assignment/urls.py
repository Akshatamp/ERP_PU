from django.urls import path
from .views import (
    AssignmentListCreateView, AssignmentDetailView, AssignmentPublishView,
    AssignmentSubmissionListCreateView, AssignmentSubmissionDetailView,
    AssignmentEvaluateView, AssignmentBulkEvaluateView, StudentAssignmentView,
    AssignmentSubmissionApproveView, AssignmentSubmissionRejectView
)

urlpatterns = [
    path('assignments/', AssignmentListCreateView.as_view(), name='assignment-list-create'),
    path('assignments/<int:pk>/', AssignmentDetailView.as_view(), name='assignment-detail'),
    path('assignments/<int:pk>/publish/', AssignmentPublishView.as_view(), name='assignment-publish'),
    path('assignment-submissions/', AssignmentSubmissionListCreateView.as_view(), name='assignment-submission-list-create'),
    path('assignment-submissions/<int:pk>/', AssignmentSubmissionDetailView.as_view(), name='assignment-submission-detail'),
    path('assignment-submissions/<int:pk>/evaluate/', AssignmentEvaluateView.as_view(), name='assignment-evaluate'),
    path('assignment-submissions/bulk-evaluate/', AssignmentBulkEvaluateView.as_view(), name='assignment-bulk-evaluate'),
    path('submissions/<int:pk>/approve/', AssignmentSubmissionApproveView.as_view(), name='assignment-submission-approve'),
    path('submissions/<int:pk>/reject/', AssignmentSubmissionRejectView.as_view(), name='assignment-submission-reject'),
    # path('assignment-submissions/approval/', AssignmentApprovalView.as_view(), name='assignment-approval'),  # TODO: Implement view
    # path('assignment-submissions/approval/<int:pk>/', AssignmentApprovalView.as_view(), name='assignment-approval-detail'),  # TODO: Implement view
    path('my-assignments/', StudentAssignmentView.as_view(), name='student-assignments'),
    # path('assignment-submissions/my-submissions/', StudentAssignmentSubmissionView.as_view(), name='student-submissions'),  # TODO: Implement view
]
