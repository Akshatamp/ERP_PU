const HODMarksVerification = {
    state: {
        examSchedules: [],
        currentSchedule: null,
        currentEntries: [],
        filterOptions: {
            exam_types: [],
            subjects: []
        },
        filters: {
            examType: '',
            subject: '',
            status: ''
        }
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['hod', 'principal', 'super_admin'].includes(role)) {
            Utils.showToast('Access denied. This page requires HOD, Principal, or Super Admin role.', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        // Show appropriate button based on role
        const verifyBtn = document.getElementById('verifyBtn');
        const approveBtn = document.getElementById('approveBtn');
        if (role === 'principal' || role === 'super_admin') {
            approveBtn.style.display = 'inline-flex';
        } else {
            verifyBtn.style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        // Filter events
        document.getElementById('examTypeFilter').addEventListener('change', (e) => {
            this.state.filters.examType = e.target.value;
            this.renderExamSchedules();
        });

        document.getElementById('subjectFilter').addEventListener('change', (e) => {
            this.state.filters.subject = e.target.value;
            this.renderExamSchedules();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.filters.status = e.target.value;
            this.renderExamSchedules();
        });

        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());

        // Modal events
        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
        document.getElementById('verifyBtn').addEventListener('click', () => this.verifyAllMarks());
        document.getElementById('approveBtn').addEventListener('click', () => this.approveAllMarks());
        document.getElementById('rejectBtn').addEventListener('click', () => this.rejectAllMarks());
    },

    async loadInitialData() {
        try {
            Utils.showLoading('examSchedulesContainer');

            // Api.get() automatically prepends /api/, so we don't include it here
            const response = await Api.get('/reports/hod/marks-verification/');
            this.state.examSchedules = response.exam_schedules || [];
            this.state.filterOptions = response.filter_options || { exam_types: [], subjects: [] };

            document.getElementById('pendingCount').textContent = response.pending_verification_count || 0;

            this.populateFilters();
            this.renderExamSchedules();
        } catch (error) {
            console.error('Failed to load marks verification data:', error);
            Utils.showError('examSchedulesContainer', 'Failed to load data. ' + (error.data?.detail || error.message || 'Please try again.'), () => this.loadInitialData());
        }
    },

    populateFilters() {
        const filterOptions = this.state.filterOptions || { exam_types: [], subjects: [] };

        const examTypeFilter = document.getElementById('examTypeFilter');
        examTypeFilter.innerHTML = '<option value="">All Exam Types</option>';
        filterOptions.exam_types.forEach(type => {
            examTypeFilter.innerHTML += `<option value="${type.name}">${type.name}</option>`;
        });

        const subjectFilter = document.getElementById('subjectFilter');
        subjectFilter.innerHTML = '<option value="">All Subjects</option>';
        filterOptions.subjects.forEach(subject => {
            subjectFilter.innerHTML += `<option value="${subject.subject__name}">${subject.subject__name}</option>`;
        });
    },

    renderExamSchedules() {
        const container = document.getElementById('examSchedulesContainer');
        const { filters } = this.state;

        let filtered = this.state.examSchedules;

        if (filters.examType) {
            filtered = filtered.filter(s => s.exam_type === filters.examType);
        }
        if (filters.subject) {
            filtered = filtered.filter(s => s.subject === filters.subject);
        }

        if (filtered.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-clipboard-check"></i>
                    <h3>No Pending Verifications</h3>
                    <p>There are currently no marks pending verification.</p>
                </div>
            `;
            return;
        }

        let html = '';
        filtered.forEach(schedule => {
            const statusBadge = this.getStatusBadge('pending');
            html += `
                <div class="card" style="margin-bottom: 16px;">
                    <div class="card-header" style="display: flex; justify-content: space-between; align-items: center; cursor: pointer;" onclick="HODMarksVerification.openVerificationModal(${schedule.id})">
                        <div style="display: flex; align-items: center; gap: 16px;">
                            <div class="icon-box" style="background: var(--primary-light);">
                                <i class="fas fa-file-alt"></i>
                            </div>
                            <div>
                                <h3 style="margin: 0 0 4px 0;">${Utils.escapeHtml(schedule.subject)}</h3>
                                <p class="text-secondary" style="margin: 0;">
                                    ${Utils.escapeHtml(schedule.exam_type)} | ${Utils.escapeHtml(schedule.section)} |
                                    Date: ${schedule.exam_date ? Utils.formatDate(schedule.exam_date) : 'TBD'} |
                                    Max Marks: ${schedule.max_marks}
                                </p>
                            </div>
                        </div>
                        <div style="display: flex; align-items: center; gap: 12px;">
                            <span class="badge badge-count">${schedule.total_students} Students</span>
                            ${statusBadge}
                            <i class="fas fa-chevron-right text-secondary"></i>
                        </div>
                    </div>
                </div>
            `;
        });

        container.innerHTML = html;
    },

    openVerificationModal(scheduleId) {
        const schedule = this.state.examSchedules.find(s => s.id === scheduleId);
        if (!schedule) return;

        this.state.currentSchedule = schedule;
        this.state.currentEntries = schedule.entries;

        // Populate modal
        document.getElementById('modalTitle').textContent = `Verify Marks - ${schedule.subject}`;
        document.getElementById('infoSubject').textContent = schedule.subject;
        document.getElementById('infoExamType').textContent = schedule.exam_type;
        document.getElementById('infoSection').textContent = schedule.section;
        document.getElementById('infoMaxMarks').textContent = schedule.max_marks;

        this.renderMarksTable();

        document.getElementById('verificationModal').classList.add('active');
    },

    renderMarksTable() {
        const tbody = document.getElementById('marksTableBody');
        const entries = this.state.currentEntries;

        if (entries.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No marks entries found</td></tr>';
            return;
        }

        let html = '';
        entries.forEach(entry => {
            html += `
                <tr>
                    <td>${Utils.escapeHtml(entry.student_name)}</td>
                    <td>${Utils.escapeHtml(entry.student_roll)}</td>
                    <td><strong>${entry.marks_obtained}</strong> / ${this.state.currentSchedule.max_marks}</td>
                    <td>${entry.is_absent ? '<span class="badge badge-danger">Yes</span>' : '<span class="badge badge-success">No</span>'}</td>
                    <td>${Utils.escapeHtml(entry.entered_by)}</td>
                    <td>${entry.entered_at ? Utils.formatDateTime(entry.entered_at) : '-'}</td>
                </tr>
            `;
        });

        tbody.innerHTML = html;
    },

    async verifyAllMarks() {
        if (!this.state.currentSchedule) return;

        const btn = document.getElementById('verifyBtn');
        try {
            btn.disabled = true;
            const originalText = btn.childNodes[1]?.textContent || btn.textContent;
            // Update the text node after the icon
            if (btn.childNodes[1]) {
                btn.childNodes[1].textContent = ' Verifying...';
            }

            const entryIds = this.state.currentEntries.map(e => e.id);
            // Api.post() automatically prepends /api/, so we don't include it here
            await Api.post('/examination/marks-entries/verify/', {
                exam_schedule_id: this.state.currentSchedule.id,
                marks_entry_ids: entryIds
            });

            Utils.showToast('Marks verified successfully', 'success');
            this.closeModal();
            this.loadInitialData();
        } catch (error) {
            console.error('Failed to verify marks:', error);
            Utils.showToast('Failed to verify marks. ' + (error.data?.detail || error.message || 'Please try again.'), 'danger');
        } finally {
            btn.disabled = false;
            if (btn.childNodes[1]) {
                btn.childNodes[1].textContent = ' Verify All';
            }
        }
    },

    async approveAllMarks() {
        if (!this.state.currentSchedule) return;

        const btn = document.getElementById('approveBtn');
        try {
            btn.disabled = true;
            const originalText = btn.childNodes[1]?.textContent || btn.textContent;
            // Update the text node after the icon
            if (btn.childNodes[1]) {
                btn.childNodes[1].textContent = ' Approving...';
            }

            const entryIds = this.state.currentEntries.map(e => e.id);
            // Api.post() automatically prepends /api/, so we don't include it here
            await Api.post('/examination/marks-entries/approve/', {
                exam_schedule_id: this.state.currentSchedule.id,
                marks_entry_ids: entryIds
            });

            Utils.showToast('Marks approved successfully', 'success');
            this.closeModal();
            this.loadInitialData();
        } catch (error) {
            console.error('Failed to approve marks:', error);
            Utils.showToast('Failed to approve marks. ' + (error.data?.detail || error.message || 'Please try again.'), 'danger');
        } finally {
            btn.disabled = false;
            if (btn.childNodes[1]) {
                btn.childNodes[1].textContent = ' Approve All';
            }
        }
    },

    async rejectAllMarks() {
        if (!this.state.currentSchedule) return;

        const remarks = document.getElementById('verificationRemarks').value.trim();
        if (!remarks) {
            Utils.showToast('Please provide remarks for rejection', 'warning');
            return;
        }

        if (!confirm('Are you sure you want to reject all marks for this exam?')) {
            return;
        }

        const btn = document.getElementById('rejectBtn');
        try {
            btn.disabled = true;
            const originalText = btn.childNodes[1]?.textContent || btn.textContent;
            // Update the text node after the icon
            if (btn.childNodes[1]) {
                btn.childNodes[1].textContent = ' Rejecting...';
            }

            const entryIds = this.state.currentEntries.map(e => e.id);
            // Api.post() automatically prepends /api/, so we don't include it here
            await Api.post('/examination/marks-entries/reject/', {
                marks_entry_ids: entryIds,
                remarks: remarks
            });

            Utils.showToast('Marks rejected successfully', 'success');
            this.closeModal();
            this.loadInitialData();
        } catch (error) {
            console.error('Failed to reject marks:', error);
            Utils.showToast('Failed to reject marks. ' + (error.data?.detail || error.message || 'Please try again.'), 'danger');
        } finally {
            btn.disabled = false;
            if (btn.childNodes[1]) {
                btn.childNodes[1].textContent = ' Reject All';
            }
        }
    },

    closeModal() {
        document.getElementById('verificationModal').classList.remove('active');
        document.getElementById('verificationRemarks').value = '';
        this.state.currentSchedule = null;
        this.state.currentEntries = [];
    },

    resetFilters() {
        this.state.filters = { examType: '', subject: '', status: '' };
        document.getElementById('examTypeFilter').value = '';
        document.getElementById('subjectFilter').value = '';
        document.getElementById('statusFilter').value = '';
        this.renderExamSchedules();
    },

    getStatusBadge(status) {
        const badges = {
            'pending': '<span class="badge badge-warning">Pending</span>',
            'verified': '<span class="badge badge-info">Verified</span>',
            'approved': '<span class="badge badge-success">Approved</span>',
            'rejected': '<span class="badge badge-danger">Rejected</span>'
        };
        return badges[status] || '<span class="badge badge-secondary">Unknown</span>';
    }
};
