const HRReports = {

    state: {
        currentReport: null,
        departments: [],
        scienceDepartmentId: null,
        reportTypes: [
            { value: 'employee', label: 'Employee Report', icon: 'fas fa-users' },
            { value: 'leave', label: 'Leave Report', icon: 'fas fa-calendar-minus' },
            { value: 'payroll', label: 'Payroll Report', icon: 'fas fa-wallet' }
        ]
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['super_admin', 'hr_manager', 'principal'].includes(role)) {
            Utils.showToast('Access denied', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        document.getElementById('generateReportBtn').addEventListener('click', () => this.generateReport());
        document.getElementById('exportReportBtn').addEventListener('click', () => this.exportReport());
        document.getElementById('reportType').addEventListener('change', (e) => this.toggleFilters(e.target.value));
    },

    async loadInitialData() {
        try {
            // Load departments for filter
            const deptResponse = await Api.get('/academic/departments/');
            this.state.departments = deptResponse.results || deptResponse;
            this.populateDepartmentSelect();
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    },

    populateDepartmentSelect() {
        const select = document.getElementById('departmentFilter');
        select.innerHTML = '<option value="">All Departments</option>';

        // Find Science department
        const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
        if (scienceDept) {
            this.state.scienceDepartmentId = scienceDept.id;
        }

        this.state.departments.forEach(dept => {
            select.innerHTML += `<option value="${dept.id}">${Utils.escapeHtml(dept.name)}</option>`;
        });

        // Set Science as default
        if (scienceDept) {
            select.value = scienceDept.id;
        }
    },

    toggleFilters(reportType) {
        const deptFilter = document.getElementById('departmentFilter').parentElement;
        const monthFilter = document.getElementById('monthFilter').parentElement;
        const yearFilter = document.getElementById('yearFilter').parentElement;

        // Department filter is available for all report types
        deptFilter.style.display = 'block';

        // Show month/year filters for leave and payroll reports
        if (reportType === 'leave' || reportType === 'payroll') {
            monthFilter.style.display = 'block';
            yearFilter.style.display = 'block';
        } else {
            monthFilter.style.display = 'none';
            yearFilter.style.display = 'none';
        }

        this.state.currentReport = reportType;
    },

    async generateReport() {
        const reportType = document.getElementById('reportType').value;
        if (!reportType) {
            Utils.showToast('Please select a report type', 'warning');
            return;
        }

        Utils.showLoading('reportResults');

        try {
            const params = {};
            const deptId = document.getElementById('departmentFilter').value;

            if (deptId) params.department_id = deptId;

            // Add month/year for leave and payroll
            if (reportType === 'leave' || reportType === 'payroll') {
                const month = document.getElementById('monthFilter').value;
                const year = document.getElementById('yearFilter').value;
                if (month) params.month = month;
                if (year) params.year = year;
            }

            let endpoint;
            switch (reportType) {
                case 'employee':
                    endpoint = '/hr/reports/employees/';
                    break;
                case 'leave':
                    endpoint = '/hr/reports/leave/';
                    break;
                case 'payroll':
                    endpoint = '/hr/reports/payroll/';
                    break;
                default:
                    throw new Error('Invalid report type');
            }

            const response = await Api.get(endpoint, params);
            this.state.currentReport = reportType;
            this.renderReport(response);
        } catch (error) {
            console.error('Failed to generate report:', error);
            Utils.showError('reportResults', 'Failed to generate report. ' + (error.data?.detail || error.message || 'Please try again.'), () => this.generateReport());
        }
    },

    renderReport(data) {
        const container = document.getElementById('reportResults');
        container.innerHTML = '';
        container.classList.remove('hidden');

        switch (this.state.currentReport) {
            case 'employee':
                this.renderEmployeeReport(data);
                break;
            case 'leave':
                this.renderLeaveReport(data);
                break;
            case 'payroll':
                this.renderPayrollReport(data);
                break;
            default:
                container.innerHTML = '<p class="text-center text-secondary">Select a report type to generate</p>';
        }
    },

    renderEmployeeReport(data) {
        const container = document.getElementById('reportResults');

        container.innerHTML = `
            <div class="report-summary">
                <h4>Employee Statistics Report</h4>
                <div class="summary-cards">
                    <div class="summary-card">
                        <div class="summary-card-label">Total Employees</div>
                        <div class="summary-card-value">${data.total_employees || 0}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Active Employees</div>
                        <div class="summary-card-value text-success">${data.active_employees || 0}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Inactive Employees</div>
                        <div class="summary-card-value text-danger">${data.inactive_employees || 0}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">New Hires (This Month)</div>
                        <div class="summary-card-value text-info">${data.new_hires_this_month || 0}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Resigned (This Month)</div>
                        <div class="summary-card-value text-warning">${data.resigned_this_month || 0}</div>
                    </div>
                </div>
            </div>

            <div class="report-section">
                <h5>Employees by Department</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Department</th>
                            <th>Count</th>
                            <th>Percentage</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_department || []).map(dept => `
                            <tr>
                                <td>${Utils.escapeHtml(dept.department_name || 'General')}</td>
                                <td>${dept.count || 0}</td>
                                <td>${data.total_employees ? ((dept.count / data.total_employees) * 100).toFixed(1) : 0}%</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>

            <div class="report-section">
                <h5>Employees by Designation</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Designation</th>
                            <th>Count</th>
                            <th>Percentage</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_designation || []).map(desig => `
                            <tr>
                                <td>${Utils.escapeHtml(desig.designation_title || 'Unknown')}</td>
                                <td>${desig.count || 0}</td>
                                <td>${data.total_employees ? ((desig.count / data.total_employees) * 100).toFixed(1) : 0}%</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>

            <div class="report-section">
                <h5>Employees by Employment Type</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Employment Type</th>
                            <th>Count</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_employment_type || []).map(empType => `
                            <tr>
                                <td>${Utils.escapeHtml((empType.employment_type || '').replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase()))}</td>
                                <td>${empType.count || 0}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    },

    renderLeaveReport(data) {
        const container = document.getElementById('reportResults');

        container.innerHTML = `
            <div class="report-summary">
                <h4>Leave Summary Report</h4>
                <div class="summary-cards">
                    <div class="summary-card">
                        <div class="summary-card-label">Total Applications</div>
                        <div class="summary-card-value">${data.total_applications || 0}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Total Days</div>
                        <div class="summary-card-value">${data.total_days || 0}</div>
                    </div>
                </div>
            </div>

            <div class="report-section">
                <h5>Applications by Status</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Status</th>
                            <th>Count</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_status || []).map(status => `
                            <tr>
                                <td>${Utils.getStatusBadge(status.status)}</td>
                                <td>${status.count || 0}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>

            <div class="report-section">
                <h5>Applications by Leave Type</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Leave Type</th>
                            <th>Count</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_type || []).map(type => `
                            <tr>
                                <td>${Utils.escapeHtml(type.leave_type_name || type.leave_type__name || 'Unknown')}</td>
                                <td>${type.count || 0}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>

            <div class="report-section">
                <h5>Applications by Department</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Department</th>
                            <th>Count</th>
                            <th>Total Days</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_department || []).map(dept => `
                            <tr>
                                <td>${Utils.escapeHtml(dept.department_name || dept.employee__department__name || 'General')}</td>
                                <td>${dept.count || 0}</td>
                                <td>${dept.total_days || 0}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    },

    renderPayrollReport(data) {
        const container = document.getElementById('reportResults');

        container.innerHTML = `
            <div class="report-summary">
                <h4>Payroll Summary Report</h4>
                <div class="summary-cards">
                    <div class="summary-card">
                        <div class="summary-card-label">Total Payrolls</div>
                        <div class="summary-card-value">${data.total_payrolls || 0}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Total Net Salary</div>
                        <div class="summary-card-value text-success">${Utils.formatCurrency(data.total_net_salary || 0)}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Total Earnings</div>
                        <div class="summary-card-value">${Utils.formatCurrency(data.total_earnings || 0)}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Total Deductions</div>
                        <div class="summary-card-value text-danger">${Utils.formatCurrency(data.total_deductions || 0)}</div>
                    </div>
                    <div class="summary-card">
                        <div class="summary-card-label">Leave Deductions</div>
                        <div class="summary-card-value text-warning">${Utils.formatCurrency(data.total_leave_deduction || 0)}</div>
                    </div>
                </div>
            </div>

            <div class="report-section">
                <h5>Payroll by Status</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Status</th>
                            <th>Count</th>
                            <th>Total Amount</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_status || []).map(status => `
                            <tr>
                                <td>${Utils.getStatusBadge(status.status)}</td>
                                <td>${status.count || 0}</td>
                                <td>${Utils.formatCurrency(status.total_amount || 0)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>

            <div class="report-section">
                <h5>Payroll by Department</h5>
                <table class="table">
                    <thead>
                        <tr>
                            <th>Department</th>
                            <th>Count</th>
                            <th>Total Amount</th>
                            <th>Total Deductions</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${(data.by_department || []).map(dept => `
                            <tr>
                                <td>${Utils.escapeHtml(dept.employee__department__name || 'General')}</td>
                                <td>${dept.count || 0}</td>
                                <td>${Utils.formatCurrency(dept.total_amount || 0)}</td>
                                <td>${Utils.formatCurrency(dept.total_deductions || 0)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    },

    exportReport() {
        if (!this.state.currentReport) {
            Utils.showToast('Please generate a report first', 'warning');
            return;
        }

        // For now, just show a message - actual export would require backend CSV/Excel generation
        Utils.showToast('Export feature coming soon. Use browser print (Ctrl+P) to save as PDF.', 'info');
    }
};
