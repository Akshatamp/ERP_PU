const FeeSummary = {

    state: {

        isStudent: false,

        studentId: null,

        studentSummary: null,

        viewedStudentSummary: null,

        viewedStudentId: null,

        viewedStudentData: null,

        currentPaymentId: null,

        currentReceiptNumber: null,

        selectedFeeYear: 1,

        sendingReminder: false,

        bulkSending: false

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
                // Students never use the admin search section - hide it entirely
                const accountantView = document.getElementById('accountantView');
                if (accountantView) accountantView.style.display = 'none';
                this.loadOwnSummary();
            } else {
                console.log('Showing accountant view');
                this.showAccountantView();
                this.bindReminderButtons();
                const urlParams = new URLSearchParams(window.location.search);
                const urlStudentId = urlParams.get('student_id');
                if (urlStudentId) {
                    this.state.viewedStudentId = urlStudentId;
                    this.fetchStudentData(urlStudentId).then(() => {
                        this.loadViewedStudentSummary();
                    });
                }
            }

            this.bindReceiptModal();

            this.bindYearToggles();

        } catch (error) {

            console.error('Error in FeeSummary.init():', error);

        }

    },



    bindYearToggles() {

        // Year 1 / Year 2 toggle beside the Fee Components lists (both views)

        ['feeYearToggle', 'viewFeeYearToggle'].forEach(id => {

            const container = document.getElementById(id);

            if (!container) return;

            container.querySelectorAll('button[data-fee-year]').forEach(btn => {

                btn.addEventListener('click', () => {

                    this.state.selectedFeeYear = parseInt(btn.dataset.feeYear) || 1;

                    this.updateYearToggleButtons();

                    if (this.state.isStudent) {

                        this.renderStudentSummary('totalAssigned', 'totalPaid', 'feeComponentsList', 'paymentHistoryBody');

                    } else if (this.state.viewedStudentSummary) {

                        this.renderStudentSummary('viewTotalAssigned', 'viewTotalPaid', 'viewFeeComponentsList', 'viewPaymentHistoryBody');

                    }

                });

            });

        });

    },



    updateYearToggleButtons() {

        ['feeYearToggle', 'viewFeeYearToggle'].forEach(id => {

            const container = document.getElementById(id);

            if (!container) return;

            container.querySelectorAll('button[data-fee-year]').forEach(btn => {

                const isActive = parseInt(btn.dataset.feeYear) === this.state.selectedFeeYear;

                btn.classList.toggle('btn-primary', isActive);

                btn.classList.toggle('btn-secondary', !isActive);

            });

        });

    },



    bindReceiptModal() {

        document.getElementById('receiptModalClose').addEventListener('click', () => this.closeReceiptModal());

        document.getElementById('receiptCloseBtn').addEventListener('click', () => this.closeReceiptModal());

        document.getElementById('printReceiptBtn').addEventListener('click', () => this.printReceipt());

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

            // Default the year toggle to the student's current year
            this.state.selectedFeeYear = parseInt(response.current_year_number) || 1;
            this.updateYearToggleButtons();

            this.renderStudentSummary('totalAssigned', 'totalPaid', 'feeComponentsList', 'paymentHistoryBody');

            document.getElementById('studentView').style.display = 'block';

            // Add class to body to indicate student data is loaded for print
            document.body.classList.add('student-data-loaded');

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

    async fetchStudentData(studentId) {
        try {
            const response = await Api.get(`/student/students/${studentId}/`);
            this.state.viewedStudentData = response;
        } catch (error) {
            console.error('Failed to fetch student data:', error);
        }
    },

    bindReminderButtons() {
        const role = Auth.getRole();
        const financeRoles = ['super_admin', 'admin_staff', 'accountant'];
        if (!financeRoles.includes(role)) return;

        const wowBtn = document.getElementById('sendWhatsAppReminderBtn');
        if (wowBtn) {
            wowBtn.addEventListener('click', () => this.sendWhatsAppReminder());
        }

        const bulkBtn = document.getElementById('bulkRemindBtn');
        if (bulkBtn) {
            bulkBtn.style.display = 'inline-flex';
            bulkBtn.addEventListener('click', () => this.sendBulkReminders());
        }
    },

    async sendBulkReminders() {
        if (this.state.bulkSending) return;
        this.state.bulkSending = true;
        const btn = document.getElementById('bulkRemindBtn');
        const originalLabel = btn ? btn.innerHTML : '';

        let processed = 0, total = 0, sent = 0, failed = 0, withoutPhone = 0;
        try {
            if (btn) btn.disabled = true;

            let offset = 0;
            let done = false;
            let completed = true;
            let skipped = 0;
            let guard = 0;
            while (!done) {
                if (btn) btn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Sending ${total ? processed + '/' + total : '...'}…`;
                // Small batches stay under the proxy timeout; the endpoint
                // skips students reminded within the cooldown, so a retry (or a
                // re-run) does not spam families.
                let res = null;
                for (let attempt = 0; attempt < 2; attempt++) {
                    try {
                        res = await Api.post('/fees/fee-payments/remind-bulk/', { offset, limit: 5 });
                        break;
                    } catch (err) {
                        if (attempt === 1) {
                            completed = false;
                            Utils.showToast(
                                `Stopped after ${processed} student(s); a batch failed. Re-run to continue (recent reminders are skipped).`,
                                'warning'
                            );
                        }
                    }
                }
                if (!res) break;
                done = !!res.done;
                offset = res.next_offset ?? offset + (res.processed || 0);
                total = res.total_students ?? total;
                processed += res.processed || 0;
                sent += res.sent || 0;
                failed += res.failed || 0;
                withoutPhone += res.without_phone || 0;
                skipped += res.skipped || 0;
                if (!done && ++guard > 1000) break;
            }

            if (completed) {
                const parts = [`Sent ${sent} WhatsApp reminder(s).`];
                if (skipped) parts.push(`${skipped} recently reminded student(s) skipped.`);
                if (withoutPhone) parts.push(`${withoutPhone} student(s) had no phone number.`);
                if (failed) parts.push(`${failed} send(s) failed.`);
                Utils.showToast(parts.join(' '), failed ? 'warning' : 'success');
            }
        } catch (error) {
            Utils.showToast('Bulk reminder failed. ' + (error.data?.error || error.data?.detail || ''), 'danger');
        } finally {
            this.state.bulkSending = false;
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = originalLabel;
            }
        }
    },

    whatsappFailureReason(result) {
        if (!result) return '';
        const details = Array.isArray(result.details) ? result.details : [];
        const detailError = details.map((d) => d && d.error).find(Boolean);
        return result.error || detailError || '';
    },

    async sendWhatsAppReminder() {
        if (this.state.sendingReminder) return;
        const studentId = this.state.viewedStudentId;
        if (!studentId) {
            Utils.showToast('Search and select a student first', 'warning');
            return;
        }

        this.state.sendingReminder = true;
        const btn = document.getElementById('sendWhatsAppReminderBtn');
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';

        try {
            // Creates the reminder notification and auto-sends WhatsApp +
            // email server-side. Only if the auto-send failed do we retry with
            // an explicit force re-send against the returned notification id.
            const remindRes = await Api.post('/fees/fee-payments/remind/', {
                student_id: parseInt(studentId)
            });

            const notificationId = remindRes?.notification_id || null;
            if (!notificationId) {
                Utils.showToast(remindRes?.message || 'No pending fees to remind about.', 'warning');
                return;
            }

            const total = remindRes?.total_remaining;
            const autoWhatsapp = remindRes?.whatsapp || {};
            let sent = autoWhatsapp.sent || 0;
            let result = autoWhatsapp;

            if (!autoWhatsapp.success || sent === 0) {
                result = await Api.post(`/notifications/${notificationId}/send-whatsapp/`);
                sent = result?.sent || 0;
            }

            const amountSuffix = (typeof total === 'number') ? ` (outstanding ₹${total.toLocaleString('en-IN')})` : '';
            if (sent > 0) {
                Utils.showToast(`WhatsApp reminder sent to ${sent} recipient(s).${amountSuffix}`, 'success');
            } else {
                const reason = this.whatsappFailureReason(result);
                Utils.showToast(
                    `WhatsApp reminder was not delivered.${reason ? ` ${reason}` : ''}`,
                    'danger'
                );
            }
        } catch (error) {
            Utils.showToast('Failed to send WhatsApp reminder. ' + (error.data?.error || error.data?.detail || ''), 'danger');
        } finally {
            this.state.sendingReminder = false;
            btn.innerHTML = '<i class="fab fa-whatsapp"></i> Send WhatsApp Reminder';
        }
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
            this.state.viewedStudentData = students[0];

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

            // Default the year toggle to the student's current year
            this.state.selectedFeeYear = parseInt(response.current_year_number) || 1;
            this.updateYearToggleButtons();

            // Populate student info header
            console.log('FeeSummary - viewedStudentData:', this.state.viewedStudentData);
            console.log('FeeSummary - viewedStudentData fields:', this.state.viewedStudentData ? Object.keys(this.state.viewedStudentData) : 'null');
            if (this.state.viewedStudentData) {
                const student = this.state.viewedStudentData;
                const firstName = student.first_name || student.user?.first_name || '';
                const lastName = student.last_name || student.user?.last_name || '';
                const programName = student.program_name || student.program?.name || '-';
                const yearName = student.current_year_details || student.current_year_name || student.current_year?.name || student.current_semester_name || '-';

                document.getElementById('viewStudentName').textContent = `${firstName} ${lastName}`.trim() || '-';
                document.getElementById('viewStudentId').textContent = student.student_id || '-';
                document.getElementById('viewRollNumber').textContent = student.roll_number || '-';
                document.getElementById('viewProgram').textContent = programName;
                const yearElem = document.getElementById('viewYear');
                if (yearElem) {
                    yearElem.textContent = yearName;
                }
            }

            this.renderStudentSummary('viewTotalAssigned', 'viewTotalPaid', 'viewFeeComponentsList', 'viewPaymentHistoryBody');

            // WhatsApp reminder button is always visible once a student is
            // selected; it stays enabled so a click can act or guide.
            const wowBtnOnLoad = document.getElementById('sendWhatsAppReminderBtn');
            if (wowBtnOnLoad) {
                wowBtnOnLoad.style.display = 'inline-flex';
            }

            document.getElementById('studentSummaryPanel').style.display = 'block';

            document.getElementById('noStudentSelected').style.display = 'none';

            // Add class to body to indicate student data is loaded for print
            document.body.classList.add('student-data-loaded');

            // Remove print-hidden class from panel
            document.getElementById('studentSummaryPanel').classList.remove('print-hidden');

        } catch (error) {

            Utils.showToast('Failed to load student summary', 'danger');

        }

    },



    renderStudentSummary(assignedId, paidId, componentsId, historyId) {

        const summary = this.state.isStudent ? this.state.studentSummary : this.state.viewedStudentSummary;
        console.log('[FeeSummary] renderStudentSummary called with summary:', summary);
        console.log('[FeeSummary] total_assigned:', summary?.total_assigned, 'total_paid:', summary?.total_paid);
        console.log('[FeeSummary] fee_assignments count:', summary?.fee_assignments?.length);
        console.log('[FeeSummary] isStudent:', this.state.isStudent, 'viewedStudentSummary:', !!this.state.viewedStudentSummary);
        if (!summary) return;



        // Card calculation follows the Year 1 / Year 2 toggle: when per-year
        // stats are available from the API they drive all four cards, so the
        // cards always describe the selected fee year.
        // Fallback (no year_stats): previous behaviour - current year assigned,
        // all-years paid/balance/refunded.

        const yearStatsMap = (summary.year_stats && typeof summary.year_stats === 'object') ? summary.year_stats : null;
        const yearStats = yearStatsMap ? yearStatsMap[String(this.state.selectedFeeYear)] : null;

        let totalAssigned, totalPaidCard, totalBalanceDue;

        if (yearStatsMap) {
            // Per-year stats available - a year with no data simply shows zeros
            totalAssigned = parseFloat(yearStats?.total_assigned) || 0;
            totalPaidCard = parseFloat(yearStats?.total_paid) || 0;
            totalBalanceDue = (yearStats && yearStats.total_balance !== undefined)
                ? parseFloat(yearStats.total_balance)
                : totalAssigned - totalPaidCard;
        } else {
            const feeBreakdown = summary.fee_breakdown || {};
            const currentYearAssigned = parseFloat(feeBreakdown.current_year_assigned) || 0;
            const previousYearPending = parseFloat(feeBreakdown.previous_pending) || 0;

            totalPaidCard = parseFloat(summary.total_paid) || 0;

            // Total Balance = Previous year unpaid + Current year unpaid (from API)
            totalBalanceDue = summary.total_balance !== undefined ? parseFloat(summary.total_balance) : previousYearPending + currentYearAssigned;

            totalAssigned = currentYearAssigned; // This year assigned only
        }

        const totalPaid = totalPaidCard;

        const balanceId = assignedId.replace('Assigned', 'Balance');

        document.getElementById(assignedId).textContent = Utils.formatCurrency(totalAssigned);
        document.getElementById(paidId).textContent = Utils.formatCurrency(totalPaid);
        document.getElementById(balanceId).textContent = Utils.formatCurrency(totalBalanceDue);

        // The assigned-card label reflects the selected fee year
        const assignedLabelEl = document.getElementById(`${assignedId}Label`);
        if (assignedLabelEl) {
            assignedLabelEl.textContent = `Total Assigned (Year ${this.state.selectedFeeYear})`;
        }

        // Render fee breakdown (carried forward fees)
        this.renderFeeBreakdown(summary, componentsId === 'feeComponentsList' ? '' : 'view', totalBalanceDue);



        // Render fee components

        const componentsContainer = document.getElementById(componentsId);

        // Year toggle keeps Year 1 / Year 2 fees separate
        const assignments = (summary.fee_assignments || []).filter(
            a => parseInt(a.year_number) === this.state.selectedFeeYear
        );

        // Balance shown under the components reflects the selected year only
        const yearBalance = assignments.reduce(
            (sum, a) => sum + (parseFloat(a.amount) || 0) - (parseFloat(a.paid_amount) || 0), 0
        );



        if (assignments.length === 0) {

            componentsContainer.innerHTML = `<p class="text-center text-secondary">No fee assignments found for Year ${this.state.selectedFeeYear}</p>`;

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

                    <span><strong>Total Balance (Year ${this.state.selectedFeeYear})</strong></span>

                    <span class="${yearBalance > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(yearBalance)}</strong></span>

                </div>

            `;



            componentsContainer.innerHTML = html;

        }



        // Render payment history

        const tbody = document.getElementById(historyId);

        // Follow the Year 1 / Year 2 toggle - only show payments belonging
        // to the selected course year (payments without a year are kept)
        const payments = (summary.payments || []).filter(p =>

            p.year_number == null || parseInt(p.year_number) === this.state.selectedFeeYear

        );



        if (payments.length === 0) {

            tbody.innerHTML = `<tr><td colspan="5" class="text-center text-secondary">No payment history for Year ${this.state.selectedFeeYear}</td></tr>`;

        } else {

            tbody.innerHTML = payments.map(payment => `

                <tr>

                    <td><code>${Utils.escapeHtml(payment.receipt_number || '-')}</code></td>

                    <td>${payment.payment_date ? Utils.formatDate(payment.payment_date) : '-'}</td>

                    <td><strong>${Utils.formatCurrency(payment.amount_paid || 0)}</strong></td>

                    <td>${Utils.escapeHtml((payment.payment_mode || '').toUpperCase())}</td>

                    <td>

                        <button class="btn btn-sm btn-light" onclick="FeeSummary.viewReceipt('${payment.id}')" title="View Receipt">

                            <i class="fas fa-receipt"></i>

                            <span>${Utils.escapeHtml(payment.receipt_number || '-')}</span>

                        </button>

                    </td>

                </tr>

            `).join('');

        }

    },



    async viewReceipt(paymentId) {
        try {
            const payment = await Api.get(`/fees/fee-payments/${paymentId}/`);

            // Fetch all payments with the same receipt number (for consolidated bulk payments)
            const receiptNumber = payment.receipt_number;
            // Store payment ID and receipt number for PDF download
            this.state.currentPaymentId = paymentId;
            this.state.currentReceiptNumber = receiptNumber;

            const studentId = payment.student || payment.student_id;
            const paymentsResponse = await Api.get('/fees/fee-payments/', {
                student: studentId,
                receipt_number: receiptNumber
            });
            const allPayments = paymentsResponse.results || paymentsResponse || [payment];

            // Fetch all fee assignments for this student to show complete fee status
            const assignments = await Api.get('/fees/fee-assignments/', {
                student: studentId
            });

            // Handle paginated response
            const assignmentsList = assignments.results || assignments;

            await this.renderReceipt(allPayments, assignmentsList);
            document.getElementById('receiptModal').classList.add('active');
        } catch (error) {
            console.error('Failed to load receipt:', error);
            Utils.showToast('Failed to load receipt: ' + (error.data?.detail || error.message || 'Unknown error'), 'danger');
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
            semester_name: firstPayment.student_semester_name || firstPayment.student?.semester_name || '',
            full_name: firstPayment.student_name || firstPayment.student?.full_name || ''
        };

        const paymentRemarks = firstPayment.remarks || '';
        const transactionId = firstPayment.transaction_id || firstPayment.receipt_number || '';
        const paymentMode = firstPayment.payment_mode || '';
        const receiptNumber = firstPayment.receipt_number || '';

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
                                assignment?.fee_structure?.fee_component?.name ||
                                'Fee';

            const amountPaid = parseFloat(payment.amount_paid || 0);
            const finalAmount = parseFloat(assignment?.amount || payment.assignment_amount || amountPaid);
            const balance = finalAmount - amountPaid;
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

        // Generate 2 copies - Student Copy and Office Copy
        // Each receipt-document has page-break-after to ensure they print on separate pages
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
        const receiptHtml = `
            <div class="receipt-copies-container">
                ${generateReceiptCopy('Student Copy')}
                ${generateReceiptCopy('Office Copy')}
            </div>
        `;

        document.getElementById('receiptModalBody').innerHTML = receiptHtml;
    },



    renderFeeBreakdown(summary, prefix = '', balanceAmount = null) {
        // Carried Forward Fee Breakdown section has been removed - disable this function
        console.log('[FeeBreakdown] Disabled - carried forward section removed from template');
        return;

        document.getElementById(currentYearAssignedId).textContent = Utils.formatCurrency(currentYearAssigned);
        document.getElementById(totalPayableId).textContent = Utils.formatCurrency(calculatedBalanceAmount);

        console.log('[FeeBreakdown] values:', { previousPending, currentYearAssigned, totalPayable });

        // Render year-wise breakdown
        const breakdownContainer = document.getElementById(yearwiseBreakdownId);
        if (breakdownContainer && breakdown?.breakdown_by_year && breakdown.breakdown_by_year.length > 0) {
            // Group by year
            const yearGroups = {};
            breakdown.breakdown_by_year.forEach(item => {
                const key = `${item.year_number} - ${item.year_name}`;
                if (!yearGroups[key]) {
                    yearGroups[key] = {
                        year_number: item.year_number,
                        year_name: item.year_name,
                        total_carried_forward: 0,
                        total_assigned: 0
                    };
                }
                yearGroups[key].total_carried_forward += item.carried_forward_amount || 0;
                yearGroups[key].total_assigned += item.total_assigned;
            });

            let html = '<div style="margin-top: 16px;"><strong>Year-wise Details:</strong><table class="table" style="margin-top: 8px;"><thead><tr><th>Year</th><th>Carried Forward</th><th>Total Assigned</th></tr></thead><tbody>';

            Object.values(yearGroups).sort((a, b) => a.year_number - b.year_number).forEach(year => {
                html += `
                    <tr>
                        <td>${Utils.escapeHtml(year.year_name)}</td>
                        <td class="text-danger">${Utils.formatCurrency(year.total_carried_forward)}</td>
                        <td>${Utils.formatCurrency(year.total_assigned)}</td>
                    </tr>
                `;
            });

            html += '</tbody></table></div>';
            breakdownContainer.innerHTML = html;
        } else {
            breakdownContainer.innerHTML = '<p class="text-center text-secondary" style="margin-top: 16px;">No year-wise breakdown available</p>';
        }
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
    },



    closeReceiptModal() {

        document.getElementById('receiptModal').classList.remove('active');

    }

};


