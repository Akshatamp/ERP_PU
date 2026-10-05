const Payroll = {

    state: {

        payrolls: [],

        departments: [],

        selectedPayrolls: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        if (!['super_admin', 'admin_staff', 'hr_manager', 'accountant'].includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        this.bindEvents();

        this.loadInitialData();

    },



    bindEvents() {

        document.getElementById('generatePayrollBtn').addEventListener('click', () => this.generatePayroll());

        document.getElementById('processSelectedBtn').addEventListener('click', () => this.processSelected());

        document.getElementById('paySelectedBtn').addEventListener('click', () => this.openPaymentModal());

        document.getElementById('confirmPaymentBtn').addEventListener('click', () => this.confirmPayment());



        // Filter listeners

        document.getElementById('payrollMonth').addEventListener('change', () => this.loadPayrolls());

        document.getElementById('payrollYear').addEventListener('change', () => this.loadPayrolls());

        document.getElementById('payrollDepartment').addEventListener('change', () => this.loadPayrolls());

    },



    async loadInitialData() {

        try {

            // Set current month/year

            const now = new Date();

            document.getElementById('payrollMonth').value = now.getMonth() + 1;



            // Populate years (current year +/- 2)

            const yearSelect = document.getElementById('payrollYear');

            const currentYear = now.getFullYear();

            for (let i = currentYear - 2; i <= currentYear + 2; i++) {

                const option = document.createElement('option');

                option.value = i;

                option.textContent = i;

                if (i === currentYear) option.selected = true;

                yearSelect.appendChild(option);

            }



            // Load academic years

            const ayResponse = await Api.get('/academic/academic-years/');

            this.state.academicYears = ayResponse.results || ayResponse;

            const aySelect = document.getElementById('payrollAcademicYear');
            if (aySelect) {
                this.state.academicYears.forEach(ay => {
                    const option = document.createElement('option');
                    option.value = ay.id;
                    option.textContent = Utils.escapeHtml(ay.year);
                    if (ay.is_current) option.selected = true;
                    aySelect.appendChild(option);
                });
            }



            // Load departments

            const deptResponse = await Api.get('/academic/departments/');

            this.state.departments = deptResponse.results || deptResponse;



            const deptSelect = document.getElementById('payrollDepartment');

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                deptSelect.appendChild(option);

            });



            await this.loadPayrolls();

        } catch (error) {

            console.error('Failed to load initial data:', error);

        }

    },



    async loadPayrolls() {

        const tbody = document.getElementById('payrollTableBody');

        tbody.innerHTML = '<tr><td colspan="10" class="text-center text-secondary">Loading payroll...</td></tr>';



        try {

            const month = document.getElementById('payrollMonth').value;

            const year = document.getElementById('payrollYear').value;

            const department = document.getElementById('payrollDepartment').value;



            const params = { month, year };

            if (department) params.department = department;



            const response = await Api.get('/hr/payrolls/', params);

            this.state.payrolls = response.results || response;

            this.renderPayrolls();

        } catch (error) {

            console.error('Failed to load payrolls:', error);

            tbody.innerHTML = '<tr><td colspan="10" class="text-center text-danger">Failed to load payroll</td></tr>';

        }

    },



    renderPayrolls() {

        const tbody = document.getElementById('payrollTableBody');



        if (!this.state.payrolls || this.state.payrolls.length === 0) {

            tbody.innerHTML = '<tr><td colspan="10" class="text-center text-secondary">No payroll records found. Click "Generate Payroll" to create entries.</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.payrolls.map(pay => {

            const emp = pay.employee_details || {};

            const user = emp.user_details || {};

            const earnings = pay.earnings || {};

            const deductions = pay.deductions || {};



            const totalEarnings = Object.values(earnings).reduce((sum, val) => sum + (val || 0), 0);

            const totalDeductions = Object.values(deductions).reduce((sum, val) => sum + (val || 0), 0);



            return `

                <tr data-status="${pay.status}">

                    <td>

                        <input type="checkbox" class="payroll-checkbox" value="${pay.id}" data-status="${pay.status}">

                    </td>

                    <td><code>${Utils.escapeHtml(emp.employee_id || '-')}</code></td>

                    <td>${Utils.escapeHtml(user.first_name || '')} ${Utils.escapeHtml(user.last_name || '')}</td>

                    <td>${Utils.escapeHtml(emp.designation_name || '-')}</td>

                    <td>${Utils.formatCurrency(pay.basic_pay)}</td>

                    <td class="text-success">${Utils.formatCurrency(totalEarnings)}</td>

                    <td class="text-danger">${Utils.formatCurrency(totalDeductions)}</td>

                    <td class="font-weight-bold">${Utils.formatCurrency(pay.net_salary)}</td>

                    <td>${this.getStatusBadge(pay.status)}</td>

                    <td>

                        <button class="btn btn-sm btn-light" onclick="Payroll.viewPayslip('${pay.id}')" title="View Payslip">

                            <i class="fas fa-file-invoice-dollar"></i>

                        </button>

                    </td>

                </tr>

            `;

        }).join('');

    },



    getStatusBadge(status) {

        const badges = {

            'draft': '<span class="badge badge-secondary">Draft</span>',

            'processed': '<span class="badge badge-primary">Processed</span>',

            'paid': '<span class="badge badge-success">Paid</span>'

        };

        return badges[status] || `<span class="badge badge-secondary">${status}</span>`;

    },



    async generatePayroll() {

        const month = parseInt(document.getElementById('payrollMonth').value);

        const year = parseInt(document.getElementById('payrollYear').value);

        const department = document.getElementById('payrollDepartment').value;
        const academicYear = document.getElementById('payrollAcademicYear')?.value;

        const monthName = new Date(year, month - 1).toLocaleString('default', { month: 'long' });



        const confirmed = await Utils.confirm(`Generate payroll for ${monthName} ${year}${department ? ' (selected department)' : ''}?`);

        if (!confirmed) return;



        const btn = document.getElementById('generatePayrollBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';



        try {

            const result = await Api.post('/hr/payrolls/bulk-generate/', {

                month,

                year,

                academic_year_id: academicYear || null,
                department: department || null

            });



            if (result?.generated === 0) {

                Utils.showToast('No payroll generated. ' + (result?.message || ''), 'warning');

            } else {

                Utils.showToast(result?.message || 'Payroll generated successfully', 'success');

            }

            await this.loadPayrolls();

        } catch (error) {

            Utils.showToast('Failed to generate payroll. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-cogs"></i> <span>Generate Payroll</span>';

        }

    },



    async processSelected() {

        const checkboxes = document.querySelectorAll('.payroll-checkbox:checked');

        const draftOnly = Array.from(checkboxes).filter(cb => cb.dataset.status === 'draft');



        if (draftOnly.length === 0) {

            Utils.showToast('Please select draft entries to process', 'warning');

            return;

        }



        const nonDraft = Array.from(checkboxes).filter(cb => cb.dataset.status !== 'draft');

        if (nonDraft.length > 0) {

            Utils.showToast(`Only draft entries can be processed. ${nonDraft.length} non-draft entries will be skipped.`, 'info');

        }



        const payrollIds = draftOnly.map(cb => cb.value);



        const confirmed = await Utils.confirm(`Process ${payrollIds.length} payroll entries?`);

        if (!confirmed) return;



        const btn = document.getElementById('processSelectedBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';



        try {

            await Api.post('/hr/payrolls/process/', { payroll_ids: payrollIds });

            Utils.showToast('Payroll processed successfully', 'success');

            await this.loadPayrolls();

        } catch (error) {

            Utils.showToast('Failed to process payroll. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-check-circle"></i> <span>Process Selected</span>';

        }

    },



    openPaymentModal() {

        const checkboxes = document.querySelectorAll('.payroll-checkbox:checked');

        const processedOnly = Array.from(checkboxes).filter(cb => cb.dataset.status === 'processed');



        if (processedOnly.length === 0) {

            Utils.showToast('Please select processed entries to pay', 'warning');

            return;

        }



        const nonProcessed = Array.from(checkboxes).filter(cb => cb.dataset.status !== 'processed');

        if (nonProcessed.length > 0) {

            Utils.showToast(`Only processed entries can be marked as paid. ${nonProcessed.length} non-processed entries will be skipped.`, 'info');

        }



        this.state.selectedPayrolls = processedOnly.map(cb => cb.value);

        document.getElementById('paymentCount').textContent = this.state.selectedPayrolls.length;

        document.getElementById('paymentMode').value = '';

        document.getElementById('paymentModal').classList.add('active');

    },



    async confirmPayment() {

        const paymentMode = document.getElementById('paymentMode').value;

        if (!paymentMode) {

            Utils.showToast('Please select payment mode', 'warning');

            return;

        }



        const btn = document.getElementById('confirmPaymentBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';



        try {

            await Api.post('/hr/payrolls/pay/', {

                payroll_ids: this.state.selectedPayrolls,

                payment_mode: paymentMode

            });



            Utils.showToast('Payment recorded successfully', 'success');

            document.getElementById('paymentModal').style.display = 'none';

            await this.loadPayrolls();

        } catch (error) {

            Utils.showToast('Failed to record payment. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Confirm Payment';

        }

    },



    async viewPayslip(id) {

        try {

            const pay = this.state.payrolls.find(p => p.id == id);

            if (!pay) {

                Utils.showToast('Payroll entry not found', 'danger');

                return;

            }



            const emp = pay.employee_details || {};

            const user = emp.user_details || {};

            const earnings = pay.earnings || {};

            const deductions = pay.deductions || {};



            const monthName = new Date(pay.year, pay.month - 1).toLocaleString('default', { month: 'long' });



            // Build earnings table

            let earningsRows = '';

            for (const [key, value] of Object.entries(earnings)) {

                if (value && value > 0) {

                    earningsRows += `<tr><td>${this.formatComponentName(key)}</td><td class="right">${Utils.formatCurrency(value)}</td></tr>`;

                }

            }



            // Build deductions table

            let deductionsRows = '';

            for (const [key, value] of Object.entries(deductions)) {

                if (value && value > 0) {

                    deductionsRows += `<tr><td>${this.formatComponentName(key)}</td><td class="right">${Utils.formatCurrency(value)}</td></tr>`;

                }

            }



            const totalEarnings = Object.values(earnings).reduce((sum, val) => sum + (val || 0), 0);

            const totalDeductions = Object.values(deductions).reduce((sum, val) => sum + (val || 0), 0);



            const payslipHtml = `

                <div class="payslip-company-header">

                    <h1>College of Engineering</h1>

                    <h2>Salary Slip for ${monthName} ${pay.year}</h2>

                </div>



                <div class="payslip-title">PAYSLIP</div>



                <div class="payslip-emp-info">

                    <div><strong>Name:</strong> ${Utils.escapeHtml(user.first_name || '')} ${Utils.escapeHtml(user.last_name || '')}</div>

                    <div><strong>Employee ID:</strong> ${Utils.escapeHtml(emp.employee_id || '-')}</div>

                    <div><strong>Designation:</strong> ${Utils.escapeHtml(emp.designation_name || '-')}</div>

                    <div><strong>Department:</strong> ${Utils.escapeHtml(emp.department_name || '-')}</div>

                    <div><strong>PAN:</strong> ${Utils.escapeHtml(emp.pan_number || '-')}</div>

                    <div><strong>Bank A/C:</strong> ${Utils.escapeHtml(emp.bank_account || '-')}</div>

                </div>



                <h3>Earnings</h3>

                <table class="payslip-table">

                    <thead>

                        <tr><th>Component</th><th>Amount</th></tr>

                    </thead>

                    <tbody>

                        ${earningsRows || '<tr><td colspan="2">No earnings</td></tr>'}

                    </tbody>

                    <tfoot>

                        <tr><td>Total Earnings</td><td class="right">${Utils.formatCurrency(totalEarnings)}</td></tr>

                    </tfoot>

                </table>



                <h3>Deductions</h3>

                <table class="payslip-table">

                    <thead>

                        <tr><th>Component</th><th>Amount</th></tr>

                    </thead>

                    <tbody>

                        ${deductionsRows || '<tr><td colspan="2">No deductions</td></tr>'}

                    </tbody>

                    <tfoot>

                        <tr><td>Total Deductions</td><td class="right">${Utils.formatCurrency(totalDeductions)}</td></tr>

                    </tfoot>

                </table>



                <div class="payslip-net-pay">

                    Net Pay: ${Utils.formatCurrency(pay.net_salary)}

                </div>



                <div class="payslip-footer">

                    <div class="payslip-signature">

                        <div>Employee Signature</div>

                        <hr>

                    </div>

                    <div class="payslip-signature">

                        <div>Authorized Signature</div>

                        <hr>

                    </div>

                </div>

            `;



            document.getElementById('payslipDocument').innerHTML = payslipHtml;

            document.getElementById('payslipModal').classList.add('active');

        } catch (error) {

            console.error('Failed to load payslip:', error);

            Utils.showToast('Failed to load payslip', 'danger');

        }

    },



    formatComponentName(key) {

        // Convert snake_case to Title Case

        return key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());

    }

};

