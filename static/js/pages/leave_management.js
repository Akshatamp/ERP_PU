const LeaveManagement = {

    state: {

        myRequests: [],

        myPage: 1,

        myTotalPages: 1,

        pendingRequests: [],

        pendingPage: 1,

        pendingTotalPages: 1,

        leaveBalance: {},

        currentEmployee: null,

        rejectingId: null,

        departments: [],

        leaveTypes: [],

        dashboardStats: {

            totalPending: 0,

            totalApproved: 0,

            totalRejected: 0,

            onLeaveToday: 0,

            employeesByRole: {}

        },

        currentDetailType: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        // All roles can access this page

        if (!['super_admin', 'admin_staff', 'hr_manager', 'hod', 'principal', 'faculty', 'accountant'].includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }

        // Hide "Apply for Leave" button for Super Admin (no employee profile)
        if (role === 'super_admin') {
            const applyBtn = document.getElementById('applyLeaveBtn');
            if (applyBtn) {
                applyBtn.style.display = 'none';
            }

            // Hide "My Requests" tab for Super Admin
            const myRequestsTab = document.querySelector('[data-tab="my-requests"]');
            if (myRequestsTab) {
                myRequestsTab.style.display = 'none';
            }

            // Show Super Admin dashboard section
            const superAdminDashboard = document.getElementById('superAdminDashboardSection');
            if (superAdminDashboard) {
                superAdminDashboard.style.display = 'block';
            }

            // Hide leave balance section
            const leaveBalanceSection = document.getElementById('leaveBalanceSection');
            if (leaveBalanceSection) {
                leaveBalanceSection.style.display = 'none';
            }

            // Load dashboard statistics
            this.loadDashboardStats();
        }

        this.bindEvents();

        this.loadLeaveTypes(); // Load leave types first
        this.loadInitialData();

    },

    async loadLeaveTypes() {
        try {
            const response = await Api.get('/hr/leave-types/');
            this.state.leaveTypes = response.results || response || [];
            console.log('Leave types loaded:', this.state.leaveTypes);
        } catch (error) {
            console.error('Failed to load leave types:', error);
        }
    },



    bindEvents() {

        const applyLeaveBtn = document.getElementById('applyLeaveBtn');
        if (applyLeaveBtn) {
            applyLeaveBtn.addEventListener('click', (e) => {
                e.preventDefault();
                console.log('Apply Leave button clicked');
                this.openLeaveModal();
            });
        } else {
            console.error('applyLeaveBtn not found');
        }

        const leaveSubmitBtn = document.getElementById('leaveSubmitBtn');
        if (leaveSubmitBtn) {
            leaveSubmitBtn.addEventListener('click', () => this.submitLeaveApplication());
        }

        const rejectConfirmBtn = document.getElementById('rejectConfirmBtn');
        if (rejectConfirmBtn) {
            rejectConfirmBtn.addEventListener('click', () => this.confirmReject());
        }



        // Filter listeners

        const statusFilter = document.getElementById('statusFilter');
        if (statusFilter) {
            statusFilter.addEventListener('change', () => this.loadMyRequests());
        }

        const typeFilter = document.getElementById('typeFilter');
        if (typeFilter) {
            typeFilter.addEventListener('change', () => this.loadMyRequests());
        }

        const pendingDeptFilter = document.getElementById('pendingDeptFilter');
        if (pendingDeptFilter) {
            pendingDeptFilter.addEventListener('change', () => this.loadPendingRequests());
        }



        // Leave balance calculation

        const leaveType = document.getElementById('leaveType');
        if (leaveType) {
            leaveType.addEventListener('change', () => this.checkBalance());
        }

        const leaveFromDate = document.getElementById('leaveFromDate');
        if (leaveFromDate) {
            leaveFromDate.addEventListener('change', () => this.calculateDays());
        }

        const leaveToDate = document.getElementById('leaveToDate');
        if (leaveToDate) {
            leaveToDate.addEventListener('change', () => this.calculateDays());
        }

    },



    async loadInitialData() {

        try {

            const role = Auth.getRole();

            // Get current employee (only for non-super_admin roles)
            if (role !== 'super_admin') {
                const user = Api.getUser();

                if (user) {

                    try {

                    const empResponse = await Api.get('/hr/employees/', { user: user.id });

                        if (empResponse.results && empResponse.results.length > 0) {

                            this.state.currentEmployee = empResponse.results[0];

                            await this.loadLeaveBalance();

                        }

                    } catch (e) {

                        console.log('Could not load employee profile:', e);

                    }

                }

            }



            // Show pending approvals tab for eligible roles

            if (['hod', 'principal', 'hr_manager', 'super_admin'].includes(role)) {

                document.getElementById('pendingTabBtn').style.display = 'block';

                await this.loadDepartments();

                await this.loadPendingRequests();

            }



            // Load my requests only for employees (not Super Admin)
            if (role !== 'super_admin') {
                await this.loadMyRequests();
            } else {
                // For Super Admin, switch to pending approvals tab by default
                document.querySelector('[data-tab="pending-approvals"]').click();
            }

        } catch (error) {

            console.error('Failed to load initial data:', error);

        }

    },



    async loadLeaveBalance() {

        if (!this.state.currentEmployee) return;



        try {

            const response = await Api.get(`/hr/employees/${this.state.currentEmployee.id}/leave-balance/`);

            this.state.leaveBalance = response;



            document.getElementById('clBalance').textContent = response.casual_leave || 0;

            document.getElementById('slBalance').textContent = response.sick_leave || 0;

            document.getElementById('elBalance').textContent = response.earned_leave || 0;

            document.getElementById('mlBalance').textContent = response.medical_leave || 0;

        } catch (error) {

            console.error('Failed to load leave balance:', error);

        }

    },



    async loadMyRequests(page) {
        if (page !== undefined) this.state.myPage = page;

        try {

            const params = { ordering: '-created_at', page: this.state.myPage, page_size: 10 };

            const statusFilter = document.getElementById('statusFilter');
            const typeFilter = document.getElementById('typeFilter');

            if (statusFilter && statusFilter.value) params.status = statusFilter.value;
            if (typeFilter && typeFilter.value) params.leave_type = typeFilter.value;



            const response = await Api.get('/hr/leave-applications/', params);
            this.state.myRequests = response.results || [];
            this.state.myTotalPages = response.total_pages || 1;

            this.renderMyRequests();

        } catch (error) {

            console.error('Failed to load leave requests:', error);

        }

    },



    renderMyRequests() {

        const tbody = document.getElementById('myRequestsTable');

        const requests = this.state.myRequests;


        if (!requests || requests.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No leave requests found</td></tr>';

            document.getElementById('myPagination') && (document.getElementById('myPagination').innerHTML = '');
            return;

        }



        tbody.innerHTML = requests.map(req => `

            <tr>

                <td>${this.getLeaveTypeBadge(req.leave_type)}</td>

                <td>${Utils.formatDate(req.from_date)}</td>

                <td>${Utils.formatDate(req.to_date)}</td>

                <td>${req.total_days}</td>

                <td>${Utils.escapeHtml(req.reason || '-')}</td>

                <td>${Utils.getStatusBadge(req.status)}</td>

                <td>

                    ${req.status === 'pending' ? `

                        <button class="btn btn-sm btn-danger" onclick="LeaveManagement.cancelRequest('${req.id}')">

                            <i class="fas fa-times"></i> Cancel

                        </button>

                    ` : '-'}

                </td>

            </tr>

        `).join('');

        Utils.renderPagination('myPagination', this.state.myPage, this.state.myTotalPages, 'LeaveManagement.goToMyRequests');
    },



    getLeaveTypeBadge(type) {

        const badges = {

            'CL': '<span class="badge badge-primary">Casual Leave</span>',

            'SL': '<span class="badge badge-warning">Sick Leave</span>',

            'EL': '<span class="badge badge-success">Earned Leave</span>',

            'ML': '<span class="badge badge-info">Medical Leave</span>'

        };

        return badges[type] || `<span class="badge badge-secondary">${type}</span>`;

    },



    async loadPendingRequests(page) {
        if (page !== undefined) this.state.pendingPage = page;

        const role = Auth.getRole();



        try {

            const params = { status: 'pending', ordering: '-from_date', page: this.state.pendingPage, page_size: 10 };



            const deptFilter = document.getElementById('pendingDeptFilter');
            if (deptFilter && deptFilter.value) {
                params.department = deptFilter.value;
            }



            const response = await Api.get('/hr/leave-applications/', params);
            let requests = response.results || [];
            this.state.pendingTotalPages = response.total_pages || 1;



            // Client-side filter for HOD (show only their department's faculty)

            if (role === 'hod' && this.state.currentEmployee) {

                requests = requests.filter(req => {

                    const empDept = req.employee_details?.department;

                    const myDept = this.state.currentEmployee.department;

                    return empDept === myDept || req.employee_details?.id === this.state.currentEmployee.id;

                });

            }



            this.state.pendingRequests = requests;

            this.renderPendingRequests();

        } catch (error) {

            console.error('Failed to load pending requests:', error);

        }

    },



    renderPendingRequests() {

        const tbody = document.getElementById('pendingRequestsTable');

        const requests = this.state.pendingRequests;


        if (!requests || requests.length === 0) {

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No pending requests</td></tr>';

            document.getElementById('pendingPagination') && (document.getElementById('pendingPagination').innerHTML = '');
            return;

        }



        tbody.innerHTML = requests.map(req => {

            const emp = req.employee_details || {};

            const user = emp.user_details || {};

            return `

                <tr>

                    <td>

                        <div class="d-flex align-center gap-2">

                            <div class="user-avatar-sm">${(user.first_name?.[0] || '') + (user.last_name?.[0] || '')}</div>

                            <div>

                                <div class="font-weight-bold">${Utils.escapeHtml(req.employee_name || user.first_name + ' ' + user.last_name)}</div>

                                <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(req.designation_name || emp.designation_name || '')}</div>

                            </div>

                        </div>

                    </td>

                    <td>${Utils.escapeHtml(req.department_name || emp.department_name || '-')}</td>

                    <td>${this.getLeaveTypeBadge(req.leave_type)}</td>

                    <td>${Utils.formatDate(req.from_date)}</td>

                    <td>${Utils.formatDate(req.to_date)}</td>

                    <td>${req.total_days}</td>

                    <td>${Utils.escapeHtml(req.reason || '-')}</td>

                    <td>${Utils.escapeHtml(req.contact_during_leave || '-')}</td>

                    <td>

                        <button class="btn btn-sm btn-success" onclick="LeaveManagement.approveRequest('${req.id}')">

                            <i class="fas fa-check"></i>

                        </button>

                        <button class="btn btn-sm btn-danger" onclick="LeaveManagement.openRejectModal('${req.id}')">

                            <i class="fas fa-times"></i>

                        </button>

                    </td>

                </tr>

            `;

        }).join('');

        Utils.renderPagination('pendingPagination', this.state.pendingPage, this.state.pendingTotalPages, 'LeaveManagement.goToPendingRequests');
    },



    async loadDepartments() {

        try {

            const response = await Api.get('/academic/departments/');

            this.state.departments = response.results || response;



            const select = document.getElementById('pendingDeptFilter');

            select.innerHTML = '<option value="">All Departments</option>';

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load departments:', error);

        }

    },



    openLeaveModal() {
        console.log('openLeaveModal called');
        const modal = document.getElementById('leaveModal');
        const form = document.getElementById('leaveForm');
        const warning = document.getElementById('balanceWarning');

        // Reset form
        if (form) form.reset();
        if (warning) warning.style.display = 'none';

        // Populate leave type select with IDs
        const leaveTypeSelect = document.getElementById('leaveType');
        if (leaveTypeSelect) {
            leaveTypeSelect.innerHTML = '<option value="">Select Leave Type</option>';
            this.state.leaveTypes.forEach(lt => {
                const option = document.createElement('option');
                option.value = lt.id;
                option.textContent = `${lt.name} (${lt.code})`;
                option.dataset.code = lt.code; // Store code for balance checking
                leaveTypeSelect.appendChild(option);
            });
        }

        if (modal) {
            modal.classList.add('active');
            console.log('Modal classes after:', modal.className);
            console.log('Modal computed visibility after:', window.getComputedStyle(modal).visibility);
        } else {
            console.error('Leave modal not found');
        }
    },



    calculateDays() {

        const fromDate = document.getElementById('leaveFromDate').value;

        const toDate = document.getElementById('leaveToDate').value;



        if (fromDate && toDate) {

            const from = new Date(fromDate);

            const to = new Date(toDate);

            const diffTime = to - from;

            const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24)) + 1;



            if (diffDays <= 0) {

                Utils.showToast('To date must be after from date', 'warning');

                return 0;

            }



            this.checkBalance(diffDays);

            return diffDays;

        }

        return 0;

    },



    checkBalance(days = 0) {

        const leaveTypeSelect = document.getElementById('leaveType');

        const leaveTypeCode = leaveTypeSelect.selectedOptions[0]?.dataset?.code;

        const warning = document.getElementById('balanceWarning');

        const warningText = document.getElementById('balanceWarningText');



        if (!leaveTypeCode || !this.state.leaveBalance) {

            warning.style.display = 'none';

            return;

        }



        const balanceMap = {

            'CL': this.state.leaveBalance.casual_leave || 0,

            'SL': this.state.leaveBalance.sick_leave || 0,

            'EL': this.state.leaveBalance.earned_leave || 0,

            'ML': this.state.leaveBalance.medical_leave || 0

        };



        const available = balanceMap[leaveTypeCode] || 0;



        if (days > available) {

            warning.style.display = 'block';

            warningText.textContent = `Warning: You have only ${available} ${leaveTypeCode} days available. This request for ${days} days may result in Loss of Pay.`;

        } else {

            warning.style.display = 'none';

        }

    },



    async submitLeaveApplication() {

        const form = document.getElementById('leaveForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const fromDate = document.getElementById('leaveFromDate').value;

        const toDate = document.getElementById('leaveToDate').value;

        const from = new Date(fromDate);

        const to = new Date(toDate);

        const totalDays = Math.ceil((to - from) / (1000 * 60 * 60 * 24)) + 1;



        if (totalDays <= 0) {

            Utils.showToast('Invalid date range', 'danger');

            return;

        }



        const data = {

            leave_type: document.getElementById('leaveType').value,

            from_date: fromDate,

            to_date: toDate,

            total_days: totalDays,

            reason: document.getElementById('leaveReason').value.trim(),

            contact_during_leave: document.getElementById('leaveContact').value.trim()

        };



        const btn = document.getElementById('leaveSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';



        try {
            console.log('Submitting leave application with data:', data);
            await Api.post('/hr/leave-applications/', data);

            Utils.showToast('Leave application submitted successfully', 'success');

            document.getElementById('leaveModal').style.display = 'none';

            await this.loadMyRequests();

            await this.loadLeaveBalance();

        } catch (error) {
            console.error('Error submitting leave application:', error);
            console.error('Error response data:', error.data);
            console.error('Error response text:', error.response?.data);
            const errorMsg = error.data?.detail || error.data?.error || error.message || 'Unknown error';
            Utils.showToast('Failed to submit application. ' + errorMsg, 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Submit Application';

        }

    },



    async cancelRequest(id) {

        const confirmed = await Utils.confirm('Are you sure you want to cancel this leave application?');

        if (!confirmed) return;



        try {

            await Api.post(`/hr/leave-applications/${id}/cancel/`, {});

            Utils.showToast('Leave application cancelled', 'success');

            await this.loadMyRequests();

            await this.loadLeaveBalance();

        } catch (error) {

            Utils.showToast('Failed to cancel application', 'danger');

        }

    },

    goToMyRequests(page) {
        this.state.myPage = page;
        this.loadMyRequests();
    },

    goToPendingRequests(page) {
        this.state.pendingPage = page;
        this.loadPendingRequests();
    },

    async approveRequest(id) {

        const confirmed = await Utils.confirm('Are you sure you want to approve this leave application?');

        if (!confirmed) return;

        try {

            await Api.post(`/hr/leave-applications/${id}/approve/`, {});

            Utils.showToast('Leave application approved', 'success');

            await this.loadPendingRequests();

            await this.loadMyRequests();

        } catch (error) {

            Utils.showToast('Failed to approve application: ' + (error.data?.error || error.message || 'Unknown error'), 'danger');

        }

    },



    openRejectModal(id) {
        this.state.rejectingId = id;
        document.getElementById('rejectReason').value = '';
        document.getElementById('rejectModal').classList.add('active');
    },



    async confirmReject() {

        const reason = document.getElementById('rejectReason').value.trim();

        if (!reason) {

            Utils.showToast('Please provide a rejection reason', 'warning');

            return;

        }



        try {

            await Api.post(`/hr/leave-applications/${this.state.rejectingId}/reject/`, {

                rejection_reason: reason

            });

            Utils.showToast('Leave application rejected', 'success');

            document.getElementById('rejectModal').style.display = 'none';

            await this.loadPendingRequests();

            await this.loadMyRequests();

        } catch (error) {

            Utils.showToast('Failed to reject application: ' + (error.data?.error || error.message || 'Unknown error'), 'danger');

        }

    },



    // ==================== SUPER ADMIN DASHBOARD FUNCTIONS ====================



    async loadDashboardStats() {
        try {
            const params = this.buildFilterParams();

            // Load summary statistics
            const response = await Api.get('/hr/leave-applications/stats/', params);
            this.state.dashboardStats = response;

            // Update summary cards
            document.getElementById('totalPendingCard').textContent = response.total_pending || 0;
            document.getElementById('totalApprovedCard').textContent = response.total_approved || 0;
            document.getElementById('totalRejectedCard').textContent = response.total_rejected || 0;
            document.getElementById('onLeaveTodayCard').textContent = response.on_leave_today || 0;

        } catch (error) {
            console.error('Failed to load dashboard stats:', error);
            Utils.showToast('Failed to load dashboard statistics', 'warning');
        }
    },



    async loadEmployeesByRole() {
        try {
            const params = this.buildFilterParams();

            // Load employees grouped by role with their leave statistics
            const response = await Api.get('/hr/employees/leave-summary/', params);

            this.renderEmployeesByRole(response);

        } catch (error) {
            console.error('Failed to load employees by role:', error);
            Utils.showToast('Failed to load employee data', 'warning');
        }
    },



    buildFilterParams() {
        const params = {};

        const fromDate = document.getElementById('statsFromDate')?.value;
        const toDate = document.getElementById('statsToDate')?.value;
        const roleFilter = document.getElementById('statsRoleFilter')?.value;
        const statusFilter = document.getElementById('statsStatusFilter')?.value;

        if (fromDate) params.from_date = fromDate;
        if (toDate) params.to_date = toDate;
        if (roleFilter) params.role = roleFilter;
        if (statusFilter) params.status = statusFilter;

        return params;
    },



    renderEmployeesByRole(data) {
        const container = document.getElementById('employeeListsByRole');

        if (!data || data.length === 0) {
            container.innerHTML = `
                <div style="text-align: center; padding: 40px; color: var(--secondary);">
                    <i class="fas fa-inbox" style="font-size: 48px; margin-bottom: 15px; opacity: 0.5;"></i>
                    <p>No employees found matching the selected criteria</p>
                </div>
            `;
            return;
        }

        // Group by role
        const groupedByRole = {};
        data.forEach(emp => {
            const role = emp.role_display || 'Unknown';
            if (!groupedByRole[role]) {
                groupedByRole[role] = [];
            }
            groupedByRole[role].push(emp);
        });

        // Render each role group
        let html = '';

        for (const [role, employees] of Object.entries(groupedByRole)) {
            html += `
                <div class="role-group" style="margin-bottom: 25px;">
                    <div class="role-header" style="display: flex; justify-content: space-between; align-items: center; padding: 12px 15px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 8px 8px 0 0; margin-bottom: 0;">
                        <div>
                            <h3 style="margin: 0; font-size: 16px; font-weight: 600;">
                                <i class="fas fa-users"></i> ${role}
                            </h3>
                            <small style="opacity: 0.9;">${employees.length} employee(s)</small>
                        </div>
                        <div style="display: flex; gap: 15px; font-size: 12px;">
                            <span><i class="fas fa-clock"></i> Pending: ${employees.reduce((sum, e) => sum + (e.pending_count || 0), 0)}</span>
                            <span><i class="fas fa-check-circle"></i> Approved: ${employees.reduce((sum, e) => sum + (e.approved_count || 0), 0)}</span>
                        </div>
                    </div>

                    <div class="table-container" style="border-radius: 0 0 8px 8px; overflow: hidden;">
                        <table class="table" style="margin: 0;">
                            <thead style="background: #f8f9fa;">
                                <tr>
                                    <th style="padding: 10px;">Employee</th>
                                    <th style="padding: 10px;">Department</th>
                                    <th style="padding: 10px; text-align: center;">Pending</th>
                                    <th style="padding: 10px; text-align: center;">Approved</th>
                                    <th style="padding: 10px; text-align: center;">CL</th>
                                    <th style="padding: 10px; text-align: center;">SL</th>
                                    <th style="padding: 10px; text-align: center;">EL</th>
                                    <th style="padding: 10px; text-align: center;">ML</th>
                                    <th style="padding: 10px; text-align: center;">Actions</th>
                                </tr>
                            </thead>
                            <tbody>
            `;

            employees.forEach(emp => {
                html += `
                    <tr>
                        <td style="padding: 10px;">
                            <div style="display: flex; align-items: center; gap: 8px;">
                                <div class="user-avatar-sm">${(emp.user_details?.first_name?.[0] || '') + (emp.user_details?.last_name?.[0] || '')}</div>
                                <div>
                                    <div style="font-weight: 500;">${Utils.escapeHtml(emp.user_details?.first_name || '')} ${Utils.escapeHtml(emp.user_details?.last_name || '')}</div>
                                    <small style="color: var(--secondary);">${Utils.escapeHtml(emp.employee_id || '')}</small>
                                </div>
                            </div>
                        </td>
                        <td style="padding: 10px;">${Utils.escapeHtml(emp.department_name || '-')}</td>
                        <td style="padding: 10px; text-align: center;">
                            <span class="badge badge-warning">${emp.pending_count || 0}</span>
                        </td>
                        <td style="padding: 10px; text-align: center;">
                            <span class="badge badge-success">${emp.approved_count || 0}</span>
                        </td>
                        <td style="padding: 10px; text-align: center;">
                            <span class="${(emp.leave_balance?.casual_leave || 0) < 3 ? 'text-danger' : 'text-success'}" style="font-weight: 500;">
                                ${emp.leave_balance?.casual_leave || 0}
                            </span>
                        </td>
                        <td style="padding: 10px; text-align: center;">
                            <span class="${(emp.leave_balance?.sick_leave || 0) < 3 ? 'text-danger' : 'text-success'}" style="font-weight: 500;">
                                ${emp.leave_balance?.sick_leave || 0}
                            </span>
                        </td>
                        <td style="padding: 10px; text-align: center;">
                            <span class="${(emp.leave_balance?.earned_leave || 0) < 3 ? 'text-danger' : 'text-success'}" style="font-weight: 500;">
                                ${emp.leave_balance?.earned_leave || 0}
                            </span>
                        </td>
                        <td style="padding: 10px; text-align: center;">
                            <span class="${(emp.leave_balance?.medical_leave || 0) < 2 ? 'text-danger' : 'text-success'}" style="font-weight: 500;">
                                ${emp.leave_balance?.medical_leave || 0}
                            </span>
                        </td>
                        <td style="padding: 10px; text-align: center;">
                            <button class="btn btn-sm btn-primary" onclick="LeaveManagement.showEmployeeLeaveHistory('${emp.id}')">
                                <i class="fas fa-history"></i> View
                            </button>
                        </td>
                    </tr>
                `;
            });

            html += `
                            </tbody>
                        </table>
                    </div>
                </div>
            `;
        }

        container.innerHTML = html;
    },



    showPendingDetails() {
        document.getElementById('statsStatusFilter').value = 'pending';
        this.loadDashboardStats();
        Utils.showToast('Showing pending leave applications', 'info');
    },



    showApprovedDetails() {
        document.getElementById('statsStatusFilter').value = 'approved';
        this.loadDashboardStats();
        Utils.showToast('Showing approved leave applications', 'info');
    },



    showRejectedDetails() {
        document.getElementById('statsStatusFilter').value = 'rejected';
        this.loadDashboardStats();
        Utils.showToast('Showing rejected leave applications', 'info');
    },



    showActiveLeaves() {
        const today = new Date().toISOString().split('T')[0];
        document.getElementById('statsFromDate').value = today;
        document.getElementById('statsToDate').value = today;
        document.getElementById('statsStatusFilter').value = 'approved';
        this.loadDashboardStats();
        Utils.showToast('Showing employees on leave today', 'info');
    },



    resetFilters() {
        document.getElementById('statsFromDate').value = '';
        document.getElementById('statsToDate').value = '';
        document.getElementById('statsRoleFilter').value = '';
        document.getElementById('statsStatusFilter').value = '';
        this.loadDashboardStats();
        Utils.showToast('Filters reset', 'info');
    },



    async showEmployeeLeaveHistory(employeeId) {
        try {
            const response = await Api.get(`/hr/employees/${employeeId}/leave-history/`);

            this.renderLeaveHistoryModal(response);

            document.getElementById('leaveHistoryModal').classList.add('active');

        } catch (error) {
            console.error('Failed to load employee leave history:', error);
            Utils.showToast('Failed to load leave history', 'danger');
        }
    },



    renderLeaveHistoryModal(data) {
        const content = document.getElementById('leaveHistoryContent');

        if (!data || data.length === 0) {
            content.innerHTML = `
                <div style="text-align: center; padding: 40px;">
                    <i class="fas fa-calendar-times" style="font-size: 48px; margin-bottom: 15px; opacity: 0.5;"></i>
                    <p>No leave history found</p>
                </div>
            `;
            return;
        }

        // Sort by applied date descending
        const sortedData = data.sort((a, b) => new Date(b.applied_at) - new Date(a.applied_at));

        let html = `
            <div style="margin-bottom: 15px;">
                <h4 style="margin: 0;">Leave History</h4>
                <small class="text-secondary">${data.length} record(s) found</small>
            </div>
            <div style="max-height: 400px; overflow-y: auto;">
                <table class="table">
                    <thead>
                        <tr>
                            <th>Type</th>
                            <th>From</th>
                            <th>To</th>
                            <th>Days</th>
                            <th>Reason</th>
                            <th>Status</th>
                            <th>Applied On</th>
                        </tr>
                    </thead>
                    <tbody>
        `;

        sortedData.forEach(leave => {
            html += `
                <tr>
                    <td>${this.getLeaveTypeBadge(leave.leave_type_code)}</td>
                    <td>${Utils.formatDate(leave.from_date)}</td>
                    <td>${Utils.formatDate(leave.to_date)}</td>
                    <td>${leave.total_days}</td>
                    <td>${Utils.escapeHtml(leave.reason || '-').substring(0, 30)}</td>
                    <td>${Utils.getStatusBadge(leave.status)}</td>
                    <td>${Utils.formatDateTime(leave.applied_at)}</td>
                </tr>
            `;
        });

        html += `
                    </tbody>
                </table>
            </div>
        `;

        content.innerHTML = html;
    },



    closeLeaveHistoryModal() {
        document.getElementById('leaveHistoryModal').classList.remove('active');
    }

};

