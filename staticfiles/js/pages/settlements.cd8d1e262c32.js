const Settlements = {

    state: {
        settlements: [],
        employees: [],
        paymentModes: [
            { value: 'bank_transfer', label: 'Bank Transfer' },
            { value: 'cheque', label: 'Cheque' },
            { value: 'cash', label: 'Cash' }
        ]
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['super_admin', 'hr_manager', 'admin_staff'].includes(role)) {
            Utils.showToast('Access denied. HR Manager access required.', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        document.getElementById('filterBtn').addEventListener('click', () => this.loadSettlements());
        document.getElementById('employeeFilter').addEventListener('change', () => this.loadSettlements());

        document.getElementById('createSettlementBtn').addEventListener('click', () => this.openCreateModal());
        document.getElementById('settlementSubmitBtn').addEventListener('click', () => this.submitSettlement());
        document.getElementById('settlementEmployee').addEventListener('change', (e) => this.loadEmployeeInfo(e.target.value));
    },

    async loadInitialData() {
        try {
            const empResponse = await Api.get('/hr/employees/', { limit: 100 });
            this.state.employees = empResponse.results || empResponse;
            this.populateEmployeeSelect();

            await this.loadSettlements();
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    },

    populateEmployeeSelect() {
        const select = document.getElementById('settlementEmployee');
        const filterSelect = document.getElementById('employeeFilter');

        select.innerHTML = '<option value="">Select Employee</option>';
        filterSelect.innerHTML = '<option value="">All Employees</option>';

        this.state.employees.forEach(emp => {
            const name = `${emp.user_details?.first_name || ''} ${emp.user_details?.last_name || ''}`.trim() || emp.employee_id;
            select.innerHTML += `<option value="${emp.id}" data-dept="${emp.department}" data-desig="${emp.designation}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
            filterSelect.innerHTML += `<option value="${emp.id}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
        });
    },

    async loadEmployeeInfo(employeeId) {
        if (!employeeId) return;

        try {
            const emp = this.state.employees.find(e => e.id == employeeId);
            if (emp) {
                // Display basic info
                document.getElementById('empInfoDisplay').innerHTML = `
                    <div class="emp-info-card">
                        <strong>${Utils.escapeHtml(emp.user_details?.first_name || '')} ${Utils.escapeHtml(emp.user_details?.last_name || '')}</strong><br>
                        <small>${Utils.escapeHtml(emp.department_name || '')} - ${Utils.escapeHtml(emp.designation_title || '')}</small>
                    </div>
                `;
            }
        } catch (error) {
            console.error('Failed to load employee info:', error);
        }
    },

    async loadSettlements() {
        const tbody = document.getElementById('settlementsTableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading settlements...</td></tr>';

        try {
            const params = { ordering: '-created_at' };
            const empFilter = document.getElementById('employeeFilter').value;

            if (empFilter) params.employee = empFilter;

            const response = await Api.get('/hr/settlements/', params);
            this.state.settlements = response.results || response;
            this.renderSettlements();
        } catch (error) {
            console.error('Failed to load settlements:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load settlements</td></tr>';
        }
    },

    renderSettlements() {
        const tbody = document.getElementById('settlementsTableBody');

        if (!this.state.settlements || this.state.settlements.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No settlement records found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.settlements.map(settlement => {
            const modeLabel = this.state.paymentModes.find(m => m.value === settlement.payment_mode)?.label || settlement.payment_mode;

            return `
                <tr>
                    <td><code>${Utils.escapeHtml(settlement.employee_id || '-')}</code></td>
                    <td>${Utils.escapeHtml(settlement.employee_name || '-')}</td>
                    <td>${Utils.formatDate(settlement.settlement_date)}</td>
                    <td>${Utils.formatCurrency(settlement.net_amount)}</td>
                    <td>${Utils.escapeHtml(modeLabel)}</td>
                    <td>${Utils.escapeHtml(settlement.payment_reference || '-')}</td>
                    <td>
                        <button class="btn btn-sm btn-light" onclick="Settlements.viewSettlement(${settlement.id})">
                            <i class="fas fa-eye"></i> View
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    openCreateModal() {
        document.getElementById('settlementForm').reset();
        document.getElementById('empInfoDisplay').innerHTML = '';
        this.populateModeSelect();
        document.getElementById('settlementModal').classList.add('active');
    },

    populateModeSelect() {
        const select = document.getElementById('settlementMode');
        select.innerHTML = '';
        this.state.paymentModes.forEach(mode => {
            select.innerHTML += `<option value="${mode.value}">${mode.label}</option>`;
        });
    },

    async submitSettlement() {
        const form = document.getElementById('settlementForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const employee = document.getElementById('settlementEmployee').value;
        if (!employee) {
            Utils.showToast('Please select an employee', 'warning');
            return;
        }

        const data = {
            employee: employee,
            settlement_date: document.getElementById('settlementDate').value,
            total_payable: parseFloat(document.getElementById('totalPayable').value) || 0,
            deductions: {},
            net_amount: parseFloat(document.getElementById('netAmount').value) || 0,
            payment_mode: document.getElementById('settlementMode').value,
            payment_reference: document.getElementById('paymentRef').value.trim()
        };

        const btn = document.getElementById('settlementSubmitBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';

        try {
            await Api.post('/hr/settlements/', data);
            Utils.showToast('Settlement processed successfully', 'success');
            document.getElementById('settlementModal').classList.remove('active');
            await this.loadSettlements();
        } catch (error) {
            Utils.showToast('Failed to process settlement. ' + (error.data?.detail || ''), 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = 'Process Settlement';
        }
    },

    async viewSettlement(id) {
        try {
            const settlement = await Api.get(`/hr/settlements/${id}/`);
            const modeLabel = this.state.paymentModes.find(m => m.value === settlement.payment_mode)?.label || settlement.payment_mode;

            // Populate the modal with settlement details
            document.getElementById('viewSettlementEmployeeId').textContent = settlement.employee_id || '-';
            document.getElementById('viewSettlementEmployeeName').textContent = settlement.employee_name || '-';
            document.getElementById('viewSettlementDate').textContent = Utils.formatDate(settlement.settlement_date);

            // Handle status field (may not exist in older records)
            const statusElement = document.getElementById('viewSettlementStatus');
            if (settlement.status) {
                statusElement.innerHTML = Utils.getStatusBadge(settlement.status);
                statusElement.parentElement.style.display = 'flex';
            } else {
                statusElement.parentElement.style.display = 'none';
            }

            document.getElementById('viewSettlementTotalPayable').textContent = Utils.formatCurrency(settlement.total_payable || 0);
            document.getElementById('viewSettlementNetAmount').textContent = Utils.formatCurrency(settlement.net_amount || 0);
            document.getElementById('viewSettlementPaymentMode').textContent = modeLabel;
            document.getElementById('viewSettlementPaymentRef').textContent = settlement.payment_reference || '-';
            document.getElementById('viewSettlementProcessedBy').textContent = settlement.processed_by_name || '-';
            document.getElementById('viewSettlementCreatedAt').textContent = Utils.formatDateTime(settlement.created_at);

            // Show the modal
            document.getElementById('viewSettlementModal').classList.add('active');
        } catch (error) {
            console.error('Failed to load settlement details:', error);
            Utils.showToast('Failed to load settlement details: ' + (error.message || 'Unknown error'), 'danger');
        }
    }
};
