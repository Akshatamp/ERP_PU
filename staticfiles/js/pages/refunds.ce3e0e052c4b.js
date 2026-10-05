const Refunds = {

    state: {

        refunds: [],

        students: [],

        payments: [],

        selectedPayment: null,

        processingRefund: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        if (!['super_admin', 'admin_staff', 'accountant', 'principal'].includes(role)) {

            document.getElementById('requestRefundBtn').style.display = 'none';

        }



        this.bindEvents();

        this.loadRefunds();

    },



    bindEvents() {

        document.getElementById('loadRefundsBtn').addEventListener('click', () => this.loadRefunds());

        document.getElementById('statusFilter').addEventListener('change', () => this.loadRefunds());



        // Request Refund Modal

        document.getElementById('requestRefundBtn').addEventListener('click', () => this.openRequestModal());

        document.getElementById('requestModalClose').addEventListener('click', () => this.closeRequestModal());

        document.getElementById('requestCancelBtn').addEventListener('click', () => this.closeRequestModal());

        document.getElementById('requestRefundModal').addEventListener('click', (e) => {

            if (e.target.id === 'requestRefundModal') this.closeRequestModal();

        });

        document.getElementById('requestSubmitBtn').addEventListener('click', () => this.submitRefundRequest());



        // Student change

        document.getElementById('refundStudent').addEventListener('change', (e) => {

            if (e.target.value) {

                this.loadStudentPayments(e.target.value);

            }

        });



        // Payment change

        document.getElementById('refundPayment').addEventListener('change', (e) => {

            const payment = this.state.payments.find(
                p => String(p.id) === String(e.target.value)
            );

            if (payment) {

                this.state.selectedPayment = payment;

                document.getElementById('paymentAmount').value = Utils.formatCurrency(payment.amount_paid || 0);

                document.getElementById('refundAmount').max = payment.amount_paid || 0;

                document.getElementById('refundAmount').value = payment.amount_paid || 0;

            }

        });



        // Refund amount validation
        document.getElementById('refundAmount').addEventListener('input', (e) => {
            const amount = parseFloat(e.target.value) || 0;
            const maxAmount = this.state.selectedPayment?.amount_paid || 0;
            const errorDiv = document.getElementById('refundAmountError') || this.createRefundErrorDiv();

            if (amount > maxAmount) {
                errorDiv.style.display = 'block';
                errorDiv.textContent = `Refund amount cannot exceed ${Utils.formatCurrency(maxAmount)}`;
                errorDiv.className = 'text-danger';
                return false;
            } else if (amount <= 0) {
                errorDiv.style.display = 'block';
                errorDiv.textContent = 'Refund amount must be greater than zero';
                errorDiv.className = 'text-danger';
                return false;
            } else {
                errorDiv.style.display = 'none';
                return true;
            }
        });



        // Process Refund Modal

        document.getElementById('processModalClose').addEventListener('click', () => this.closeProcessModal());

        document.getElementById('processCloseBtn').addEventListener('click', () => this.closeProcessModal());

        document.getElementById('processRefundModal').addEventListener('click', (e) => {

            if (e.target.id === 'processRefundModal') this.closeProcessModal();

        });

        document.getElementById('processApproveBtn').addEventListener('click', () => this.processRefund('approve'));

        document.getElementById('processRejectBtn').addEventListener('click', () => this.processRefund('reject'));

        document.getElementById('processExecuteBtn').addEventListener('click', () => this.processRefund('process'));

    },



    async loadRefunds() {

        const tbody = document.getElementById('refundsTableBody');

        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">Loading refunds...</td></tr>';



        try {

            const params = {};

            const statusFilter = document.getElementById('statusFilter').value;

            if (statusFilter) params.status = statusFilter;



            const response = await Api.get('/fees/fee-refunds/', params);

            this.state.refunds = response.results || response;

            this.renderRefunds();

        } catch (error) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load refunds</td></tr>';

        }

    },



    renderRefunds() {

        const tbody = document.getElementById('refundsTableBody');



        if (!this.state.refunds || this.state.refunds.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No refund requests found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.refunds.map(refund => {

            const student = refund.student_details || {};

            const payment = refund.payment_details || {};



            return `

                <tr>

                    <td>${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}</td>

                    <td><code>${Utils.escapeHtml(payment.receipt_number || '-')}</code></td>

                    <td><strong>${Utils.formatCurrency(refund.refund_amount || 0)}</strong></td>

                    <td>${Utils.escapeHtml(refund.reason || '-')}</td>

                    <td>${Utils.getStatusBadge(refund.status || 'pending')}</td>

                    <td>

                        ${refund.status === 'requested' || refund.status === 'approved' ? `

                            <button class="btn btn-sm btn-primary" onclick="Refunds.openProcessModal('${refund.id}')">

                                <i class="fas fa-cog"></i> Process

                            </button>

                        ` : refund.status === 'processed' ? `

                            <span class="text-secondary" style="font-size: 13px;">${refund.refund_mode ? Utils.escapeHtml(refund.refund_mode.toUpperCase()) : '-'}</span>

                        ` : ''}

                    </td>

                </tr>

            `;

        }).join('');

    },



    async openRequestModal() {

        try {

            // Load students

            const response = await Api.get('/student/students/', { is_active: true, limit: 100 });

            this.state.students = response.results || response;



            const select = document.getElementById('refundStudent');

            select.innerHTML = '<option value="">Select Student</option>';

            this.state.students.forEach(student => {

                const option = document.createElement('option');

                option.value = student.id;

                option.textContent = `${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')} (${Utils.escapeHtml(student.roll_number || student.student_id || '')})`;

                select.appendChild(option);

            });



            document.getElementById('requestRefundForm').reset();

            document.getElementById('refundPayment').innerHTML = '<option value="">Select Payment</option>';

            this.state.selectedPayment = null;

            document.getElementById('requestRefundModal').classList.add('active');

        } catch (error) {

            Utils.showToast('Failed to load students', 'danger');

        }

    },



    closeRequestModal() {

        document.getElementById('requestRefundModal').classList.remove('active');

    },



    async loadStudentPayments(studentId) {

        try {

            const response = await Api.get('/fees/fee-payments/', {

                student: studentId,

                payment_status: 'success'

            });

            this.state.payments = response.results || response;



            const select = document.getElementById('refundPayment');

            select.innerHTML = '<option value="">Select Payment</option>';

            this.state.payments.forEach(payment => {

                const option = document.createElement('option');

                option.value = String(payment.id);

                option.textContent = `Receipt: ${payment.receipt_number || '-'} - ${Utils.formatCurrency(payment.amount_paid || 0)} (${payment.payment_date ? Utils.formatDate(payment.payment_date) : '-'})`;

                select.appendChild(option);

            });



            document.getElementById('paymentAmount').value = '';

            this.state.selectedPayment = null;

        } catch (error) {

            Utils.showToast('Failed to load payments', 'danger');

        }

    },



    async submitRefundRequest() {

        const form = document.getElementById('requestRefundForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const refundAmount = parseFloat(document.getElementById('refundAmount').value) || 0;

        const maxAmount = this.state.selectedPayment?.amount_paid || 0;



        if (refundAmount > maxAmount) {

            Utils.showToast(`Refund amount cannot exceed ${Utils.formatCurrency(maxAmount)}`, 'danger');

            return;

        }



        if (refundAmount <= 0) {

            Utils.showToast('Refund amount must be greater than zero', 'danger');

            return;

        }



        const reason = document.getElementById('refundReason').value.trim();

        if (reason.length < 10) {

            Utils.showToast('Reason must be at least 10 characters long', 'danger');

            return;

        }



        const data = {

            student: document.getElementById('refundStudent').value,

            fee_payment: document.getElementById('refundPayment').value,

            refund_amount: refundAmount,

            reason: reason

        };



        const btn = document.getElementById('requestSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';



        try {

            await Api.post('/fees/fee-refunds/', data);

            Utils.showToast('Refund request submitted', 'success');

            this.closeRequestModal();

            this.loadRefunds();

        } catch (error) {

            Utils.showToast('Failed to submit request. ' + (error.data?.detail || JSON.stringify(error.data)), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Submit Request';

        }

    },



    async openProcessModal(refundId) {

        try {

            const response = await Api.get(`/fees/fee-refunds/${refundId}/`);

            this.state.processingRefund = response;



            const refund = response;

            const student = refund.student_details || {};

            const payment = refund.payment_details || {};

            const html = `

                <div class="form-grid">

                    <div class="form-group">

                        <label>Student</label>

                        <input type="text" class="form-control" value="${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}" readonly>

                    </div>

                    <div class="form-group">

                        <label>Receipt Number</label>

                        <input type="text" class="form-control" value="${Utils.escapeHtml(payment.receipt_number || '-')}" readonly>

                    </div>

                    <div class="form-group">

                        <label>Original Payment</label>

                        <input type="text" class="form-control" value="${Utils.formatCurrency(payment.amount_paid || 0)}" readonly>

                    </div>

                    <div class="form-group">

                        <label>Refund Amount</label>

                        <input type="text" class="form-control" value="${Utils.formatCurrency(refund.refund_amount || 0)}" readonly>

                    </div>

                    <div class="form-group">

                        <label>Status</label>

                        <input type="text" class="form-control" value="${Utils.escapeHtml((refund.status || '').replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()))}" readonly>

                    </div>

                    <div class="form-group full-width">

                        <label>Reason</label>

                        <textarea class="form-control" rows="2" readonly>${Utils.escapeHtml(refund.reason || '')}</textarea>

                    </div>

                    ${refund.status === 'processed' ? `

                        <div class="form-group full-width">

                            <label>Refund Mode</label>

                            <input type="text" class="form-control" value="${Utils.escapeHtml((refund.refund_mode || '').toUpperCase())}" readonly>

                        </div>

                    ` : ''}

                    <div class="form-group full-width" id="processRefundFields">

                        <label>Refund Mode *</label>

                        <select id="refundMode" class="form-control">

                            <option value="">Select Mode</option>

                            <option value="bank_transfer">Bank Transfer</option>

                            <option value="cheque">Cheque</option>

                            <option value="cash">Cash</option>

                        </select>

                    </div>

                    <div class="form-group full-width" id="processRemarksField">

                        <label>Remarks</label>

                        <input type="text" id="processRemarks" class="form-control" placeholder="Optional remarks">

                    </div>

                </div>

            `;



            document.getElementById('processRefundBody').innerHTML = html;

            // Show/hide buttons based on refund status

            const approveBtn = document.getElementById('processApproveBtn');

            const executeBtn = document.getElementById('processExecuteBtn');

            const rejectBtn = document.getElementById('processRejectBtn');

            const refundModeField = document.getElementById('processRefundFields');

            if (refund.status === 'requested') {

                approveBtn.style.display = 'inline-flex';

                executeBtn.style.display = 'none';

                rejectBtn.style.display = 'inline-flex';

                refundModeField.style.display = 'block';

            } else if (refund.status === 'approved') {

                approveBtn.style.display = 'none';

                executeBtn.style.display = 'inline-flex';

                rejectBtn.style.display = 'none';

                refundModeField.style.display = 'none';

            } else {

                approveBtn.style.display = 'none';

                executeBtn.style.display = 'none';

                rejectBtn.style.display = 'none';

                refundModeField.style.display = 'none';

            }

            document.getElementById('processRefundModal').classList.add('active');

        } catch (error) {

            console.error('openProcessModal error:', error);

            Utils.showToast('Failed to load refund details', 'danger');

        }

    },



    closeProcessModal() {

        document.getElementById('processRefundModal').classList.remove('active');

        this.state.processingRefund = null;

    },



    async processRefund(action) {

        if (!this.state.processingRefund) return;



        const refundMode = document.getElementById('refundMode')?.value;

        const remarks = document.getElementById('processRemarks')?.value?.trim() || '';



        if (action === 'approve' && !refundMode) {

            Utils.showToast('Please select refund mode', 'warning');

            return;

        }



        const confirmed = await Utils.confirm(`Are you sure you want to ${action} this refund?`);

        if (!confirmed) return;



        const approveBtn = document.getElementById('processApproveBtn');

        const rejectBtn = document.getElementById('processRejectBtn');

        approveBtn.disabled = true;

        rejectBtn.disabled = true;



        try {

            await Api.post(`/fees/fee-refunds/${this.state.processingRefund.id}/process/`, {

                action: action,

                refund_mode: refundMode,

                remarks: remarks

            });



            Utils.showToast(`Refund ${action === 'approve' ? 'approved' : action === 'process' ? 'processed' : 'rejected'}`, 'success');

            this.closeProcessModal();

            this.loadRefunds();

        } catch (error) {

            Utils.showToast(`Failed to ${action} refund. ` + (error.data?.detail || ''), 'danger');

        } finally {

            approveBtn.disabled = false;

            rejectBtn.disabled = false;

        }

    },



    createRefundErrorDiv() {

        const errorDiv = document.createElement('div');

        errorDiv.id = 'refundAmountError';

        errorDiv.className = 'text-danger';

        errorDiv.style.display = 'none';

        errorDiv.style.fontSize = '12px';

        errorDiv.style.marginTop = '4px';



        const amountField = document.getElementById('refundAmount');

        if (amountField && amountField.parentNode) {

            amountField.parentNode.appendChild(errorDiv);

        }



        return errorDiv;

    },



    async checkRefundEligibility(studentId) {

        try {

            const response = await Api.get(`/student/students/${studentId}/refund-eligibility/`);

            return response;

        } catch (error) {

            console.error('Failed to check refund eligibility:', error);

            return null;

        }

    }

};

