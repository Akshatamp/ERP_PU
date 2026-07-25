const Payslips = {

    state: {

        payslips: [],

        departments: [],

        currentUser: null,

        currentEmployee: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        // All relevant roles can access payslips

        if (!['super_admin', 'admin_staff', 'hr_manager', 'accountant', 'faculty', 'hod'].includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        this.bindEvents();

        this.loadInitialData();

    },



    bindEvents() {

        document.getElementById('searchBtn').addEventListener('click', () => this.loadPayslips());

        document.getElementById('employeeSearch').addEventListener('keyup', (e) => {

            if (e.key === 'Enter') this.loadPayslips();

        });



        // Show generate button for HR roles

        const role = Auth.getRole();

        console.log('Current role:', role);

        if (['super_admin', 'hr_manager', 'admin_staff'].includes(role)) {

            const generateBtn = document.getElementById('generatePayslipsBtn');

            const confirmBtn = document.getElementById('generateConfirmBtn');

            if (generateBtn) {

                generateBtn.style.display = 'flex';

                generateBtn.addEventListener('click', () => this.openGenerateModal());

            }

            if (confirmBtn) {

                confirmBtn.addEventListener('click', () => this.generatePayslips());

            }

        }

    },



    async loadInitialData() {

        try {

            // Get current user

            this.state.currentUser = Api.getUser();



            // Get current employee profile for faculty/hod

            const role = Auth.getRole();

            if (['faculty', 'hod'].includes(role) && this.state.currentUser) {

                try {

                    const empResponse = await Api.get('/hr/employees/', { user: this.state.currentUser.id });

                    if (empResponse.results && empResponse.results.length > 0) {

                        this.state.currentEmployee = empResponse.results[0];

                    }

                } catch (e) {

                    console.log('Could not load employee profile:', e);

                }

            }



            // Populate year filter

            const yearSelect = document.getElementById('yearFilter');

            const currentYear = new Date().getFullYear();

            const currentMonth = new Date().getMonth() + 1;

            for (let i = currentYear - 5; i <= currentYear + 1; i++) {

                const option = document.createElement('option');

                option.value = i;

                option.textContent = i;

                yearSelect.appendChild(option);

            }



            // Set default filter to last 3 months for faculty/hod

            if (['faculty', 'hod'].includes(role)) {

                // Calculate 3 months back

                const threeMonthsAgo = new Date();

                threeMonthsAgo.setMonth(threeMonthsAgo.getMonth() - 2); // -2 because current month counts as 1



                if (threeMonthsAgo.getFullYear() !== currentYear) {

                    yearSelect.value = threeMonthsAgo.getFullYear();

                }

            }



            // For generate modal - populate years and departments

            const genYearSelect = document.getElementById('genYear');

            for (let i = currentYear - 2; i <= currentYear + 1; i++) {

                const option = document.createElement('option');

                option.value = i;

                option.textContent = i;

                if (i === currentYear) option.selected = true;

                genYearSelect.appendChild(option);

            }



            // Set current month for generate modal

            document.getElementById('genMonth').value = new Date().getMonth() + 1;



            // Load departments for generate modal

            try {

                const deptResponse = await Api.get('/academic/departments/');

                this.state.departments = deptResponse.results || deptResponse;



                const genDeptSelect = document.getElementById('genDepartment');

                this.state.departments.forEach(dept => {

                    const option = document.createElement('option');

                    option.value = dept.id;

                    option.textContent = Utils.escapeHtml(dept.name);

                    genDeptSelect.appendChild(option);

                });

            } catch (e) {

                console.log('Could not load departments:', e);

            }



            await this.loadPayslips();

        } catch (error) {

            console.error('Failed to load initial data:', error);

        }

    },



    async loadPayslips() {

        const tbody = document.getElementById('payslipsTableBody');

        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">Loading payslips...</td></tr>';



        try {

            const params = { ordering: '-generated_at' };

            const monthFilter = document.getElementById('monthFilter').value;

            const yearFilter = document.getElementById('yearFilter').value;

            const searchQuery = document.getElementById('employeeSearch').value.trim();



            const role = Auth.getRole();



            // For faculty/hod, default to last 3 months if no filter is set

            if (['faculty', 'hod'].includes(role) && !monthFilter && !yearFilter) {

                const today = new Date();

                const threeMonthsAgo = new Date();

                threeMonthsAgo.setMonth(today.getMonth() - 2); // Current month + 2 previous = 3 months total

                params.year__gte = threeMonthsAgo.getFullYear();

                params.month__gte = threeMonthsAgo.getMonth() + 1;

                params.year__lte = today.getFullYear();

                params.month__lte = today.getMonth() + 1;

            } else {

                if (monthFilter) params.month = monthFilter;

                if (yearFilter) params.year = yearFilter;

            }



            // For employee view, filter by their employee ID

            if (['faculty', 'hod'].includes(role) && this.state.currentEmployee) {

                params.employee = this.state.currentEmployee.id;

            }



            const response = await Api.get('/hr/payslips/', params);

            let payslips = response.results || response;



            // Fetch detailed payroll data for each payslip

            let detailedPayslips = [];

            for (const payslip of payslips) {

                try {

                    if (payslip.payroll) {

                        // Use the correct API endpoint (payrolls plural)
                        const payrollResponse = await Api.get(`/hr/payrolls/${payslip.payroll}/`);

                        const detailed = {

                            ...payslip,

                            ...payrollResponse,

                            employee_details: payrollResponse.employee_details || payrollResponse.employee,

                            month: payrollResponse.month,

                            year: payrollResponse.year,

                            earnings: payrollResponse.earnings || {},

                            deductions: payrollResponse.deductions || {},

                            basic_pay: payrollResponse.basic_pay,

                            total_earnings: payrollResponse.total_earnings,

                            total_deductions: payrollResponse.total_deductions,

                            net_salary: payrollResponse.net_salary,

                            status: payrollResponse.status || 'processed'

                        };

                        detailedPayslips.push(detailed);

                    }

                } catch (e) {

                    console.log('Could not load payroll details for payslip:', payslip.id, e);

                }

            }



            // Client-side search filter

            if (searchQuery) {

                const query = searchQuery.toLowerCase();

                detailedPayslips = detailedPayslips.filter(p => {

                    const emp = p.employee_details || {};

                    const user = emp.user_details || {};

                    return (

                        (emp.employee_id && emp.employee_id.toLowerCase().includes(query)) ||

                        (user.first_name && user.first_name.toLowerCase().includes(query)) ||

                        (user.last_name && user.last_name.toLowerCase().includes(query))

                    );

                });

            }



            this.state.payslips = detailedPayslips;

            this.renderPayslips();

        } catch (error) {

            console.error('Failed to load payslips:', error);

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load payslips</td></tr>';

        }

    },



    renderPayslips() {

        const tbody = document.getElementById('payslipsTableBody');



        if (!this.state.payslips || this.state.payslips.length === 0) {

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No payslips found</td></tr>';

            return;

        }



        const monthNames = ['', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];



        tbody.innerHTML = this.state.payslips.map(pay => {

            const emp = pay.employee_details || {};

            const user = emp.user_details || {};

            const earnings = pay.earnings || {};

            const deductions = pay.deductions || {};



            const totalEarnings = Object.values(earnings).reduce((sum, val) => sum + (val || 0), 0);

            const totalDeductions = Object.values(deductions).reduce((sum, val) => sum + (val || 0), 0);



            return `

                <tr>

                    <td>${monthNames[pay.month] || '-'} ${pay.year || '-'}</td>

                    <td>

                        <div class="d-flex align-center gap-2">

                            <div class="user-avatar-sm">${(user.first_name?.[0] || '') + (user.last_name?.[0] || '')}</div>

                            <div>

                                <div class="font-weight-bold">${Utils.escapeHtml(user.first_name || '')} ${Utils.escapeHtml(user.last_name || '')}</div>

                                <div class="text-secondary" style="font-size: 12px;"><code>${Utils.escapeHtml(emp.employee_id || '-')}</code></div>

                            </div>

                        </div>

                    </td>

                    <td>${Utils.escapeHtml(emp.designation_name || '-')}</td>

                    <td>${Utils.formatCurrency(pay.basic_pay)}</td>

                    <td class="text-success">${Utils.formatCurrency(totalEarnings)}</td>

                    <td class="text-danger">${Utils.formatCurrency(totalDeductions)}</td>

                    <td class="font-weight-bold">${Utils.formatCurrency(pay.net_salary)}</td>

                    <td>${this.getStatusBadge(pay.status)}</td>

                    <td>

                        <button class="btn btn-sm btn-primary" onclick="Payslips.viewPayslip('${pay.id}')">

                            <i class="fas fa-eye"></i> View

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



    async viewPayslip(id) {

        try {

            const payslip = this.state.payslips.find(p => String(p.id) === String(id));

            if (!payslip) {

                Utils.showToast('Payslip not found', 'danger');

                return;

            }



            const pay = payslip;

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



            document.getElementById('payslipViewDocument').innerHTML = payslipHtml;

            document.getElementById('payslipViewModal').classList.add('active');

        } catch (error) {

            console.error('Failed to load payslip:', error);

            Utils.showToast('Failed to load payslip', 'danger');

        }

    },



    formatComponentName(key) {

        // Convert snake_case to Title Case

        return key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());

    },



    async downloadPayslip(id) {

        try {

            // Try to get PDF from backend API first

            try {

                const response = await Api.get(`/hr/payslips/${id}/pdf/`, {}, 'blob');



                // Create download link

                const url = window.URL.createObjectURL(response);

                const a = document.createElement('a');

                a.href = url;

                a.download = `payslip_${id}.pdf`;

                document.body.appendChild(a);

                a.click();

                window.URL.revokeObjectURL(url);

                document.body.removeChild(a);



                Utils.showToast('Payslip downloaded successfully', 'success');

                return;

            } catch (apiError) {

                console.log('PDF API not available, using print method:', apiError);

            }



            // Fallback: Open payslip in print mode with only payslip content

            await this.viewPayslip(id);

            setTimeout(() => this.printPayslipOnly(), 500);



        } catch (error) {

            console.error('Failed to download payslip:', error);

            Utils.showToast('Failed to download payslip', 'danger');

        }

    },



    printPayslipOnly() {
        // Get the payslip content
        const payslipContent = document.getElementById('payslipViewDocument').innerHTML;

        // Create a new window for printing
        const printWindow = window.open('', '_blank');
        printWindow.document.write(`
            <!DOCTYPE html>
            <html>
            <head>
                <title>Payslip</title>
                <style>
                    body { font-family: Arial, sans-serif; margin: 20px; }
                    .payslip-company-header { text-align: center; margin-bottom: 20px; }
                    .payslip-company-header h1 { margin: 0; color: #2563EB; }
                    .payslip-company-header h2 { margin: 5px 0 0; color: #64748B; font-size: 16px; }
                    .payslip-title { text-align: center; font-size: 18px; font-weight: bold; margin: 15px 0; letter-spacing: 3px; }
                    .payslip-emp-info { margin-bottom: 15px; border: 1px solid #E2E8F0; padding: 10px; }
                    .payslip-emp-info div { margin: 5px 0; }
                    .payslip-table { width: 100%; border-collapse: collapse; margin: 10px 0; }
                    .payslip-table th { background: #2563EB; color: #fff; padding: 8px; text-align: left; }
                    .payslip-table td { padding: 6px 8px; border-bottom: 1px solid #E2E8F0; }
                    .payslip-table tfoot td { font-weight: bold; border-top: 2px solid #334155; }
                    .right { text-align: right; }
                    .payslip-net-pay { text-align: center; font-size: 18px; font-weight: bold; margin: 20px 0; padding: 12px; background: #e8f0fe; }
                    .payslip-footer { margin-top: 30px; display: flex; justify-content: space-between; }
                    .payslip-signature { text-align: center; width: 200px; }
                    .payslip-signature hr { margin-top: 40px; border: none; border-top: 1px solid #334155; }
                    @media print { body { margin: 0; } }
                </style>
            </head>
            <body>
                ${payslipContent}
            </body>
            </html>
        `);
        printWindow.document.close();
        printWindow.print();
        printWindow.close();
    },



    openGenerateModal() {
        document.getElementById('generatePayslipsModal').classList.add('active');
    },



    async generatePayslips() {
        console.log('generatePayslips called');

        const month = document.getElementById('genMonth').value;

        const year = document.getElementById('genYear').value;

        const department = document.getElementById('genDepartment').value;



        if (!month || !year) {

            Utils.showToast('Please select month and year', 'warning');

            return;

        }



        const btn = document.getElementById('generateConfirmBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';



        try {

            // First, get finalized payroll entries

            const params = { month, year };

            if (department) params.department = department;



            const response = await Api.get('/hr/payrolls/', params);

            const payrolls = response.results || response;



            if (payrolls.length === 0) {

                Utils.showToast('No processed or paid payroll entries found for the selected period', 'warning');

                return;

            }

            const finalizedPayrolls = payrolls.filter(p => ['processed', 'paid'].includes(p.status));

            if (finalizedPayrolls.length === 0) {

                Utils.showToast('No processed or paid payroll entries found for the selected period', 'warning');

                return;

            }



            // Generate payslips

            await Api.post('/hr/payslips/generate/', {

                payroll_ids: finalizedPayrolls.map(p => p.id)

            });



            Utils.showToast(`Payslips generated for ${finalizedPayrolls.length} employees`, 'success');

            document.getElementById('generatePayslipsModal').classList.remove('active');

            await this.loadPayslips();

        } catch (error) {
            console.error('Failed to generate payslips:', error);
            const errorMsg = error.data?.detail || error.message || 'Unknown error';
            Utils.showToast('Failed to generate payslips: ' + errorMsg, 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Generate';

        }

    }

};

