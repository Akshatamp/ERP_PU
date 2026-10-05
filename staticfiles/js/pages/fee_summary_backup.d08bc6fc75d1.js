const FeeSummary = {

    state: {

        isStudent: false,

        studentId: null,

        studentSummary: null,

        viewedStudentSummary: null,

        viewedStudentId: null,

        viewedStudentData: null

    },



    init() {
        console.log('FeeSummary.init() called');
        try {
            if (!Auth.requireAuth()) return;

            const role = Auth.getRole();
            console.log('User role:', role);
            this.state.isStudent = role === 'student';
            console.log('Is student:', this.state.isStudent);

            if (this.state.isStudent) {
                console.log('Loading own summary');
                this.loadOwnSummary();
            } else {
                console.log('Showing accountant view');
                this.showAccountantView();
                const urlParams = new URLSearchParams(window.location.search);
                const urlStudentId = urlParams.get('student_id');
                if (urlStudentId) {
                    this.state.viewedStudentId = urlStudentId;
                    this.loadViewedStudentSummary();
                }
            }

            this.bindReceiptModal();
        } catch (error) {
            console.error('Error in FeeSummary.init():', error);
        }
    },



    bindReceiptModal() {

        document.getElementById('receiptModalClose').addEventListener('click', () => this.closeReceiptModal());

        document.getElementById('receiptCloseBtn').addEventListener('click', () => this.closeReceiptModal());

        document.getElementById('printReceiptBtn').addEventListener('click', () => {
            // Add print class to body
            document.body.classList.add('printing-fee-receipt');
            // Also add it to html for extra specificity
            document.documentElement.classList.add('printing-fee-receipt');

            // Small delay to ensure CSS is applied before print dialog
            setTimeout(() => {
                window.print();
                // Remove classes after print dialog closes
                setTimeout(() => {
                    document.body.classList.remove('printing-fee-receipt');
                    document.documentElement.classList.remove('printing-fee-receipt');
                }, 100);
            }, 100);
        });

        document.getElementById('receiptModal').addEventListener('click', (e) => {

            if (e.target.id === 'receiptModal') this.closeReceiptModal();

        });

    },



    async loadOwnSummary() {

        const user = Api.getUser();

        if (!user || !user.student_profile) {

            Utils.showToast('Student profile not found', 'danger');

            return;

        }



        this.state.studentId = user.student_profile.id;



        try {

            const response = await Api.get('/fees/fee-payments/student-summary/', {

                student_id: this.state.studentId

            });

            this.state.studentSummary = response;

            this.renderStudentSummary('totalAssigned', 'totalPaid', 'totalDue', 'totalRefunded', 'feeComponentsList', 'paymentHistoryBody', 'refundHistoryBody');

            document.getElementById('studentView').style.display = 'block';

        } catch (error) {

            Utils.showToast('Failed to load fee summary', 'danger');

        }

    },



    showAccountantView() {
        console.log('showAccountantView() called');
        document.getElementById('accountantView').style.display = 'block';
        document.getElementById('noStudentSelected').style.display = 'flex';
        console.log('Accountant view displayed');

        // Debug: Log user info
        const user = Api.getUser();
        console.log('Current user:', user);
        console.log('User role:', user?.role?.name);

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
        this.state.viewedStudentId = student.id;
        this.state.viewedStudentData = student;
        this.loadViewedStudentSummary();
    },

    async searchStudent() {

        const searchInput = document.getElementById('studentSearchInput').value.trim();

        console.log('Searching for student:', searchInput);

        if (!searchInput) {

            Utils.showToast('Please enter student ID or roll number', 'warning');

            return;

        }

        try {

            let studentData = null;

            try {

                console.log('Making API call to /student/students/ with search:', searchInput);

                studentData = await Api.get('/student/students/', { search: searchInput });

                console.log('Student search response:', studentData);

            } catch (e) {

                console.error('Student search error:', e);

            }



            const students = studentData?.results || studentData || [];

            console.log('Students found:', students.length, students);

            if (students.length === 0) {

                Utils.showToast('Student not found', 'danger');

                return;

            }



            this.state.viewedStudentId = students[0].id;

            await this.loadViewedStudentSummary();

        } catch (error) {

            Utils.showToast('Failed to find student', 'danger');

        }

    },



    async loadViewedStudentSummary() {

        try {

            const response = await Api.get('/fees/fee-payments/student-summary/', {

                student_id: this.state.viewedStudentId

            });
            console.log('[FeeSummary] API response:', response);
            console.log('[FeeSummary] viewedStudentSummary:', this.state.viewedStudentSummary);
            console.log('[FeeSummary] fee_assignments:', response.fee_assignments);
            console.log('[FeeSummary] payments:', response.payments);

            this.state.viewedStudentSummary = response;

            this.renderStudentSummary('viewTotalAssigned', 'viewTotalPaid', 'viewTotalDue', 'viewTotalRefunded', 'viewFeeComponentsList', 'viewPaymentHistoryBody', 'viewRefundHistoryBody');

            document.getElementById('studentSummaryPanel').style.display = 'block';

            document.getElementById('noStudentSelected').style.display = 'none';

        } catch (error) {

            Utils.showToast('Failed to load student summary', 'danger');

        }

    },



    renderStudentSummary(assignedId, paidId, dueId, refundedId, componentsId, historyId, refundHistoryId) {

        const summary = this.state.isStudent ? this.state.studentSummary : this.state.viewedStudentSummary;
        console.log('[FeeSummary] renderStudentSummary called with summary:', summary);
        console.log('[FeeSummary] total_assigned:', summary?.total_assigned, 'total_paid:', summary?.total_paid);
        console.log('[FeeSummary] fee_assignments count:', summary?.fee_assignments?.length);
        console.log('[FeeSummary] isStudent:', this.state.isStudent, 'viewedStudentSummary:', !!this.state.viewedStudentSummary);
        if (!summary) return;



        const totalAssigned = summary.total_assigned || 0;

        const totalPaid = summary.total_paid || 0;

        const totalDue = totalAssigned - totalPaid;

        const totalRefunded = summary.total_refunded || 0;



        document.getElementById(assignedId).textContent = Utils.formatCurrency(totalAssigned);

        document.getElementById(paidId).textContent = Utils.formatCurrency(totalPaid);

        document.getElementById(dueId).textContent = Utils.formatCurrency(totalDue);

        document.getElementById(refundedId).textContent = Utils.formatCurrency(totalRefunded);



        // Render fee components

        const componentsContainer = document.getElementById(componentsId);

        const assignments = summary.fee_assignments || [];



        if (assignments.length === 0) {

            componentsContainer.innerHTML = '<p class="text-center text-secondary">No fee assignments found</p>';

        } else {

            let html = '';

            assignments.forEach(assignment => {

                const finalAmount = parseFloat(assignment.final_amount || assignment.amount || 0);

                const paidAmount = parseFloat(assignment.paid_amount || 0);

                const concession = parseFloat(assignment.concession_amount || 0);

                const originalAmount = finalAmount + concession; // Original amount before concession

                const balance = finalAmount - paidAmount;

                const status = balance <= 0 ? 'paid' : paidAmount > 0 ? 'partial' : 'pending';

                const concessionReason = assignment.concession_reason || assignment.remark || '';



                const statusBadge = status === 'paid' ? '<span class="badge badge-success">Paid</span>' :

                                    status === 'partial' ? '<span class="badge badge-warning">Partially Paid</span>' :

                                    '<span class="badge badge-danger">Pending</span>';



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

                            <small>${statusBadge} ${Utils.formatCurrency(paidAmount)}</small>

                            ${balance > 0 ? `<br><strong class="text-danger">Due: ${Utils.formatCurrency(balance)}</strong>` : ''}

                        </div>

                    </div>

                `;

            });



            html += `

                <div class="fee-breakdown-item">

                    <span><strong>Total Balance Due</strong></span>

                    <span class="${totalDue > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(totalDue)}</strong></span>

                </div>

            `;



            componentsContainer.innerHTML = html;

        }



        // Render payment history

        const tbody = document.getElementById(historyId);

        const payments = summary.payments || [];



        if (payments.length === 0) {

            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-secondary">No payment history</td></tr>';

        } else {

            tbody.innerHTML = payments.map(payment => `

                <tr>

                    <td><code>${Utils.escapeHtml(payment.receipt_number || '-')}</code></td>

                    <td>${payment.payment_date ? Utils.formatDate(payment.payment_date) : '-'}</td>

                    <td><strong>${Utils.formatCurrency(payment.amount_paid || 0)}</strong></td>

                    <td>${Utils.escapeHtml((payment.payment_mode || '').toUpperCase())}</td>

                    <td>

                        <button class="btn btn-sm btn-light" onclick="FeeSummary.viewReceipt('${payment.id}')">

                            <i class="fas fa-receipt"></i>

                        </button>

                    </td>

                </tr>

            `).join('');

        }



        // Render refund history

        const refundTbody = document.getElementById(refundHistoryId);

        const refunds = summary.refunds || [];



        if (refunds.length === 0) {

            refundTbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No refund history</td></tr>';

        } else {

            refundTbody.innerHTML = refunds.map(refund => {

                const statusClass = refund.status === 'approved' || refund.status === 'processed' ? 'success' :

                                    refund.status === 'rejected' ? 'danger' : 'warning';

                return `

                    <tr>

                        <td><code>#${refund.id}</code></td>

                        <td><strong>${Utils.formatCurrency(refund.refund_amount || 0)}</strong></td>

                        <td><span class="badge badge-${statusClass}">${Utils.escapeHtml(refund.status)}</span></td>

                        <td>${Utils.escapeHtml((refund.refund_mode || '').replace(/_/g, ' ').toUpperCase())}</td>

                        <td>${refund.created_at ? Utils.formatDate(refund.created_at) : '-'}</td>

                        <td><code>${Utils.escapeHtml(refund.payment_receipt || '-')}</code></td>

                    </tr>

                `;

            }).join('');

        }

    },



    async viewReceipt(paymentId) {

        try {

            const response = await Api.get(`/fees/fee-payments/${paymentId}/`);

            this.renderReceipt(response);

            document.getElementById('receiptModal').classList.add('active');

        } catch (error) {

            console.error('Failed to load receipt:', error);

            Utils.showToast('Failed to load receipt: ' + (error.data?.detail || error.message || 'Unknown error'), 'danger');

        }

    },



    renderReceipt(payment) {

        const student = payment.student || {};

        const assignment = payment.fee_assignment_details || payment.assignment_details || {};

        const feeStructure = assignment.fee_structure_details || {};

        const feeComponent = feeStructure.fee_component_details || {};

        const concession = parseFloat(assignment.concession_amount || 0);

        const concessionReason = assignment.concession_reason || assignment.remark || '';

        const paymentRemarks = payment.remarks || '';

        const transactionId = payment.transaction_id || '';

        const paymentMode = payment.payment_mode || '';



        const originalAmount = parseFloat(feeStructure.amount || assignment.original_amount || 0);

        const finalAmount = parseFloat(assignment.amount || assignment.final_amount || originalAmount - concession);

        const paidAmount = parseFloat(payment.amount_paid || 0);

        const totalPaid = parseFloat(assignment.total_paid || assignment.paid_amount || 0);

        const pendingBalance = finalAmount - totalPaid;



        const receiptHtml = `

            <div class="receipt-document">

                <div class="receipt-header">

                    <h2>PUC COLLEGE OF SCIENCE & COMMERCE - FEE RECEIPT</h2>

                    <p>Official Payment Receipt</p>

                </div>



                <div class="receipt-details">

                    <div><strong>Receipt No:</strong> ${Utils.escapeHtml(payment.receipt_number || '-')}</div>

                    <div><strong>Date:</strong> ${payment.payment_date ? Utils.formatDate(payment.payment_date) : '-'}</div>

                    <div><strong>Student:</strong> ${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}</div>

                    <div><strong>Roll No:</strong> ${Utils.escapeHtml(student.roll_number || student.student_id || '-')}</div>

                    <div><strong>Program:</strong> ${Utils.escapeHtml(student.program_name || '-')}</div>

                    <div><strong>Year:</strong> ${Utils.escapeHtml(student.semester_name || '-')}</div>

                </div>



                <table class="receipt-table">

                    <thead>

                        <tr>

                            <th>Fee Component</th>

                            <th class="right">Amount (â‚¹)</th>

                        </tr>

                    </thead>

                    <tbody>

                        <tr>

                            <td>

                                <strong>${Utils.escapeHtml(feeComponent.name || feeStructure.component_name || assignment.component_name || 'Fee')}</strong>

                                ${concession > 0 ? `<br><small class="text-success">Concession: ${Utils.formatCurrency(concession)}${concessionReason ? ` (${Utils.escapeHtml(concessionReason)})` : ''}</small>` : ''}

                            </td>

                            <td class="right"></td>

                        </tr>

                        <tr>

                            <td>Assigned Amount</td>

                            <td class="right">${Utils.formatCurrency(finalAmount)}</td>

                        </tr>

                        <tr>

                            <td>Amount Paid This Receipt</td>

                            <td class="right">${Utils.formatCurrency(paidAmount)}</td>

                        </tr>

                    </tbody>

                    <tfoot>

                        <tr class="receipt-total-row">

                            <td>Total Paid</td>

                            <td class="right">${Utils.formatCurrency(totalPaid)}</td>

                        </tr>

                        ${pendingBalance > 0 ? `

                            <tr>

                                <td><strong>Pending Balance</strong></td>

                                <td class="right text-danger"><strong>${Utils.formatCurrency(pendingBalance)}</strong></td>

                            </tr>

                        ` : `

                            <tr>

                                <td><strong>Payment Status</strong></td>

                                <td class="right text-success"><strong>FULLY PAID</strong></td>

                            </tr>

                        `}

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



        document.getElementById('receiptModalBody').innerHTML = receiptHtml;

    },



    closeReceiptModal() {

        document.getElementById('receiptModal').classList.remove('active');

    }

};


