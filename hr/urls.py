from django.urls import path
from .views import (
    DesignationListCreateView, DesignationDetailView,
    EmployeeListCreateView, EmployeeDetailView, EmployeeLeaveBalanceView,
    # EmployeeLeaveSummaryView,  # TODO: Implement view
    # EmployeeLeaveHistoryView,  # TODO: Implement view
    RecruitmentListCreateView, RecruitmentDetailView,
    LeaveTypeListCreateView, LeaveTypeDetailView,
    LeaveBalanceListCreateView,
    LeaveApplicationListCreateView, LeaveApplicationDetailView,
    LeaveApproveView, LeaveRejectView, LeaveCancelView, LeaveApplicationStatsView,
    # My Leaves Feature
    get_employee_for_user,
    MyLeaveBalanceView, MyLeaveApplicationsView, LeaveApplicationPendingApprovalsView, AllLeaveApplicationsView,
    # Payroll
    SalaryComponentListCreateView, SalaryComponentDetailView,
    SalaryStructureListCreateView, SalaryStructureDetailView,
    PayrollListCreateView, PayrollDetailView, PayrollBulkGenerateView, PayrollProcessView, PayrollPayView, PayrollReportView,
    PayslipGenerateView, PayslipListView, PayslipPdfView,
    # Employee Documents
    EmployeeDocumentListCreateView, EmployeeDocumentDetailView, EmployeeDocumentVerifyView, EmployeeDocumentDownloadView,
    # Employee Exit & F&F Settlement
    EmployeeResignationListCreateView, EmployeeResignationDetailView, EmployeeResignationApproveView, EmployeeResignationRejectView,
    ClearanceCertificateListCreateView, ClearanceCertificateDetailView, ClearanceCertificateClearView,
    FinalSettlementListCreateView, FinalSettlementDetailView, FinalSettlementProcessView,
    # HR Reports
    HREmployeeReportView, HRLeaveReportView, HRPayrollReportView,
    # Performance Management
    PerformanceCycleListCreateView, PerformanceCycleDetailView,
    PerformanceReviewListCreateView, PerformanceReviewDetailView, PerformanceReviewSubmitView
)
from .imports import EmployeeImportView

