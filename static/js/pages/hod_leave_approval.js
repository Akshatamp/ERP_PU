const HODLeaveApproval = {
    state: {
        leaveApplications: [],
        leaveTypes: [],
        currentApplication: null,
        filters: {
            leaveType: '',
            status: '',
            fromDate: '',
            toDate: ''
        },
        pagination: {
            page: 1,
            pageSize: 10,
            total: 0
        }
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (role !== 'hod') {
            Utils.showToast('Access denied. HOD role required.', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        // Filter events
        document.getElementById('leaveTypeFilter').addEventListener('change', (e) => {
            this.state.filters.leaveType = e.target.value;
            this.state.pagination.page = 1;
            this.loadLeaveApplications();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.filters.status = e.target.value;
            this.state.pagination.page = 1;
            this.loadLeaveApplications();
        });

        document.getElementById('fromDateFilter').addEventListener('change', (e) => {
            this.state.filters.fromDate = e.target.value;
            this.state.pagination.page = 1;
            this.loadLeaveApplications();
        });

        document.getElementById('toDateFilter').addEventListener('change', (e) => {
            this.state.filters.toDate = e.target.value;
            this.state.pagination.page = 1;
            this.loadLeaveApplications();
        });

        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());

        // Modal events
        document.getElementById('viewModalClose').addEventListener('click', () => this.closeModal());
        document.getElementById('viewCancelBtn').addEventListener('click', () => this.closeModal());
        document.getElementById('approveBtn').addEventListener('click', () => this.approveLeave());
        document.getElementById('rejectBtn').addEventListener('click', () => this.showRejectionReason());
    },

    async loadInitialData() {
        try {
            await Promise.all([
                this.loadLeaveTypes(),
                this.loadLeaveApplications()
            ]);
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    },

    async loadLeaveTypes() {
        try {
            const response = await Api.get('/hr/leave-types/');
            this.state.leaveTypes = response.results || response || [];

            // Populate leave type filter
            const select = document.getElementById('leaveTypeFilter');
            select.innerHTML = '<option value="">All Leave Types</option>';

            this.state.leaveTypes.forEach(type => {
                const option = document.createElement('option');
                option.value = type.name;
                option.textContent = type.name;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load leave types:', error);
        }
    },

    async loadLeaveApplications() {
        try {
            Utils.showLoading('tableBody');

            const response = await Api.get('/reports/hod/leave-approval/');
            this.state.leaveApplications = response.applications || [];

            console.log('Loaded leave applications:', this.state.leaveApplications);
            console.log('Count:', this.state.leaveApplications.length);

            document.getElementById('pendingCount').textContent = response.pending_approval_count || 0;

            this.renderTable();
        } catch (error) {
            console.error('Failed to load leave applications:', error);
            Utils.showError('tableBody', 'Failed to load data. ' + (error.data?.detail || error.message || 'Please try again.'), () => this.loadLeaveApplications());
        }
    },

    renderTable() {
        console.log('renderTable called');
        const tbody = document.getElementById('tableBody');
        const { filters } = this.state;

        let filtered = this.state.leaveApplications;
        console.log('Filtered count:', filtered.length);

        // Apply filters
        if (filters.leaveType) {
            filtered = filtered.filter(app => app.leave_type === filters.leaveType);
        }
        if (filters.status) {
            filtered = filtered.filter(app => app.status === filters.status);
        }
        if (filters.fromDate) {
            filtered = filtered.filter(app => app.from_date >= filters.fromDate);
        }
        if (filters.toDate) {
            filtered = filtered.filter(app => app.to_date <= filters.toDate);
        }

        if (filtered.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="10" class="text-center">
                        <div class="empty-state" style="padding: 40px;">
                            <i class="fas fa-calendar-check" style="font-size: 48px; margin-bottom: 16px;"></i>
                            <h3>No Leave Requests Found</h3>
                            <p class="text-secondary">No leave applications match the current filters.</p>
                        </div>
                    </td>
                </tr>
            `;
            return;
        }

        let html = '';
        filtered.forEach(app => {
            html += `
                <tr>
                    <td>
                        <div style="font-weight: 500;">${Utils.escapeHtml(app.employee_name)}</div>
                    </td>
                    <td>${Utils.escapeHtml(app.employee_id)}</td>
                    <td>${Utils.escapeHtml(app.leave_type)}</td>
                    <td>${app.from_date ? Utils.formatDate(app.from_date) : '-'}</td>
                    <td>${app.to_date ? Utils.formatDate(app.to_date) : '-'}</td>
                    <td>${app.total_days}</td>
                    <td>
                        <div class="text-truncate" style="max-width: 200px;" title="${Utils.escapeHtml(app.reason)}">
                            ${Utils.escapeHtml(app.reason)}
                        </div>
                    </td>
                    <td>${app.applied_at ? Utils.formatDate(app.applied_at) : '-'}</td>
                    <td>${this.getStatusBadge(app.status)}</td>
                    <td>
                        <div style="display: flex; gap: 8px;">
                            <button class="btn btn-sm btn-secondary" onclick="HODLeaveApproval.viewDetails(${app.id})">
                                <i class="fas fa-eye"></i>
                            </button>
                            ${app.status === 'pending' ? `
                                <button class="btn btn-sm btn-success" onclick="HODLeaveApproval.approveLeaveDirect(${app.id})">
                                    <i class="fas fa-check"></i>
                                </button>
                                <button class="btn btn-sm btn-danger" onclick="HODLeaveApproval.rejectLeaveDirect(${app.id})">
                                    <i class="fas fa-times"></i>
                                </button>
                            ` : ''}
                        </div>
                    </td>
                </tr>
            `;
        });

        tbody.innerHTML = html;
    },

    viewDetails(applicationId) {
        const app = this.state.leaveApplications.find(a => a.id === applicationId);
        if (!app) return;

        this.state.currentApplication = app;

        // Populate modal
        document.getElementById('detailEmployee').textContent = app.employee_name;
        document.getElementById('detailEmployeeId').textContent = app.employee_id;
        document.getElementById('detailLeaveType').textContent = app.leave_type;
        document.getElementById('detailTotalDays').textContent = app.total_days;
        document.getElementById('detailFromDate').textContent = app.from_date ? Utils.formatDate(app.from_date) : '-';
        document.getElementById('detailToDate').textContent = app.to_date ? Utils.formatDate(app.to_date) : '-';
        document.getElementById('detailReason').textContent = app.reason || '-';
        document.getElementById('detailContact').textContent = app.contact_during_leave || '-';
        document.getElementById('detailAppliedOn').textContent = app.applied_at ? Utils.formatDateTime(app.applied_at) : '-';

        // Reset rejection fields
        document.getElementById('rejectionReason').value = '';
        document.getElementById('rejectionReason').required = false;
        document.getElementById('rejectionReasonGroup').style.display = 'none';

        // Update approve/reject buttons based on status
        const approveBtn = document.getElementById('approveBtn');
        const rejectBtn = document.getElementById('rejectBtn');

        if (app.status === 'pending') {
            approveBtn.style.display = 'inline-flex';
            rejectBtn.style.display = 'inline-flex';
        } else {
            approveBtn.style.display = 'none';
            rejectBtn.style.display = 'none';
        }

        document.getElementById('viewModal').classList.add('active');
    },

    async approveLeave() {
        if (!this.state.currentApplication) return;

        try {
            Utils.showLoading('approveBtn');

            await Api.post(`/hr/leave-applications/${this.state.currentApplication.id}/approve/`, {});

            Utils.showToast('Leave approved successfully', 'success');
            this.closeModal();
            this.loadLeaveApplications();
        } catch (error) {
            console.error('Failed to approve leave:', error);
            Utils.showToast('Failed to approve leave. ' + (error.data?.detail || error.message || 'Please try again.'), 'danger');
        } finally {
            Utils.hideLoading('approveBtn');
        }
    },

    approveLeaveDirect(applicationId) {
        if (!confirm('Are you sure you want to approve this leave request?')) {
            return;
        }
        this.viewDetails(applicationId);
        this.approveLeave();
    },

    showRejectionReason() {
        if (!this.state.currentApplication) return;

        document.getElementById('rejectionReason').required = true;
        document.getElementById('rejectionReasonGroup').style.display = 'block';
        document.getElementById('rejectBtn').style.display = 'none';

        // Change approve button to confirm rejection
        const approveBtn = document.getElementById('approveBtn');
        approveBtn.innerHTML = '<i class="fas fa-check"></i> Confirm Rejection';
        approveBtn.classList.remove('btn-success');
        approveBtn.classList.add('btn-primary');
        approveBtn.onclick = () => this.rejectLeave();
    },

    async rejectLeave() {
        if (!this.state.currentApplication) return;

        const reason = document.getElementById('rejectionReason').value.trim();
        if (!reason) {
            Utils.showToast('Please provide a rejection reason', 'warning');
            return;
        }

        try {
            Utils.showLoading('approveBtn');

            await Api.post(`/hr/leave-applications/${this.state.currentApplication.id}/reject/`, {
                rejection_reason: reason
            });

            Utils.showToast('Leave rejected successfully', 'success');
            this.closeModal();
            this.loadLeaveApplications();
        } catch (error) {
            console.error('Failed to reject leave:', error);
            Utils.showToast('Failed to reject leave. ' + (error.data?.detail || error.message || 'Please try again.'), 'danger');
        } finally {
            Utils.hideLoading('approveBtn');
        }
    },

    rejectLeaveDirect(applicationId) {
        this.viewDetails(applicationId);
        this.showRejectionReason();
    },

    closeModal() {
        document.getElementById('viewModal').classList.remove('active');
        this.state.currentApplication = null;

        // Reset buttons
        const approveBtn = document.getElementById('approveBtn');
        const rejectBtn = document.getElementById('rejectBtn');

        approveBtn.innerHTML = '<i class="fas fa-check"></i> Approve';
        approveBtn.classList.remove('btn-primary');
        approveBtn.classList.add('btn-success');
        approveBtn.onclick = () => this.approveLeave();

        rejectBtn.style.display = 'inline-flex';
        document.getElementById('rejectionReasonGroup').style.display = 'none';
    },

    resetFilters() {
        this.state.filters = {
            leaveType: '',
            status: '',
            fromDate: '',
            toDate: ''
        };
        document.getElementById('leaveTypeFilter').value = '';
        document.getElementById('statusFilter').value = '';
        document.getElementById('fromDateFilter').value = '';
        document.getElementById('toDateFilter').value = '';
        this.state.pagination.page = 1;
        this.loadLeaveApplications();
    },

    getStatusBadge(status) {
        const badges = {
            'pending': '<span class="badge badge-warning">Pending</span>',
            'approved': '<span class="badge badge-success">Approved</span>',
            'rejected': '<span class="badge badge-danger">Rejected</span>',
            'cancelled': '<span class="badge badge-secondary">Cancelled</span>'
        };
        return badges[status] || '<span class="badge badge-secondary">Unknown</span>';
    }
};
