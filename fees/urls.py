from django.urls import path
from fees import views

urlpatterns = [
    path('fee-components/', views.FeeComponentListCreateView.as_view(), name='fee-component-list-create'),
    path('fee-components/<int:pk>/', views.FeeComponentDetailView.as_view(), name='fee-component-detail'),
    path('fee-structures/', views.FeeStructureListCreateView.as_view(), name='fee-structure-list-create'),
    path('fee-structures/<int:pk>/', views.FeeStructureDetailView.as_view(), name='fee-structure-detail'),
    path('fee-assignments/', views.FeeAssignmentListCreateView.as_view(), name='fee-assignment-list-create'),
    path('fee-assignments/student-assignments/', views.StudentFeeAssignmentListView.as_view(), name='fee-assignment-student-list'),
    path('fee-assignments/bulk-assign/', views.FeeAssignmentBulkCreateView.as_view(), name='fee-assignment-bulk-create'),
    path('fee-assignments/bulk-assign-students/', views.FeeAssignmentBulkAssignStudentsView.as_view(), name='fee-assignment-bulk-assign-students'),
    path('fee-assignments/<int:pk>/', views.FeeAssignmentDetailView.as_view(), name='fee-assignment-detail'),
    path('fee-payments/', views.FeePaymentListCreateView.as_view(), name='fee-payment-list-create'),
    path('fee-payments/<int:pk>/', views.FeePaymentDetailView.as_view(), name='fee-payment-detail'),
    path('fee-payments/<int:payment_id>/receipt-pdf/', views.FeeReceiptPDFView.as_view(), name='fee-payment-receipt-pdf'),
    path('fee-payments/student-summary/', views.StudentFeeSummaryView.as_view(), name='student-fee-summary'),
    path('fee-payments/remind/', views.FeePendingReminderView.as_view(), name='fee-pending-reminder'),
    path('fee-payments/due-report/', views.FeeDueReportView.as_view(), name='fee-due-report'),
    path('fee-payments/daily-collection/', views.DailyCollectionReportView.as_view(), name='daily-collection-report'),
    path('fee-payments/revenue-report/', views.RevenueReportView.as_view(), name='revenue-report'),
    path('scholarships/', views.ScholarshipListCreateView.as_view(), name='scholarship-list-create'),
    path('scholarships/<int:pk>/', views.ScholarshipDetailView.as_view(), name='scholarship-detail'),
    path('student-scholarships/', views.StudentScholarshipListCreateView.as_view(), name='student-scholarship-list-create'),
    path('student-scholarships/<int:pk>/approve/', views.StudentScholarshipApproveView.as_view(), name='student-scholarship-approve'),
    path('fee-refunds/', views.FeeRefundListCreateView.as_view(), name='fee-refund-list-create'),
    path('fee-refunds/<int:pk>/', views.FeeRefundDetailView.as_view(), name='fee-refund-detail'),
    path('fee-refunds/<int:pk>/process/', views.FeeRefundProcessView.as_view(), name='fee-refund-process'),
]
