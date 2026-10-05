const Clearances = {

    state: {
        clearances: [],
        employees: [],
        departments: [
            { value: 'library', label: 'Library' },
            { value: 'it', label: 'IT' },
            { value: 'admin', label: 'Administration' },
            { value: 'dept', label: 'Department' },
            { value: 'accounts', label: 'Accounts' },
            { value: 'hostel', label: 'Hostel' }
        ]
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['super_admin', 'admin_staff', 'hr_manager', 'principal'].includes(role)) {
            Utils.showToast('Access denied', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        document.getElementById('filterBtn').addEventListener('click', () => this.loadClearances());
        document.getElementById('employeeFilter').addEventListener('change', () => this.loadClearances());
        document.getElementById('deptFilter').addEventListener('change', () => this.loadClearances());
        document.getElementById('statusFilter').addEventListener('change', () => this.loadClearances());

        document.getElementById('createClearanceBtn').addEventListener('click', () => this.openCreateModal());
        document.getElementById('clearanceSubmitBtn').addEventListener('click', () => this.submitClearance());
    },

    async loadInitialData() {
        try {
            const empResponse = await Api.get('/hr/employees/', { limit: 100 });
            this.state.employees = empResponse.results || empResponse;
            this.populateEmployeeSelect();

            await this.loadClearances();
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    },

    populateEmployeeSelect() {
        const select = document.getElementById('clearanceEmployee');
        const filterSelect = document.getElementById('employeeFilter');

        select.innerHTML = '<option value="">Select Employee</option>';
        filterSelect.innerHTML = '<option value="">All Employees</option>';

        this.state.employees.forEach(emp => {
            const name = `${emp.user_details?.first_name || ''} ${emp.user_details?.last_name || ''}`.trim() || emp.employee_id;
            select.innerHTML += `<option value="${emp.id}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
            filterSelect.innerHTML += `<option value="${emp.id}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
        });
    },

    populateDeptSelect() {
        const select = document.getElementById('clearanceDepartment');
        select.innerHTML = '<option value="">Select Department</option>';

        this.state.departments.forEach(dept => {
            select.innerHTML += `<option value="${dept.value}">${dept.label}</option>`;
        });
    },

    async loadClearances() {
        const tbody = document.getElementById('clearancesTableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading clearances...</td></tr>';

        try {
            const params = { ordering: '-created_at' };
            const empFilter = document.getElementById('employeeFilter').value;
            const deptFilter = document.getElementById('deptFilter').value;
            const statusFilter = document.getElementById('statusFilter').value;

            if (empFilter) params.employee = empFilter;
            if (deptFilter) params.department = deptFilter;
            if (statusFilter) params.status = statusFilter;

            const response = await Api.get('/hr/clearances/', params);
            this.state.clearances = response.results || response;
            this.renderClearances();
        } catch (error) {
            console.error('Failed to load clearances:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load clearances</td></tr>';
        }
    },

    renderClearances() {
        const tbody = document.getElementById('clearancesTableBody');

        if (!this.state.clearances || this.state.clearances.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No clearance records found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.clearances.map(clearance => {
            const deptLabel = this.state.departments.find(d => d.value === clearance.department)?.label || clearance.department;

            return `
                <tr>
                    <td><code>${Utils.escapeHtml(clearance.employee_id || '-')}</code></td>
                    <td>${Utils.escapeHtml(clearance.employee_name || '-')}</td>
                    <td>${Utils.escapeHtml(deptLabel)}</td>
                    <td>${Utils.escapeHtml(clearance.remarks || '-')}</td>
                    <td>${Utils.getStatusBadge(clearance.status)}</td>
                    <td>${clearance.cleared_at ? Utils.formatDateTime(clearance.cleared_at) : '-'}</td>
                    <td>
                        ${clearance.status === 'pending' ? `
                            <button class="btn btn-sm btn-success" onclick="Clearances.approveClearance(${clearance.id})">
                                <i class="fas fa-check"></i> Clear
                            </button>
                            <button class="btn btn-sm btn-light" onclick="Clearances.viewClearance(${clearance.id})">
                                <i class="fas fa-eye"></i>
                            </button>
                        ` : `
                            <button class="btn btn-sm btn-light" onclick="Clearances.viewClearance(${clearance.id})">
                                <i class="fas fa-eye"></i> View
                            </button>
                        `}
                    </td>
                </tr>
            `;
        }).join('');
    },

    openCreateModal() {
        document.getElementById('clearanceForm').reset();
        this.populateDeptSelect();
        document.getElementById('clearanceModal').classList.add('active');
    },

    async submitClearance() {
        const form = document.getElementById('clearanceForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const data = {
            employee: document.getElementById('clearanceEmployee').value,
            department: document.getElementById('clearanceDepartment').value,
            remarks: document.getElementById('clearanceRemarks').value.trim()
        };

        const btn = document.getElementById('clearanceSubmitBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Creating...';

        try {
            await Api.post('/hr/clearances/', data);
            Utils.showToast('Clearance record created successfully', 'success');
            document.getElementById('clearanceModal').classList.remove('active');
            await this.loadClearances();
        } catch (error) {
            Utils.showToast('Failed to create clearance. ' + (error.data?.detail || ''), 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = 'Create Clearance';
        }
    },

    async approveClearance(id) {
        const remarks = prompt('Enter any remarks (optional):');
        if (remarks === null) return; // User cancelled

        try {
            await Api.post(`/hr/clearances/${id}/approve/`, { remarks: remarks || '' });
            Utils.showToast('Clearance approved successfully', 'success');
            await this.loadClearances();
        } catch (error) {
            Utils.showToast('Failed to approve clearance: ' + (error.data?.detail || error.message || 'Unknown error'), 'danger');
        }
    },

    async viewClearance(id) {
        try {
            const clearance = await Api.get(`/hr/clearances/${id}/`);
            const deptLabel = this.state.departments.find(d => d.value === clearance.department)?.label || clearance.department;

            // Populate the modal with clearance details
            document.getElementById('viewClearanceEmployeeId').textContent = clearance.employee_id || '-';
            document.getElementById('viewClearanceEmployeeName').textContent = clearance.employee_name || '-';
            document.getElementById('viewClearanceDepartment').textContent = deptLabel;
            document.getElementById('viewClearanceStatus').innerHTML = Utils.getStatusBadge(clearance.status);
            document.getElementById('viewClearanceClearedAt').textContent = clearance.cleared_at ? Utils.formatDateTime(clearance.cleared_at) : '-';
            document.getElementById('viewClearanceClearedBy').textContent = clearance.cleared_by_name || '-';
            document.getElementById('viewClearanceRemarks').textContent = clearance.remarks || '-';

            // Show the modal
            document.getElementById('viewClearanceModal').classList.add('active');
        } catch (error) {
            Utils.showToast('Failed to load clearance details', 'danger');
        }
    }
};
