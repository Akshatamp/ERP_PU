const FeeReports = {

    state: {

        academicYears: [],

        departments: [],

        reportData: null,

        chartInstances: {},

        transactions: [],

        currentPage: 1,

        totalPages: 1,

        totalCount: 0,

        scienceDepartmentId: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        if (!['super_admin', 'admin_staff', 'accountant', 'principal'].includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        this.bindEvents();

        this.loadFilters();

    },



    bindEvents() {

        const generateBtn = document.getElementById('generateReportBtn');
        if (generateBtn) {
            generateBtn.addEventListener('click', () => this.generateReport());
        }

        const prevBtn = document.getElementById('prevPageBtn');
        if (prevBtn) {
            prevBtn.addEventListener('click', () => this.goToPage(this.state.currentPage - 1));
        }

        const nextBtn = document.getElementById('nextPageBtn');
        if (nextBtn) {
            nextBtn.addEventListener('click', () => this.goToPage(this.state.currentPage + 1));
        }

        const searchInput = document.getElementById('transactionSearch');
        if (searchInput) {
            searchInput.addEventListener('input', (e) => this.handleSearch(e.target.value));
        }

        const exportBtn = document.getElementById('exportBtn');
        if (exportBtn) {
            exportBtn.addEventListener('click', () => this.exportTransactions());
        }

    },



    async loadFilters() {

        try {

            // Academic Years

            const ayResponse = await Api.get('/academic/academic-years/');

            this.state.academicYears = ayResponse.results || ayResponse;

            const aySelect = document.getElementById('academicYearFilter');

            aySelect.innerHTML = '<option value="">Academic Year</option>';

            this.state.academicYears.forEach(ay => {

                const option = document.createElement('option');

                option.value = ay.id;

                option.textContent = Utils.escapeHtml(ay.year);

                if (ay.is_current) option.selected = true;

                aySelect.appendChild(option);

            });



            // Departments

            const deptResponse = await Api.get('/academic/departments/');

            this.state.departments = deptResponse.results || deptResponse;

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
            }

            const deptSelect = document.getElementById('departmentFilter');

            deptSelect.innerHTML = '<option value="">Department</option>';

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                deptSelect.appendChild(option);

            });

            // Set Science as default
            if (scienceDept) {
                deptSelect.value = scienceDept.id;
            }



            document.getElementById('emptyState').style.display = 'flex';

        } catch (error) {

            console.error('Failed to load filters:', error);

        }

    },



    async generateReport() {

        const emptyState = document.getElementById('emptyState');
        if (emptyState) emptyState.style.display = 'none';

        const reportContent = document.getElementById('reportContent');
        if (reportContent) reportContent.style.display = 'none';

        const loadingState = document.getElementById('loadingState');
        if (loadingState) loadingState.style.display = 'block';



        try {

            const params = {};

            const ayFilter = document.getElementById('academicYearFilter').value;

            const deptFilter = document.getElementById('departmentFilter').value;

            const fromDate = document.getElementById('fromDate').value;

            const toDate = document.getElementById('toDate').value;



            if (ayFilter) params.academic_year_id = ayFilter;

            if (deptFilter) params.department_id = deptFilter;

            if (fromDate) params.from_date = fromDate;

            if (toDate) params.to_date = toDate;

            params.report_type =
                document.getElementById("reportTypeFilter").value;

            const payment =
                document.getElementById("paymentModeFilter").value;

            if(payment)
                params.payment_mode = payment;


            const response = await Api.get('/fees/fee-payments/revenue-report/', params);

            this.state.reportData = response;

            // Also fetch transactions
            await this.loadTransactions(params);

            this.renderReport();

        } catch (error) {

            Utils.showToast('Failed to generate report', 'danger');

            const loadingState = document.getElementById('loadingState');
            if (loadingState) loadingState.style.display = 'none';

            const emptyState = document.getElementById('emptyState');
            if (emptyState) emptyState.style.display = 'flex';

        }

    },



    renderReport() {

        const data = this.state.reportData;

        if (!data) return;



        document.getElementById('loadingState').style.display = 'none';

        document.getElementById('reportContent').style.display = 'block';



        // Update summary cards

        const totalRevenue = data.total_revenue || 0;

        const totalRefunded = data.total_refunded || 0;
        
        const netRevenue = data.net_revenue || (totalRevenue - totalRefunded);
        
        const totalTransactions = data.total_transactions || 0;



        document.getElementById('totalRevenue').textContent = Utils.formatCurrency(totalRevenue);

        document.getElementById('totalRefunded').textContent = Utils.formatCurrency(totalRefunded);

        document.getElementById('netRevenue').textContent = Utils.formatCurrency(netRevenue);

        document.getElementById('totalTransactions').textContent = Utils.formatNumber(totalTransactions);



        // Payment mode breakdown

        const paymentModes = {};

        (data.payment_mode_breakdown || []).forEach(item => {paymentModes[item.payment_mode] = Number(item.total);});

        document.getElementById('cashRevenue').textContent = Utils.formatCurrency(paymentModes.cash || 0);

        document.getElementById('onlineRevenue').textContent = Utils.formatCurrency(paymentModes.online || 0);

        document.getElementById('upiRevenue').textContent = Utils.formatCurrency(paymentModes.upi || 0);

        document.getElementById('chequeRevenue').textContent = Utils.formatCurrency((paymentModes.cheque || 0) + (paymentModes.dd || 0));



        // Revenue trend chart

        const monthlyRevenue = {};

        (data.revenue_by_month || []).forEach(item => {const d = new Date(item.month); const key = d.toISOString().slice(0,7); monthlyRevenue[key] = Number(item.total);});

        const months = Object.keys(monthlyRevenue).sort();

        const monthLabels = months.map(m => {

            const [year, month] = m.split('-');

            const date = new Date(year, month - 1);

            return date.toLocaleDateString('en-IN', { month: 'short', year: '2-digit' });

        });

        const monthData = months.map(m => monthlyRevenue[m] || 0);

        this.buildLineChart('revenueTrendChart', monthLabels, monthData, 'Revenue (₹)');



        // Program revenue chart

        const componentRevenue = data.by_component || [];

        const programLabels = componentRevenue.map(
            c => c.fee_assignment__fee_structure__fee_component__name
        );

        const programData = componentRevenue.map(
            c => Number(c.total)
        );

        const programColors = componentRevenue.map((_, i) => {
            const colors = [
                '#2563EB',
                '#14B8A6',
                '#F59E0B',
                '#EF4444',
                '#1D4ED8',
                '#06B6D4'
            ];
            return colors[i % colors.length];
        });

        this.buildBarChart('programRevenueChart', programLabels, programData, 'Revenue (₹)', programColors);

        // Merge refunds into transactions
        if (data.refund_transactions && data.refund_transactions.length > 0) {
            const refundRows = data.refund_transactions.map(r => ({
                _type: 'refund',
                receipt_number: r.payment_receipt || '-',
                student_name: r.student_name || '-',
                component_name: r.component_name || '-',
                amount_paid: -Math.abs(parseFloat(r.refund_amount || 0)),
                payment_mode: (r.refund_mode || '').replace(/_/g, ' '),
                transaction_id: 'REF#' + r.id,
                payment_date: r.created_at,
                status: r.status
            }));
            this.state.transactions = [...refundRows, ...this.state.transactions].sort((a, b) => {
                const dateA = a.payment_date ? new Date(a.payment_date) : new Date(0);
                const dateB = b.payment_date ? new Date(b.payment_date) : new Date(0);
                return dateB - dateA;
            });
            this.renderTransactions();
        }

    },



    buildLineChart(canvasId, labels, data, label) {

        if (this.state.chartInstances[canvasId]) {

            this.state.chartInstances[canvasId].destroy();

        }



        const ctx = document.getElementById(canvasId)?.getContext('2d');

        if (!ctx) return;



        this.state.chartInstances[canvasId] = new Chart(ctx, {

            type: 'line',

            data: {

                labels,

                datasets: [{

                    label,

                    data,

                    borderColor: '#2563EB',

                    backgroundColor: '#2563EB20',

                    fill: true,

                    tension: 0.4,

                    borderWidth: 2,

                    pointRadius: 4,

                    pointBackgroundColor: '#2563EB'

                }]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                scales: {

                    y: {

                        beginAtZero: true,

                        grid: { color: '#f0f0f0' },

                        ticks: {

                            callback: (value) => '₹' + value.toLocaleString('en-IN')

                        }

                    },

                    x: { grid: { display: false } }

                },

                plugins: {

                    legend: { display: false }

                }

            }

        });

    },



    buildBarChart(canvasId, labels, data, label, colors) {

        if (this.state.chartInstances[canvasId]) {

            this.state.chartInstances[canvasId].destroy();

        }



        const ctx = document.getElementById(canvasId)?.getContext('2d');

        if (!ctx) return;



        this.state.chartInstances[canvasId] = new Chart(ctx, {

            type: 'bar',

            data: {

                labels,

                datasets: [{

                    label,

                    data,

                    backgroundColor: colors,

                    borderRadius: 6,

                    borderSkipped: false

                }]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                scales: {

                    y: {

                        beginAtZero: true,

                        grid: { color: '#f0f0f0' },

                        ticks: {

                            callback: (value) => '₹' + value.toLocaleString('en-IN')

                        }

                    },

                    x: { grid: { display: false } }

                },

                plugins: {

                    legend: { display: false }

                }

            }

        });

    },



    // Transaction Methods

    async loadTransactions(params = {}) {

        try {

            // Use only parameters supported by the fee-payments endpoint
            const apiParams = {};

            // Only pass supported filters
            if (params.payment_mode) apiParams.payment_mode = params.payment_mode;
            if (params.student) apiParams.student = params.student;
            if (params.fee_assignment) apiParams.fee_assignment = params.fee_assignment;
            if (params.status) apiParams.status = params.status;

            // Always start from page 1 for new filters
            apiParams.page = 1;

            const response = await Api.get('/fees/fee-payments/', apiParams);

            this.state.transactions = response.results || [];

            this.state.currentPage = 1;

            this.state.totalPages = Math.ceil((response.count || 0) / (response.results?.length || 10));

            this.state.totalCount = response.count || 0;

            this.renderTransactions();

        } catch (error) {

            console.error('Failed to load transactions:', error);
            Utils.showToast('Failed to load transactions', 'danger');

        }

    },



    renderTransactions(transactions = null) {

        const tbody = document.getElementById('transactionsTableBody');

        const data = transactions || this.state.transactions;



        if (!data || data.length === 0) {

            if (tbody) {
                tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary" style="padding: 40px;">No transactions found</td></tr>';
            }

            const paginationContainer = document.getElementById('paginationContainer');

            if (paginationContainer) paginationContainer.style.display = 'none';

            return;

        }



        tbody.innerHTML = data.map(t => {

            const isRefund = t._type === 'refund';

            const statusClass = isRefund ? (
                t.status === 'processed' ? 'success' :
                t.status === 'approved' ? 'info' :
                t.status === 'rejected' ? 'danger' : 'warning'
            ) : (t.status === 'successful' ? 'success' : 'danger');

            const paymentModeIcon = isRefund ? '<i class="fas fa-undo"></i>' : this.getPaymentModeIcon(t.payment_mode);

            const amountClass = isRefund ? 'amount-negative' : 'amount-positive';

            const rowClass = isRefund ? 'refund-row' : '';

            const paymentModeClass = this.getPaymentModeClass(t.payment_mode);



            return `

                <tr class="${rowClass}">

                    <td><span class="receipt-number">${Utils.escapeHtml(t.receipt_number || '-')}</span></td>

                    <td>

                        <div style="font-weight: 500;">${Utils.escapeHtml(t.student_name || '-')}</div>

                    </td>

                    <td>

                        <div style="font-size: 13px;">${Utils.escapeHtml(t.component_name || '-')}</div>

                    </td>

                    <td class="${amountClass}">${Utils.formatCurrency(t.amount_paid || 0)}</td>

                    <td>

                        <span class="payment-mode-badge ${paymentModeClass}">

                            ${paymentModeIcon}

                            ${Utils.escapeHtml((t.payment_mode || '-').replace(/_/g, ' '))}

                        </span>

                    </td>

                    <td><span class="transaction-id">${t.payment_mode === 'cash' ? '-' : Utils.escapeHtml(t.transaction_id || t.receipt_number || '-')}</span></td>

                    <td>${Utils.formatDate(t.payment_date)}</td>

                    <td><span class="status-badge status-${statusClass}">${Utils.escapeHtml(t.status)}</span></td>

                </tr>

            `;

        }).join('');



        // Show transactions card when data exists

        const transactionsCard = document.getElementById('transactionsCard');

        if (transactionsCard) {

            transactionsCard.style.display = data.length > 0 ? 'block' : 'none';

        }



        // Update pagination

        this.updatePagination();

    },



    getPaymentModeIcon(mode) {

        const icons = {

            'cash': '<i class="fas fa-money-bill-wave"></i>',

            'online': '<i class="fas fa-credit-card"></i>',

            'upi': '<i class="fas fa-mobile-alt"></i>',

            'cheque': '<i class="fas fa-file-invoice-dollar"></i>',

            'dd': '<i class="fas fa-file-invoice"></i>',

            'bank_transfer': '<i class="fas fa-university"></i>'

        };

        return icons[mode] || '<i class="fas fa-payment"></i>';

    },



    getPaymentModeClass(mode) {

        const classes = {

            'cash': 'payment-mode-cash',

            'online': 'payment-mode-online',

            'upi': 'payment-mode-upi',

            'cheque': 'payment-mode-cheque',

            'dd': 'payment-mode-dd',

            'bank_transfer': 'payment-mode-bank_transfer'

        };

        return classes[mode] || 'payment-mode-cash';

    },



    updatePagination() {

        const container = document.getElementById('paginationContainer');



        if (!container) return;



        if (this.state.totalPages <= 1) {

            container.style.display = 'none';

            return;

        }



        const prevBtn = document.getElementById('prevPageBtn');

        const nextBtn = document.getElementById('nextPageBtn');

        const pageInfo = document.getElementById('paginationInfo');



        if (!prevBtn || !nextBtn || !pageInfo) return;



        container.style.display = 'flex';



        pageInfo.textContent = `Page ${this.state.currentPage} of ${this.state.totalPages} (${this.state.totalCount} total)`;



        prevBtn.disabled = this.state.currentPage <= 1;

        nextBtn.disabled = this.state.currentPage >= this.state.totalPages;

    },



    async goToPage(page) {

        if (page < 1 || page > this.state.totalPages) return;



        try {

            const params = this.buildQueryParams();

            params.page = page;



            const response = await Api.get('/fees/fee-payments/', params);



            this.state.transactions = response.results || [];

            this.state.currentPage = page;



            this.renderTransactions();

        } catch (error) {

            Utils.showToast('Failed to load transactions', 'danger');

        }

    },



    buildQueryParams() {

        const params = {};



        const ayFilter = document.getElementById('academicYearFilter').value;

        const deptFilter = document.getElementById('departmentFilter').value;

        const fromDate = document.getElementById('fromDate').value;

        const toDate = document.getElementById('toDate').value;

        const paymentMode = document.getElementById('paymentModeFilter').value;



        // Only use parameters supported by the fee-payments endpoint
        // The API supports: student, fee_assignment, payment_mode, status

        if (paymentMode) params.payment_mode = paymentMode;



        // Note: Date filters and department filters are not directly supported
        // by the fee-payments endpoint. If needed, we would need to extend the API.

        return params;

    },



    handleSearch(query) {

        if (!query) {

            this.renderTransactions();

            return;

        }



        const filtered = this.state.transactions.filter(t => {

            const searchStr = query.toLowerCase();

            return (

                (t.student_name || '').toLowerCase().includes(searchStr) ||

                (t.receipt_number || '').toLowerCase().includes(searchStr) ||

                (t.transaction_id || '').toLowerCase().includes(searchStr)

            );

        });



        this.renderTransactions(filtered);

    },



    exportTransactions() {

        if (!this.state.transactions || this.state.transactions.length === 0) {

            Utils.showToast('No transactions to export', 'warning');

            return;

        }



        // Create CSV content

        const headers = ['Receipt No', 'Student', 'Fee Component', 'Amount', 'Payment Mode', 'Transaction ID', 'Date', 'Status'];



        const rows = this.state.transactions.map(t => [

            t.receipt_number || '',

            t.student_name || '',

            t.component_name || '',

            t.amount_paid || '',

            t.payment_mode || '',

            t.payment_mode === 'cash' ? '' : (t.transaction_id || ''),

            t.payment_date ? Utils.formatDate(t.payment_date) : '',

            t.status || ''

        ]);



        const csvContent = [

            headers.join(','),

            ...rows.map(row => row.map(cell => `"${cell}"`).join(','))

        ].join('\n');



        // Create download link

        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });

        const link = document.createElement('a');

        const url = URL.createObjectURL(blob);



        link.setAttribute('href', url);

        link.setAttribute('download', `fee-transactions-${new Date().toISOString().slice(0, 10)}.csv`);

        link.style.visibility = 'hidden';



        document.body.appendChild(link);

        link.click();

        document.body.removeChild(link);



        Utils.showToast('Exported successfully', 'success');

    }

};