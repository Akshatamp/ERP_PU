const Resignations = {

    state: {
        resignations: [],
        employees: [],
        currentResignation: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['super_admin', 'admin_staff', 'hr_manager', 'principal', 'hod', 'faculty'].includes(role)) {
            Utils.showToast('Access denied', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        document.getElementById('filterBtn').addEventListener('click', () => this.loadResignations());
        document.getElementById('statusFilter').addEventListener('change', () => this.loadResignations());

        // For employees - submit resignation
        const submitBtn = document.getElementById('submitResignationBtn');
        if (submitBtn) {
            submitBtn.addEventListener('click', () => this.openSubmitModal());
        }

        const confirmBtn = document.getElementById('resignationSubmitBtn');
        if (confirmBtn) {
            confirmBtn.addEventListener('click', () => this.submitResignation());
        }

        // For HR/Principal - approve
        const approveBtn = document.getElementById('approveResignationBtn');
        if (approveBtn) {
            approveBtn.addEventListener('click', () => this.approveResignation());
        }
    },

    async loadInitialData() {
        try {
            const role = Auth.getRole();
            if (['hr_manager', 'super_admin', 'principal'].includes(role)) {
                const empResponse = await Api.get('/hr/employees/', { limit: 100 });
                this.state.employees = empResponse.results || empResponse;
                this.populateEmployeeSelect();
            }

            await this.loadResignations();
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    },

    populateEmployeeSelect() {
        const select = document.getElementById('employeeFilter');
        select.innerHTML = '<option value="">All Employees</option>';

        this.state.employees.forEach(emp => {
            const name = `${emp.user_details?.first_name || ''} ${emp.user_details?.last_name || ''}`.trim() || emp.employee_id;
            select.innerHTML += `<option value="${emp.id}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
        });
    },

    async loadResignations() {
        const tbody = document.getElementById('resignationsTableBody');
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading resignations...</td></tr>';

        try {
            const params = { ordering: '-created_at' };
            const statusFilter = document.getElementById('statusFilter').value;
            const empFilter = document.getElementById('employeeFilter').value;

            if (statusFilter) params.status = statusFilter;
            if (empFilter) params.employee = empFilter;

            const response = await Api.get('/hr/resignations/', params);
            this.state.resignations = response.results || response;
            this.renderResignations();
        } catch (error) {
            console.error('Failed to load resignations:', error);
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load resignations</td></tr>';
        }
    },

    renderResignations() {
        const tbody = document.getElementById('resignationsTableBody');

        if (!this.state.resignations || this.state.resignations.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No resignations found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.resignations.map(res => {
            return `
                <tr>
                    <td><code>${Utils.escapeHtml(res.employee_id || '-')}</code></td>
                    <td>${Utils.escapeHtml(res.employee_name || '-')}</td>
                    <td>${Utils.formatDate(res.notice_date)}</td>
                    <td>${Utils.formatDate(res.resignation_date)}</td>
                    <td>${Utils.escapeHtml(res.reason?.substring(0, 50) || '')}${res.reason?.length > 50 ? '...' : ''}</td>
                    <td>${Utils.getStatusBadge(res.status)}</td>
                    <td>${Utils.formatDateTime(res.created_at)}</td>
                    <td>
                        ${res.status === 'pending' && ['hr_manager', 'super_admin', 'principal'].includes(Auth.getRole()) ? `
                            <button class="btn btn-sm btn-success" onclick="Resignations.approveResignation(${res.id})">
                                <i class="fas fa-check"></i> Approve
                            </button>
                            <button class="btn btn-sm btn-light" onclick="Resignations.viewResignation(${res.id})">
                                <i class="fas fa-eye"></i>
                            </button>
                        ` : `
                            <button class="btn btn-sm btn-light" onclick="Resignations.viewResignation(${res.id})">
                                <i class="fas fa-eye"></i> View
                            </button>
                        `}
                    </td>
                </tr>
            `;
        }).join('');
    },

    openSubmitModal() {
        document.getElementById('resignationForm').reset();
        document.getElementById('resignationModal').classList.add('active');

        // Set employee ID for current user
        const user = Api.getUser();
        if (user && user.employee_id) {
            // User is submitting their own resignation
            document.getElementById('resignationEmployeeId').value = user.employee_id;
            document.getElementById('resignationEmployeeName').textContent = `${user.first_name || ''} ${user.last_name || ''}`.trim();
        }
    },

    async submitResignation() {
        const form = document.getElementById('resignationForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const data = {
            notice_date: document.getElementById('noticeDate').value,
            resignation_date: document.getElementById('resignationDate').value,
            reason: document.getElementById('resignationReason').value.trim()
        };

        // Validate dates
        const noticeDate = new Date(data.notice_date);
        const resignationDate = new Date(data.resignation_date);
        if (resignationDate <= noticeDate) {
            Utils.showToast('Resignation date must be after notice date', 'warning');
            return;
        }

        const btn = document.getElementById('resignationSubmitBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';

        try {
            await Api.post('/hr/resignations/', data);
            Utils.showToast('Resignation submitted successfully', 'success');
            document.getElementById('resignationModal').classList.remove('active');
            await this.loadResignations();
        } catch (error) {
            Utils.showToast('Failed to submit resignation. ' + (error.data?.detail || ''), 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = 'Submit Resignation';
        }
    },

    async approveResignation(id) {
        const confirmed = await Utils.confirm('Are you sure you want to approve this resignation? This will mark the employee as resigned.');
        if (!confirmed) return;

        try {
            await Api.post(`/hr/resignations/${id}/approve/`, {});
            Utils.showToast('Resignation approved successfully', 'success');
            await this.loadResignations();
        } catch (error) {
            Utils.showToast('Failed to approve resignation: ' + (error.data?.detail || error.message || 'Unknown error'), 'danger');
        }
    },

    async viewResignation(id) {
        try {
            const res = await Api.get(`/hr/resignations/${id}/`);

            // Populate the modal with resignation details
            document.getElementById('viewEmployeeId').textContent = res.employee_id || '-';
            document.getElementById('viewEmployeeName').textContent = res.employee_name || '-';
            document.getElementById('viewNoticeDate').textContent = Utils.formatDate(res.notice_date);
            document.getElementById('viewResignationDate').textContent = Utils.formatDate(res.resignation_date);
            document.getElementById('viewStatus').innerHTML = Utils.getStatusBadge(res.status);
            document.getElementById('viewCreatedAt').textContent = Utils.formatDateTime(res.created_at);
            document.getElementById('viewReason').textContent = res.reason || '-';

            // Show approval details if approved
            const approvalDetails = document.getElementById('approvalDetails');
            if (res.status === 'approved' && (res.approved_by_name || res.approved_at)) {
                approvalDetails.classList.remove('hidden');
                document.getElementById('viewApprovedBy').textContent = res.approved_by_name || '-';
                document.getElementById('viewApprovedAt').textContent = res.approved_at ? Utils.formatDateTime(res.approved_at) : '-';
            } else {
                approvalDetails.classList.add('hidden');
            }

            // Show rejection details if rejected
            const rejectionDetails = document.getElementById('rejectionDetails');
            if (res.status === 'rejected') {
                rejectionDetails.classList.remove('hidden');
                document.getElementById('viewRejectionReason').textContent = res.rejection_reason || 'No reason provided';
            } else {
                rejectionDetails.classList.add('hidden');
            }

            // Show the modal
            document.getElementById('viewResignationModal').classList.add('active');
        } catch (error) {
            Utils.showToast('Failed to load resignation details', 'danger');
        }
    }
};