urlpatterns = [
    path('designations/', DesignationListCreateView.as_view(), name='designation-list-create'),
    path('designations/<int:pk>/', DesignationDetailView.as_view(), name='designation-detail'),
    path('employees/import/template/', EmployeeImportView.as_view(), name='employee-import-template'),
    path('employees/import/', EmployeeImportView.as_view(), name='employee-import'),
    path('employees/', EmployeeListCreateView.as_view(), name='employee-list-create'),
    path('employees/<int:pk>/', EmployeeDetailView.as_view(), name='employee-detail'),
    path('employees/<int:pk>/leave-balance/', EmployeeLeaveBalanceView.as_view(), name='employee-leave-balance'),
    # path('employees/<int:pk>/leave-summary/', EmployeeLeaveSummaryView.as_view(), name='employee-leave-summary'),  # TODO: Implement view
    # path('employees/<int:pk>/leave-history/', EmployeeLeaveHistoryView.as_view(), name='employee-leave-history'),  # TODO: Implement view
    path('recruitments/', RecruitmentListCreateView.as_view(), name='recruitment-list-create'),
    path('recruitments/<int:pk>/', RecruitmentDetailView.as_view(), name='recruitment-detail'),
    path('leave-types/', LeaveTypeListCreateView.as_view(), name='leave-type-list-create'),
    path('leave-types/<int:pk>/', LeaveTypeDetailView.as_view(), name='leave-type-detail'),
    path('leave-balances/', LeaveBalanceListCreateView.as_view(), name='leave-balance-list-create'),
    path('leave-applications/', LeaveApplicationListCreateView.as_view(), name='leave-application-list-create'),
    path('leave-applications/<int:pk>/', LeaveApplicationDetailView.as_view(), name='leave-application-detail'),
    path('leave-applications/<int:pk>/approve/', LeaveApproveView.as_view(), name='leave-approve'),
    # path('leave-applications/<int:pk>/approve-with-chain/', LeaveApproveWithChainView.as_view(), name='leave-approve-with-chain'),  # TODO: Implement view
    path('leave-applications/<int:pk>/reject/', LeaveRejectView.as_view(), name='leave-reject'),
    path('leave-applications/<int:pk>/cancel/', LeaveCancelView.as_view(), name='leave-cancel'),
    path('leave-applications/stats/', LeaveApplicationStatsView.as_view(), name='leave-application-stats'),

    # My Leaves Feature
    path('leave-balance/', MyLeaveBalanceView.as_view(), name='my-leave-balance'),
    path('leave-applications/my-leaves/', MyLeaveApplicationsView.as_view(), name='my-leaves'),
    path('leave-applications/pending-approvals/', LeaveApplicationPendingApprovalsView.as_view(), name='pending-approvals'),
    path('leave-applications/all/', AllLeaveApplicationsView.as_view(), name='all-leaves'),
    path('salary-components/', SalaryComponentListCreateView.as_view(), name='salary-component-list-create'),
    path('salary-components/<int:pk>/', SalaryComponentDetailView.as_view(), name='salary-component-detail'),
    path('salary-structures/', SalaryStructureListCreateView.as_view(), name='salary-structure-list-create'),
    path('salary-structures/<int:pk>/', SalaryStructureDetailView.as_view(), name='salary-structure-detail'),
    path('payrolls/', PayrollListCreateView.as_view(), name='payroll-list-create'),
    path('payrolls/<int:pk>/', PayrollDetailView.as_view(), name='payroll-detail'),
    path('payrolls/bulk-generate/', PayrollBulkGenerateView.as_view(), name='payroll-bulk-generate'),
    path('payrolls/process/', PayrollProcessView.as_view(), name='payroll-process'),
    path('payrolls/pay/', PayrollPayView.as_view(), name='payroll-pay'),
    path('payrolls/report/', PayrollReportView.as_view(), name='payroll-report'),
    path('payslips/generate/', PayslipGenerateView.as_view(), name='payslip-generate'),
    path('payslips/', PayslipListView.as_view(), name='payslip-list'),
    path('payslips/<int:pk>/pdf/', PayslipPdfView.as_view(), name='payslip-pdf'),
    # Employee Documents
    path('documents/', EmployeeDocumentListCreateView.as_view(), name='employee-document-list-create'),
    path('documents/<int:pk>/', EmployeeDocumentDetailView.as_view(), name='employee-document-detail'),
    path('documents/<int:pk>/verify/', EmployeeDocumentVerifyView.as_view(), name='employee-document-verify'),
    path('documents/<int:pk>/download/', EmployeeDocumentDownloadView.as_view(), name='employee-document-download'),
    # Employee Exit & F&F Settlement
    path('resignations/', EmployeeResignationListCreateView.as_view(), name='resignation-list-create'),
    path('resignations/<int:pk>/', EmployeeResignationDetailView.as_view(), name='resignation-detail'),
    path('resignations/<int:pk>/approve/', EmployeeResignationApproveView.as_view(), name='resignation-approve'),
    path('resignations/<int:pk>/reject/', EmployeeResignationRejectView.as_view(), name='resignation-reject'),
    path('clearances/', ClearanceCertificateListCreateView.as_view(), name='clearance-list-create'),
    path('clearances/<int:pk>/', ClearanceCertificateDetailView.as_view(), name='clearance-detail'),
    path('clearances/<int:pk>/clear/', ClearanceCertificateClearView.as_view(), name='clearance-clear'),
    path('clearances/<int:pk>/approve/', ClearanceCertificateClearView.as_view(), name='clearance-approve'),
    path('settlements/', FinalSettlementListCreateView.as_view(), name='settlement-list-create'),
    path('settlements/<int:pk>/', FinalSettlementDetailView.as_view(), name='settlement-detail'),
    path('settlements/<int:pk>/process/', FinalSettlementProcessView.as_view(), name='settlement-process'),
    # HR Reports
    path('reports/employees/', HREmployeeReportView.as_view(), name='hr-employee-report'),
    path('reports/leave/', HRLeaveReportView.as_view(), name='hr-leave-report'),
    path('reports/payroll/', HRPayrollReportView.as_view(), name='hr-payroll-report'),
    # Performance Management
    path('performance-cycles/', PerformanceCycleListCreateView.as_view(), name='performance-cycle-list-create'),
    path('performance-cycles/<int:pk>/', PerformanceCycleDetailView.as_view(), name='performance-cycle-detail'),
    path('performance-reviews/', PerformanceReviewListCreateView.as_view(), name='performance-review-list-create'),
    path('performance-reviews/<int:pk>/', PerformanceReviewDetailView.as_view(), name='performance-review-detail'),
    path('performance-reviews/<int:pk>/submit/', PerformanceReviewSubmitView.as_view(), name='performance-review-submit'),
]
