const FeeCollection = {

    state: {

        currentStudent: null,

        studentSummary: null,

        feeAssignments: [],

        paymentHistory: [],

        maxPaymentAmount: null,

        selectedFeeYear: 1,

        totalAssignedAmount: 0,

        totalDueAmount: 0,

        latestNotificationId: null,

        sendingReceipt: false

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

    },



    bindEvents() {

        // Search button click handler
        document.getElementById('searchStudentBtn').addEventListener('click', () => this.searchStudent());

        document.getElementById('studentSearchInput').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                this.searchStudent();
                this.hideSuggestions();
            }
        });

        // Autocomplete functionality
        const searchInput = document.getElementById('studentSearchInput');
        let debounceTimer;

        searchInput.addEventListener('input', (e) => {
            clearTimeout(debounceTimer);
            const query = e.target.value.trim();
            console.log('Input event:', query);

            if (query.length < 2) {
                this.hideSuggestions();
                return;
            }

            debounceTimer = setTimeout(() => {
                console.log('Fetching suggestions for:', query);
                this.fetchSuggestions(query);
            }, 300);
        });

        searchInput.addEventListener('focus', () => {
            const query = searchInput.value.trim();
            if (query.length >= 2) {
                console.log('Focus - fetching suggestions for:', query);
                this.fetchSuggestions(query);
            }
        });

        // Hide suggestions when clicking outside
        document.addEventListener('click', (e) => {
            const suggestionsContainer = document.getElementById('searchSuggestions');
            if (suggestionsContainer && !suggestionsContainer.contains(e.target) && e.target !== searchInput) {
                this.hideSuggestions();
            }
        });



        // Collect Payment

        document.getElementById('collectPaymentBtn').addEventListener('click', () => this.openCollectPaymentModal());

        document.getElementById('collectModalClose').addEventListener('click', () => this.closeCollectPaymentModal());

        document.getElementById('paymentCancelBtn').addEventListener('click', () => this.closeCollectPaymentModal());

        document.getElementById('collectPaymentModal').addEventListener('click', (e) => {

            if (e.target.id === 'collectPaymentModal') this.closeCollectPaymentModal();

        });

        document.getElementById('paymentSubmitBtn').addEventListener('click', () => this.submitPayment());



        // Payment form validation - removed as new implementation uses multiple fee components
        // document.getElementById('paymentAmount').addEventListener('input', (e) => {
        //     const amount = parseFloat(e.target.value) || 0;
        //     const maxAmount = this.state.maxPaymentAmount || 0;
        //     const error = document.getElementById('amountError');
        //     const submitBtn = document.getElementById('paymentSubmitBtn');
        //     if (amount > maxAmount) {
        //         error.style.display = 'block';
        //         error.textContent = `Maximum payable amount is ${Utils.formatCurrency(maxAmount)}`;
        //         submitBtn.disabled = true;
        //     } else {
        //         error.style.display = 'none';
        //         submitBtn.disabled = false;
        //     }
        // });



        // Payment assignment change - removed as new implementation uses multiple fee components
        // document.getElementById('paymentAssignment').addEventListener('change', (e) => {
        //     const assignment = this.state.feeAssignments.find(a => String(a.id) === String(e.target.value));
        //     if (assignment) {
        //         const finalAmount = parseFloat(assignment.amount) || 0;
        //         const paidAmount = parseFloat(assignment.paid_amount) || 0;
        //         const dueAmount = finalAmount - paidAmount;
        //         document.getElementById('paymentAmountDue').value = Utils.formatCurrency(dueAmount);
        //         document.getElementById('paymentAmount').max = dueAmount;
        //         document.getElementById('paymentAmount').value = dueAmount;
        //         this.state.maxPaymentAmount = dueAmount;
        //     }
        // });



        // View Receipt

        document.getElementById('viewReceiptBtn').addEventListener('click', () => this.viewLatestReceipt());

        // Send WhatsApp Receipt (button-driven payment receipt WhatsApp)
        document.getElementById('sendWhatsAppReceiptBtn').addEventListener('click', () => this.sendReceiptWhatsApp());

        // Year 1 / Year 2 toggle beside the Fee Breakdown list
        document.querySelectorAll('#collectionFeeYearToggle button[data-fee-year]').forEach(btn => {
            btn.addEventListener('click', () => {
                this.state.selectedFeeYear = parseInt(btn.dataset.feeYear) || 1;
                this.updateCollectionYearToggleButtons();
                if (this.state.studentSummary) {
                    this.renderStudentSummary();
                }
            });
        });



        // Receipt Modal

        document.getElementById('receiptModalClose').addEventListener('click', () => this.closeReceiptModal());

        document.getElementById('receiptCloseBtn').addEventListener('click', () => this.closeReceiptModal());

        document.getElementById('printReceiptBtn').addEventListener('click', () => {
            this.printReceipt();
        });

        document.getElementById('receiptModal').addEventListener('click', (e) => {

            if (e.target.id === 'receiptModal') this.closeReceiptModal();

        });

    },



    async fetchSuggestions(query) {
        console.log('fetchSuggestions called with:', query);
        try {
            const response = await Api.get('/student/students/', { search: query });
            console.log('API response:', response);
            const students = response?.results || response || [];
            console.log('Students found:', students.length);

            if (students.length > 0) {
                this.renderSuggestions(students);
            } else {
                this.hideSuggestions();
            }
        } catch (error) {
            console.error('Failed to fetch suggestions:', error);
            this.hideSuggestions();
        }
    },

    renderSuggestions(students) {
        const container = document.getElementById('searchSuggestions');
        const searchInput = document.getElementById('studentSearchInput');
        console.log('renderSuggestions called, container:', container);
        console.log('Students data:', students);

        if (!students || students.length === 0) {
            this.hideSuggestions();
            return;
        }

        const html = students.map(student => {
            const displayName = `${student.first_name || ''} ${student.last_name || ''}`.trim();
            const rollNumber = student.roll_number || student.student_id || '';
            const program = student.program_name || '';

            return `
                <div class="suggestion-item" data-student-id="${student.id}">
                    <div class="suggestion-name">${Utils.escapeHtml(displayName)}</div>
                    <div class="suggestion-details">
                        <span class="suggestion-roll">${Utils.escapeHtml(rollNumber)}</span>
                        ${program ? `<span class="suggestion-program">${Utils.escapeHtml(program)}</span>` : ''}
                    </div>
                </div>
            `;
        }).join('');

        console.log('Generated HTML:', html);
        container.innerHTML = html;

        // Get search input position for fixed positioning
        const inputRect = searchInput.getBoundingClientRect();
        const inputWidth = inputRect.width;
        const dropdownWidth = Math.min(Math.max(inputWidth, 300), 600); // Min 300px, Max 600px

        // Force display with inline styles using fixed positioning
        container.style.cssText = `
            display: block !important;
            visibility: visible !important;
            opacity: 1 !important;
            position: fixed !important;
            z-index: 99999 !important;
            background: #ffffff !important;
            width: ${dropdownWidth}px !important;
            min-width: 300px !important;
            max-width: 600px !important;
            top: ${inputRect.bottom + 8}px !important;
            left: ${inputRect.left}px !important;
        `;

        console.log('Suggestions rendered with forced styles');
        console.log('Container HTML:', container.innerHTML.length, 'characters');
        console.log('Container offsetHeight:', container.offsetHeight);
        console.log('Container offsetWidth:', container.offsetWidth);

        // Add click handlers to suggestions
        const items = container.querySelectorAll('.suggestion-item');
        console.log('Found suggestion items:', items.length);
        items.forEach(item => {
            item.addEventListener('click', () => {
                const studentId = item.dataset.studentId;
                const student = students.find(s => String(s.id) === String(studentId));
                if (student) {
                    this.selectStudent(student);
                }
                this.hideSuggestions();
            });
        });
    },

    hideSuggestions() {
        const container = document.getElementById('searchSuggestions');
        if (container) {
            container.style.display = 'none';
            container.innerHTML = '';
            console.log('Suggestions hidden');
        }
    },

    selectStudent(student) {
        console.log('FeeCollection - selectStudent called with:', student);
        console.log('Student ID:', student.id);
        console.log('Student keys:', Object.keys(student));
        this.state.currentStudent = student;
        this.loadStudentSummary();
    },

    async searchStudent() {

        const searchInput = document.getElementById('studentSearchInput').value.trim();

        if (!searchInput) {

            Utils.showToast('Please enter student ID or roll number', 'warning');

            return;

        }

        try {

            let studentData = null;

            try {

                studentData = await Api.get('/student/students/', { roll_number: searchInput, search: searchInput });

            } catch (e) {

                console.error('Student search error:', e);

            }



            const students = studentData?.results || studentData || [];

            if (students.length === 0) {

                Utils.showToast('Student not found', 'danger');

                document.getElementById('studentDuePanel').style.display = 'none';

                return;

            }



            this.state.currentStudent = students[0];

            await this.loadStudentSummary();

        } catch (error) {

            Utils.showToast('Failed to find student', 'danger');

        }

    },



    async loadStudentSummary() {

        if (!this.state.currentStudent) return;



        try {

            const response = await Api.get('/fees/fee-payments/student-summary/', {

                student_id: this.state.currentStudent.id
            });

            this.state.studentSummary = response;

            // Show WhatsApp button as disabled until a payment produces a
            // notification. Reveal it first so a later render failure can
            // never prevent it from appearing once a student is loaded.
            const whatsappBtn = document.getElementById('sendWhatsAppReceiptBtn');
            if (whatsappBtn) {
                whatsappBtn.style.display = 'inline-flex';
            }

            // Default the year toggle to the student's current year
            this.state.selectedFeeYear = parseInt(response.current_year_number) || 1;
            this.updateCollectionYearToggleButtons();

            this.renderStudentSummary();

            document.getElementById('studentDuePanel').style.display = 'block';

            // Add class to body to indicate student data is loaded for print
            document.body.classList.add('student-data-loaded');

            // Remove print-hidden class from panel
            document.getElementById('studentDuePanel').classList.remove('print-hidden');

        } catch (error) {

            Utils.showToast('Failed to load student summary', 'danger');

        }

    },



    updateCollectionYearToggleButtons() {
        document.querySelectorAll('#collectionFeeYearToggle button[data-fee-year]').forEach(btn => {
            const isActive = parseInt(btn.dataset.feeYear) === this.state.selectedFeeYear;
            btn.classList.toggle('btn-primary', isActive);
            btn.classList.toggle('btn-secondary', !isActive);
        });
    },

    getYearAssignments() {
        // Assignments scoped to the year selected in the Year 1 / Year 2 toggle
        return (this.state.feeAssignments || []).filter(
            a => parseInt(a.year_number) === this.state.selectedFeeYear
        );
    },

    renderSummaryCards(summary) {
        // Cards follow the Year 1 / Year 2 toggle using per-year stats from
        // the API; falls back to all-years totals when year_stats is absent
        const yearStatsMap = (summary.year_stats && typeof summary.year_stats === 'object') ? summary.year_stats : null;
        const yearStats = yearStatsMap ? yearStatsMap[String(this.state.selectedFeeYear)] : null;

        let totalAssigned, totalPaid, totalBalance, totalRefunded;

        if (yearStatsMap) {
            // Per-year stats available - a year with no data simply shows zeros
            totalAssigned = parseFloat(yearStats?.total_assigned) || 0;
            totalPaid = parseFloat(yearStats?.total_paid) || 0;
            totalRefunded = parseFloat(yearStats?.total_refunded) || 0;
            totalBalance = (yearStats && yearStats.total_balance !== undefined)
                ? parseFloat(yearStats.total_balance)
                : totalAssigned - totalPaid;
        } else {
            const feeBreakdown = summary.fee_breakdown || {};
            const currentYearAssigned = parseFloat(feeBreakdown.current_year_assigned) || 0;
            const previousYearPending = parseFloat(feeBreakdown.previous_pending) || 0;

            totalPaid = parseFloat(summary.total_paid) || 0;
            totalRefunded = parseFloat(summary.total_refunded) || 0;
            totalBalance = summary.total_balance !== undefined
                ? parseFloat(summary.total_balance)
                : previousYearPending + currentYearAssigned;
            totalAssigned = currentYearAssigned;
        }

        document.getElementById('collTotalAssigned').textContent = Utils.formatCurrency(totalAssigned);
        document.getElementById('collTotalPaid').textContent = Utils.formatCurrency(totalPaid);
        document.getElementById('collTotalBalance').textContent = Utils.formatCurrency(totalBalance);

        // Store totals for payment validation: the minimum payment is
        // 25% (total / 4) of the selected year's PENDING balance (Total Due),
        // so it shrinks as installments are paid
        this.state.totalAssignedAmount = totalAssigned;
        this.state.totalDueAmount = totalBalance;

        const assignedLabelEl = document.getElementById('collTotalAssignedLabel');
        if (assignedLabelEl) {
            assignedLabelEl.textContent = `Total Assigned (Year ${this.state.selectedFeeYear})`;
        }
    },

    renderStudentSummary() {

        const summary = this.state.studentSummary;

        const student = this.state.currentStudent;

        console.log('FeeCollection - renderStudentSummary student:', student);
        console.log('FeeCollection - student fields:', Object.keys(student || {}));



        // Populate student info header
        if (student) {
            document.getElementById('studentName').textContent = `${student.first_name || ''} ${student.last_name || ''}`.trim() || '-';
            document.getElementById('studentId').textContent = student.student_id || '-';
            document.getElementById('rollNumber').textContent = student.roll_number || '-';
            document.getElementById('program').textContent = student.program_name || '-';
            const yearElem = document.getElementById('year');
            if (yearElem) {
                yearElem.textContent = student.current_year_name || student.current_semester_name || '-';
            }
        }

        this.renderSummaryCards(summary);

        // Store all assignments first - getYearAssignments() scopes them to
        // the year selected in the Year 1 / Year 2 toggle
        this.state.feeAssignments = summary.fee_assignments || [];

        // Render fee breakdown for the selected fee year only
        const breakdownList = document.getElementById('feeBreakdownList');

        const assignments = this.getYearAssignments();



        if (assignments.length === 0) {

            breakdownList.innerHTML = `<p class="text-center text-secondary">No fee assignments found for Year ${this.state.selectedFeeYear}</p>`;

            document.getElementById('collectPaymentBtn').style.display = 'none';

        } else {

            let html = '';



            assignments.forEach(assignment => {

                const finalAmount = parseFloat(assignment.amount) || 0;

                const paidAmount = parseFloat(assignment.paid_amount) || 0;

                const concession = parseFloat(assignment.concession_amount) || 0;

                const originalAmount = finalAmount + concession; // Original amount before concession

                const balance = finalAmount - paidAmount;

                const status = balance <= 0 ? 'paid' : paidAmount > 0 ? 'partial' : 'pending';

                const concessionReason = assignment.concession_reason || assignment.remark || '';



                html += `

                    <div class="fee-breakdown-item">

                        <div class="fee-breakdown-item-left">

                            <div>

                                <strong>${Utils.escapeHtml(assignment.component_name || assignment.fee_component_name || 'Fee')}</strong>

                                ${assignment.due_date ? `<br><small class="text-secondary">Due: ${Utils.formatDate(assignment.due_date)}</small>` : ''}

                                ${concession > 0 ? `

                                    <div class="concession-info">

                                        <small class="text-success">

                                            <i class="fas fa-tag"></i> Concession: ${Utils.formatCurrency(concession)}

                                            ${concessionReason ? `<span>- ${Utils.escapeHtml(concessionReason)}</span>` : ''}

                                        </small>

                                    </div>

                                ` : ''}

                            </div>

                        </div>

                        <div class="text-right">

                            <div>

                                ${concession > 0 ? `

                                    <small class="text-secondary text-line-through">${Utils.formatCurrency(originalAmount)}</small><br>

                                    <span class="text-success">${Utils.formatCurrency(finalAmount)}</span>

                                ` : `Total: ${Utils.formatCurrency(finalAmount)}`}

                            </div>

                            <small class="${status === 'paid' ? 'text-success' : status === 'partial' ? 'text-warning' : 'text-danger'}">

                                ${status === 'paid' ? 'Paid' : status === 'partial' ? 'Partially Paid' : 'Pending'} (${Utils.formatCurrency(paidAmount)})

                            </small>

                            ${balance > 0 ? `<br><strong class="text-danger">Due: ${Utils.formatCurrency(balance)}</strong>` : ''}

                        </div>

                    </div>

                `;

            });



            // Balance shown under the components reflects the selected year only
            const yearBalance = assignments.reduce(
                (sum, a) => sum + (parseFloat(a.amount) || 0) - (parseFloat(a.paid_amount) || 0), 0
            );

            html += `

                <div class="fee-breakdown-item">

                    <span><strong>Total Balance (Year ${this.state.selectedFeeYear})</strong></span>

                    <span class="${yearBalance > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(yearBalance)}</strong></span>

                </div>

            `;



            breakdownList.innerHTML = html;



            // Show collect button only if there's a due amount

            const hasDue = assignments.some(a => {

                const finalAmount = parseFloat(a.amount) || 0;

                const paidAmount = parseFloat(a.paid_amount) || 0;

                return finalAmount > paidAmount;

            });

            document.getElementById('collectPaymentBtn').style.display = hasDue ? 'inline-flex' : 'none';

        }



        // Render Payment History

        this.renderPaymentHistory();

    },



    renderPaymentHistory() {

        const container = document.getElementById('paymentHistoryContainer');

        // Follow the Year 1 / Year 2 toggle - only show payments belonging
        // to the selected course year (payments without a year are kept)
        const allPayments = this.state.studentSummary?.payments || [];

        const payments = allPayments.filter(p =>

            p.year_number == null || parseInt(p.year_number) === this.state.selectedFeeYear

        );



        if (payments.length === 0) {

            container.innerHTML = `<p class="text-center text-secondary">No payment history found for Year ${this.state.selectedFeeYear}</p>`;

            document.getElementById('viewReceiptSection').style.display = 'none';

            return;

        }



        // Store latest payment for the selected year (list is date-desc)

        this.state.latestPayment = payments[0];



        // Show view receipt button

        document.getElementById('viewReceiptSection').style.display = 'flex';



        // Render payment history table

        let html = `

            <div class="table-responsive">

                <table class="table">

                    <thead>

                        <tr>

                            <th>Receipt No</th>

                            <th>Date</th>

                            <th>Amount</th>

                            <th>Mode</th>

                            <th>Actions</th>

                        </tr>

                    </thead>

                    <tbody>

        `;



        payments.forEach(payment => {

            const receiptNumber = payment.receipt_number || '-';

            const paymentDate = payment.payment_date ? Utils.formatDate(payment.payment_date) : '-';

            const amount = Utils.formatCurrency(payment.amount_paid || 0);

            const paymentMode = (payment.payment_mode || '').toUpperCase();

            const paymentId = payment.id;



            html += `

                <tr>

                    <td><code>${Utils.escapeHtml(receiptNumber)}</code></td>

                    <td>${paymentDate}</td>

                    <td><strong>${amount}</strong></td>

                    <td><span class="badge badge-info">${paymentMode}</span></td>

                    <td>

                        <button class="btn btn-sm btn-primary" onclick="FeeCollection.viewReceipt(${paymentId})">

                            <i class="fas fa-receipt"></i> View

                        </button>

                    </td>

                </tr>

            `;

        });



        html += `

                    </tbody>

                </table>

            </div>

        `;



        container.innerHTML = html;

    },



    openCollectPaymentModal() {
        console.log('openCollectPaymentModal called');
        console.log('Fee assignments:', this.state.feeAssignments);
        
        // Get pending fee assignments for the year selected in the toggle
        const pendingAssignments = this.getYearAssignments().filter(a => {
            const finalAmount = parseFloat(a.amount) || 0;
            const paidAmount = parseFloat(a.paid_amount) || 0;
            return finalAmount > paidAmount;
        });

        console.log('Pending assignments:', pendingAssignments);

        if (pendingAssignments.length === 0) {
            Utils.showToast(`No pending fees to collect for Year ${this.state.selectedFeeYear}`, 'warning');
            return;
        }

        // Render all fee components with checkboxes and payment inputs in table format
        const componentsList = document.getElementById('paymentFeeComponentsList');
        const tableRows = pendingAssignments.map(assignment => {
            const finalAmount = parseFloat(assignment.amount) || 0;
            const paidAmount = parseFloat(assignment.paid_amount) || 0;
            const balance = finalAmount - paidAmount;
            const componentName = Utils.escapeHtml(assignment.component_name || 'Fee');

            return `
                <tr class="fee-component-row" data-assignment-id="${assignment.id}" data-balance="${balance}">
                    <td style="width: 50px;">
                        <input type="checkbox" class="fee-checkbox" checked data-amount="${balance}">
                    </td>
                    <td><strong>${componentName}</strong></td>
                    <td class="text-end">${Utils.formatCurrency(finalAmount)}</td>
                    <td class="text-end">${Utils.formatCurrency(paidAmount)}</td>
                    <td class="text-end text-danger font-weight-bold">${Utils.formatCurrency(balance)}</td>
                    <td style="width: 130px;">
                        <input type="number" class="form-control form-control-sm paying-amount-input"
                               value="${balance}" min="0" max="${balance}"
                               data-balance="${balance}" style="width: 100px;">
                    </td>
                </tr>
            `;
        }).join('');

        // Minimum payment: 25% of the selected year's pending balance (Total Due / 4)
        const minPayment = this.state.totalDueAmount / 4;

        componentsList.innerHTML = `
            <table class="table table-fee-components">
                <thead>
                    <tr>
                        <th style="width: 50px;"><input type="checkbox" id="selectAllFeesPaymentTable" checked></th>
                        <th>Fee Component</th>
                        <th class="text-end" style="width: 120px;">Original (₹)</th>
                        <th class="text-end" style="width: 120px;">Paid (₹)</th>
                        <th class="text-end" style="width: 120px;">Due (₹)</th>
                        <th style="width: 130px;">Paying (₹)</th>
                    </tr>
                </thead>
                <tbody>
                    ${tableRows}
                    <tr class="min-payment-hint-row">
                        <td colspan="5"></td>
                        <td class="text-center" style="padding: 2px 8px;">
                            <small class="text-warning" style="font-size: 10px; display: block; white-space: nowrap;">
                                <i class="fas fa-info-circle"></i> Min: ₹${minPayment.toFixed(0)}
                            </small>
                        </td>
                    </tr>
                </tbody>
            </table>
        `;

        // Add event listeners for checkboxes and amount inputs
        this.setupPaymentComponentListeners();

        // Calculate initial totals after DOM is updated
        requestAnimationFrame(() => {
            this.calculatePaymentTotals();
        });

        // Show modal
        const modal = document.getElementById('collectPaymentModal');
        console.log('Modal element:', modal);
        if (modal) {
            modal.classList.add('active');
            console.log('Modal active class added');
        } else {
            console.error('Modal element not found!');
        }
    },



    closeCollectPaymentModal() {
        const modal = document.getElementById('collectPaymentModal');
        if (modal) {
            modal.classList.remove('active');
        }
    },

    setupPaymentComponentListeners() {
        // Sync table header checkbox with label checkbox
        const selectAllTable = document.getElementById('selectAllFeesPaymentTable');
        const selectAllLabel = document.getElementById('selectAllFees');

        if (selectAllTable && selectAllLabel) {
            selectAllTable.addEventListener('change', (e) => {
                selectAllLabel.checked = e.target.checked;
                const checkboxes = document.querySelectorAll('.fee-checkbox');
                checkboxes.forEach(cb => {
                    cb.checked = e.target.checked;
                    const payingInput = cb.closest('tr').querySelector('.paying-amount-input');
                    if (payingInput) {
                        payingInput.value = e.target.checked ? payingInput.dataset.balance : 0;
                        payingInput.disabled = !e.target.checked;
                    }
                });
                this.calculatePaymentTotals();
            });

            selectAllLabel.addEventListener('change', (e) => {
                selectAllTable.checked = e.target.checked;
                const checkboxes = document.querySelectorAll('.fee-checkbox');
                checkboxes.forEach(cb => {
                    cb.checked = e.target.checked;
                    const payingInput = cb.closest('tr').querySelector('.paying-amount-input');
                    if (payingInput) {
                        payingInput.value = e.target.checked ? payingInput.dataset.balance : 0;
                        payingInput.disabled = !e.target.checked;
                    }
                });
                this.calculatePaymentTotals();
            });
        }

        // Individual checkboxes
        document.querySelectorAll('.fee-checkbox').forEach(checkbox => {
            checkbox.addEventListener('change', (e) => {
                const payingInput = e.target.closest('tr').querySelector('.paying-amount-input');
                if (payingInput) {
                    payingInput.value = e.target.checked ? payingInput.dataset.balance : 0;
                    payingInput.disabled = !e.target.checked;
                }
                this.calculatePaymentTotals();
            });
        });

        // Amount inputs
        document.querySelectorAll('.paying-amount-input').forEach(input => {
            input.addEventListener('input', (e) => {
                const balance = parseFloat(e.target.dataset.balance) || 0;
                const value = parseFloat(e.target.value) || 0;
                if (value > balance) {
                    e.target.value = balance;
                }
                this.calculatePaymentTotals();
            });
        });
    },

    calculatePaymentTotals() {
        let totalDue = 0;
        let totalPaying = 0;

        const rows = document.querySelectorAll('tr.fee-component-row');
        console.log('Fee component rows found:', rows.length);

        rows.forEach(row => {
            const checkbox = row.querySelector('.fee-checkbox');
            const payingInput = row.querySelector('.paying-amount-input');
            const balance = parseFloat(row.dataset.balance) || 0;
            const paying = parseFloat(payingInput?.value) || 0;

            console.log('Row - checkbox checked:', checkbox?.checked, 'balance:', balance, 'paying:', paying);

            if (checkbox?.checked) {
                totalDue += balance;
                totalPaying += paying;
            }
        });

        console.log('Final totals - Due:', totalDue, 'Paying:', totalPaying);

        const totalDueEl = document.getElementById('totalDueAmount');
        const totalPayingEl = document.getElementById('totalPayingAmount');

        if (totalDueEl) {
            totalDueEl.textContent = Utils.formatCurrency(totalDue);
        } else {
            console.error('totalDueAmount element not found');
        }

        if (totalPayingEl) {
            totalPayingEl.textContent = Utils.formatCurrency(totalPaying);
        } else {
            console.error('totalPayingAmount element not found');
        }
    },



    async submitPayment() {
        const form = document.getElementById('paymentForm');
        const paymentMode = document.getElementById('paymentMode').value;
        
        if (!paymentMode) {
            Utils.showToast('Please select payment mode', 'danger');
            return;
        }

        // Collect all selected fee components
        const selectedComponents = [];
        let totalPaying = 0;

        document.querySelectorAll('tr.fee-component-row').forEach(row => {
            const checkbox = row.querySelector('.fee-checkbox');
            const payingInput = row.querySelector('.paying-amount-input');

            if (checkbox?.checked) {
                const assignmentId = row.dataset.assignmentId;
                const payingAmount = parseFloat(payingInput?.value) || 0;

                if (payingAmount > 0) {
                    selectedComponents.push({
                        fee_assignment: assignmentId,
                        amount_paid: payingAmount
                    });
                    totalPaying += payingAmount;
                }
            }
        });

        if (selectedComponents.length === 0) {
            Utils.showToast('Please select at least one fee component to pay', 'danger');
            return;
        }

        if (totalPaying <= 0) {
            Utils.showToast('Please enter a valid payment amount', 'danger');
            return;
        }

        // Minimum payment validation: Total Due / 4 for the selected fee year.
        // Based on the year's FULL pending balance (not just checked rows) so
        // unchecking components cannot lower the minimum - matches backend.
        const minPayment = this.state.totalDueAmount / 4;
        if (totalPaying < minPayment) {
            Utils.showToast(`Payment amount must be at least ₹${minPayment.toFixed(2)} (25% of the Year ${this.state.selectedFeeYear} total due). See the minimum amount shown below the Paying column.`, 'warning');
            return;
        }

        const data = {
            student: this.state.currentStudent.id,
            payment_mode: paymentMode,
            transaction_id: document.getElementById('paymentTransactionId').value.trim(),
            remarks: document.getElementById('paymentRemarks').value.trim(),
            payment_components: selectedComponents
        };

        console.log('Current student:', this.state.currentStudent);
        console.log('Student ID being sent:', this.state.currentStudent.id);

        const btn = document.getElementById('paymentSubmitBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';

        try {
            console.log('Submitting payment data:', data);
            const response = await Api.post('/fees/fee-payments/', data);
            console.log('Payment response:', response);

            Utils.showToast('Payment collected successfully', 'success');
            this.closeCollectPaymentModal();

            // Store latest payment for receipt
            this.state.latestPayment = response;
            this.state.latestNotificationId = response.notification_id || null;

            // Reload summary
            await this.loadStudentSummary();

            // Show view receipt button
            document.getElementById('viewReceiptSection').style.display = 'flex';

            // WhatsApp button stays enabled; the send handler warns
            // when no receipt notification is available yet.
            const whatsappBtn = document.getElementById('sendWhatsAppReceiptBtn');
            if (whatsappBtn) {
                whatsappBtn.style.display = 'inline-flex';
            }
        } catch (error) {
            Utils.showToast('Failed to process payment. ' + (error.data?.detail || ''), 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-check"></i> <span>Confirm Payment</span>';
        }
    },



    async sendReceiptWhatsApp() {
        if (this.state.sendingReceipt) return;
        const notificationId = this.state.latestNotificationId;
        if (!notificationId) {
            Utils.showToast('No receipt notification available for WhatsApp yet. Collect a payment first.', 'warning');
            return;
        }

        this.state.sendingReceipt = true;
        const btn = document.getElementById('sendWhatsAppReceiptBtn');
        if (btn) {
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';
        }

        try {
            const res = await Api.post(`/notifications/${notificationId}/send-whatsapp/`);
            const sent = res?.sent || 1;
            Utils.showToast(`WhatsApp receipt sent to ${sent} recipient(s).`, 'success');
        } catch (error) {
            Utils.showToast('Failed to send WhatsApp receipt. ' + (error.data?.error || error.data?.detail || ''), 'danger');
        } finally {
            this.state.sendingReceipt = false;
            this.state.latestNotificationId = null;
            const whatsappBtn = document.getElementById('sendWhatsAppReceiptBtn');
            if (whatsappBtn) {
                whatsappBtn.innerHTML = '<i class="fab fa-whatsapp"></i><span>Send WhatsApp Receipt</span>';
            }
        }
    },


    async viewLatestReceipt() {

        if (this.state.latestPayment) {

            await this.viewReceipt(this.state.latestPayment.id);

        } else {

            // Get latest payment from history for the selected year

            const payments = (this.state.studentSummary?.payments || []).filter(p =>

                p.year_number == null || parseInt(p.year_number) === this.state.selectedFeeYear

            );

            if (payments.length > 0) {

                await this.viewReceipt(payments[0].id);

            }

        }

    },



    async viewReceipt(paymentId) {
        try {
            const payment = await Api.get(`/fees/fee-payments/${paymentId}/`);

            // Fetch all payments with the same receipt number (for consolidated bulk payments)
            const receiptNumber = payment.receipt_number;
            // Store receipt number for PDF download
            this.state.currentReceiptNumber = receiptNumber;
            this.state.currentPaymentId = paymentId;

            const studentId = payment.student || payment.student_id;
            const paymentsResponse = await Api.get('/fees/fee-payments/', {
                student: studentId,
                receipt_number: receiptNumber
            });
            const allPayments = paymentsResponse.results || paymentsResponse || [payment];

            // Fetch all fee assignments for this student to show complete fee status
            const assignmentsResponse = await Api.get('/fees/fee-assignments/', {
                student: studentId
            });

            // Handle paginated response
            const assignments = assignmentsResponse.results || assignmentsResponse;

            await this.renderReceipt(allPayments, assignments);
            document.getElementById('receiptModal').classList.add('active');
        } catch (error) {
            Utils.showToast('Failed to load receipt', 'danger');
        }
    },



    async renderReceipt(payments, assignments = []) {
        // Handle both single payment and array of payments (for consolidated receipts)
        const paymentArray = Array.isArray(payments) ? payments : [payments];
        const firstPayment = paymentArray[0];

        // Ensure we have fresh user data with institution_full_name
        let user = Api.getUser();
        console.log('[renderReceipt] Current user data:', user);
        console.log('[renderReceipt] institution_full_name:', user?.institution_full_name);
        console.log('[renderReceipt] institution_name:', user?.institution_name);

        // Always fetch fresh data to ensure we have the latest institution info
        try {
            const response = await Api.get('/auth/me/');
            user = response.user;
            console.log('[renderReceipt] Fresh user data fetched:', user);
            console.log('[renderReceipt] Fresh institution_full_name:', user?.institution_full_name);
            Api.setUser(user);
        } catch (e) {
            console.warn('[renderReceipt] Failed to fetch fresh user data:', e);
        }

        const institutionName = user?.institution_full_name || user?.institution_name || 'College';
        // The print window is opened at about:blank, so a relative logo URL
        // would not resolve - make it absolute before injecting. Fall back to
        // the app logo when the institution has no logo uploaded so receipts
        // always carry a logo.
        let institutionLogo = user?.institution_logo
            || (window.location.origin + '/static/images/ERP-Logo.png');
        if (institutionLogo && institutionLogo.startsWith('/')) {
            institutionLogo = window.location.origin + institutionLogo;
        }
        console.log('[renderReceipt] Final institutionName:', institutionName);

        // Use flattened fields from FeePaymentSerializer
        const student = {
            first_name: firstPayment.student_first_name || firstPayment.student?.first_name || '',
            last_name: firstPayment.student_last_name || firstPayment.student?.last_name || '',
            roll_number: firstPayment.student_roll_number || firstPayment.student?.roll_number || '',
            student_id: firstPayment.student_student_id || firstPayment.student?.student_id || '',
            program_name: firstPayment.student_program_name || firstPayment.student?.program_name || '',
            semester_name: firstPayment.student_year_name || firstPayment.student?.year_name || firstPayment.student_semester_name || firstPayment.student?.semester_name || '',
            full_name: firstPayment.student_name || firstPayment.student?.full_name || ''
        };

        const paymentRemarks = firstPayment.remarks || '';
        const paymentMode = firstPayment.payment_mode || '';
        const receiptNumber = firstPayment.receipt_number || '';
        // Cash payments have no transaction reference - never fall back to the
        // receipt number (it was previously displayed as a bogus Transaction ID)
        const transactionId = paymentMode === 'cash'
            ? ''
            : (firstPayment.transaction_id || '');

        // Calculate totals from actual payments made (not assignments)
        let totalPaid = 0;
        let totalAssigned = 0;
        let totalBalance = 0;

        // Generate fee rows from the actual payments
        const feeRows = paymentArray.map(payment => {
            // Find corresponding assignment to get full details
            const assignment = assignments.find(a =>
                a.id === payment.fee_assignment ||
                a.fee_assignment?.id === payment.fee_assignment
            );

            const componentName = payment.component_name ||
                                assignment?.component_name ||
                                'Fee';

            const amountPaid = parseFloat(payment.amount_paid || 0);
            const finalAmount = parseFloat(assignment?.amount || payment.assignment_amount || amountPaid);
            // Balance as of THIS payment (inclusive): older part-payment
            // receipts keep their historical balance when reprinted, and the
            // final payment correctly shows zero. Falls back to the current
            // remaining balance, then to a simple subtraction.
            let balance;
            if (payment.balance_after_payment !== undefined && payment.balance_after_payment !== null) {
                balance = parseFloat(payment.balance_after_payment);
            } else if (assignment?.remaining_balance !== undefined && assignment?.remaining_balance !== null) {
                balance = parseFloat(assignment.remaining_balance);
            } else {
                balance = finalAmount - amountPaid;
            }
            const concession = parseFloat(assignment?.concession_amount || payment.assignment_concession_amount || 0);
            const concessionReason = assignment?.concession_reason || payment.assignment_concession_reason || '';

            totalAssigned += finalAmount;
            totalPaid += amountPaid;
            totalBalance += balance;

            return `
                <tr>
                    <td>
                        <strong>${Utils.escapeHtml(componentName)}</strong>
                        ${concession > 0 ? `<br><small class="text-success">Concession: ${Utils.formatCurrency(concession)}${concessionReason ? ` (${Utils.escapeHtml(concessionReason)})` : ''}</small>` : ''}
                    </td>
                    <td class="right">${Utils.formatCurrency(finalAmount)}</td>
                    <td class="right">${Utils.formatCurrency(amountPaid)}</td>
                    <td class="right ${balance > 0 ? 'text-danger' : 'text-success'}">${Utils.formatCurrency(balance)}</td>
                </tr>
            `;
        }).join('');


        // Generate a single receipt HTML template

        const generateReceiptCopy = (copyType) => {
            const logoHtml = institutionLogo
                ? `<img src="${Utils.escapeHtml(institutionLogo)}" alt="" onerror="this.style.display='none'" style="width: 72px; height: 72px; object-fit: contain; border: 1px solid #ccc; border-radius: 6px; padding: 3px; background: #fff; flex-shrink: 0;">`
                : '';

            return `

            <div class="receipt-document">

                <div class="receipt-header">

                    <div style="display: flex; align-items: center; justify-content: center; gap: 14px;">

                        ${logoHtml}

                        <div>

                            <h2 style="margin: 0; text-align: center;">${Utils.escapeHtml(institutionName)}</h2>

                            <p style="margin: 4px 0 0; text-align: center; font-weight: 600; letter-spacing: 2px;">FEE RECEIPT (${copyType})</p>

                        </div>

                    </div>

                    <p>Official Payment Receipt</p>

                </div>


                <div class="receipt-details">

                    <div><strong>Receipt No:</strong> ${Utils.escapeHtml(receiptNumber || '-')}</div>

                    <div><strong>Date:</strong> ${firstPayment.payment_date ? Utils.formatDate(firstPayment.payment_date) : '-'}</div>

                    <div><strong>Student:</strong> ${Utils.escapeHtml(student.full_name || `${student.first_name} ${student.last_name}`)}</div>

                    <div><strong>Roll No:</strong> ${Utils.escapeHtml(student.roll_number || student.student_id || '-')}</div>

                    <div><strong>Program:</strong> ${Utils.escapeHtml(student.program_name || '-')}</div>

                    <div><strong>Year:</strong> ${Utils.escapeHtml(student.semester_name || '-')}</div>

                </div>



                <table class="receipt-table">

                    <thead>

                        <tr>

                            <th>Fee Component</th>

                            <th class="right">Assigned (₹)</th>

                            <th class="right">Paid (₹)</th>

                            <th class="right">Balance (₹)</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${feeRows || '<tr><td colspan="4" class="text-center">No fee assignments found</td></tr>'}

                    </tbody>

                    <tfoot>

                        <tr class="receipt-total-row">

                            <td><strong>Total</strong></td>

                            <td class="right"><strong>${Utils.formatCurrency(totalAssigned)}</strong></td>

                            <td class="right"><strong>${Utils.formatCurrency(totalPaid)}</strong></td>

                            <td class="right ${totalBalance > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(totalBalance)}</strong></td>

                        </tr>

                    </tfoot>

                </table>



                <div class="receipt-details">

                    <div><strong>Payment Mode:</strong> ${Utils.escapeHtml((paymentMode || '').toUpperCase())}</div>

                    ${transactionId ? `<div><strong>${paymentMode === 'cheque' || paymentMode === 'dd' ? 'Instrument No:' : 'Transaction ID/UTR:'}</strong> ${Utils.escapeHtml(transactionId)}</div>` : ''}

                    ${paymentRemarks ? `<div><strong>Remarks:</strong> ${Utils.escapeHtml(paymentRemarks)}</div>` : ''}

                </div>



                <div class="receipt-footer">

                    <div>

                        <p>This is a computer-generated receipt.</p>

                        <p>No signature required.</p>

                    </div>

                    <div class="receipt-stamp">

                        <p>Authorized Signatory</p>

                    </div>

                </div>

            </div>

        `;
        };


        // Generate 2 copies - Student Copy and Office Copy
        // Each receipt-document has page-break-after to ensure they print on separate pages

        const receiptHtml = `

            <div class="receipt-copies-container">

                ${generateReceiptCopy('Student Copy')}

                ${generateReceiptCopy('Office Copy')}

            </div>

        `;



        document.getElementById('receiptModalBody').innerHTML = receiptHtml;

    },



    closeReceiptModal() {

        document.getElementById('receiptModal').classList.remove('active');

    },



    printReceipt() {
        // Get the receipt content
        const receiptModal = document.getElementById('receiptModal');
        const receiptContent = receiptModal ? receiptModal.innerHTML : '';

        if (!receiptContent) {
            Utils.showToast('No receipt to print', 'warning');
            return;
        }

        // Create a new window for printing
        const printWindow = window.open('', '_blank', 'width=800,height=600');

        if (!printWindow) {
            Utils.showToast('Please allow popups to print receipts', 'danger');
            return;
        }

        // Create the print HTML with proper styling
        printWindow.document.write(`
<!DOCTYPE html>
<html>
<head>
    <title>Fee Receipt</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: white;
            color: black;
            padding: 20px;
        }
        .receipt-document {
            border: 1px solid #000;
            padding: 20px;
            margin-bottom: 20px;
            page-break-after: always;
            min-height: 90vh;
        }
        .receipt-document:last-child {
            page-break-after: auto;
        }
        .receipt-header h2 {
            text-align: center;
            font-size: 18pt;
            margin-bottom: 5px;
            color: black;
        }
        .receipt-header p {
            text-align: center;
            font-size: 12pt;
            margin-bottom: 20px;
            color: black;
        }
        .receipt-details {
            margin: 15px 0;
            font-size: 11pt;
        }
        .receipt-details div {
            padding: 5px 0;
        }
        .receipt-table {
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }
        .receipt-table th,
        .receipt-table td {
            border: 1px solid #000;
            padding: 8px;
            text-align: left;
        }
        .receipt-table th {
            background: #f0f0f0;
            font-weight: bold;
        }
        .receipt-table .right {
            text-align: right;
        }
        .receipt-total-row {
            background: #f0f0f0;
            font-weight: bold;
        }
        .receipt-footer {
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid #000;
        }
        .receipt-footer p {
            font-size: 9pt;
            margin: 5px 0;
        }
        .receipt-stamp {
            text-align: right;
            margin-top: 40px;
        }
        .text-success {
            color: #198754 !important;
        }
        .text-danger {
            color: #dc3545 !important;
        }
        @media print {
            @page {
                margin: 15mm;
                size: A4;
            }
            body {
                margin: 0;
                padding: 0;
            }
        }
    </style>
</head>
<body>
    ${receiptContent}
    <script>
        // Wait for content to load, then print
        window.onload = function() {
            window.print();
            window.close();
        };
    </script>
</body>
</html>
        `);

        printWindow.document.close();
    }

};

