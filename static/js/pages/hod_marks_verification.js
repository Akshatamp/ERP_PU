const HODMarksVerification = {
    state: {
        examSchedules: [],
        currentSchedule: null,
        currentEntries: [],
        pendingMarksNotificationIds: [],
        sendingVerifiedMarks: false,
        filterOptions: {
            exam_types: [],
            subjects: []
        },
        filters: {
            examType: '',
            program: '',
            year: '',
            subject: '',
            status: ''
        },
        programs: [],
        courseYears: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['hod', 'principal', 'super_admin'].includes(role)) {
            Utils.showToast('Access denied. This page requires HOD, Principal, or Super Admin role.', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        // Store role for later use
        this.state.userRole = role;

        // Show verify button - will be enabled/disabled based on marks status
        const verifyBtn = document.getElementById('verifyBtn');

        // Show verify button for all authorized users
        if (verifyBtn) {
            verifyBtn.style.display = 'inline-flex';
        }

        // Check if all required elements exist before proceeding
        const requiredElements = [
            'examTypeFilter', 'subjectFilter', 'statusFilter', 'resetFilters',
            'examSchedulesContainer', 'pendingCount', 'modalClose',
            'cancelBtn', 'verifyBtn', 'rejectBtn'
        ];

        const missingElements = requiredElements.filter(id => !document.getElementById(id));
        if (missingElements.length > 0) {
            console.error('Missing required elements:', missingElements);
            Utils.showToast('Page elements not loaded correctly. Please refresh the page.', 'danger');
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        // Helper function to safely add event listeners
        const addListener = (id, event, handler) => {
            const element = document.getElementById(id);
            if (element) {
                element.addEventListener(event, handler);
            } else {
                console.warn(`Element with id '${id}' not found, skipping event listener`);
            }
        };

        // Filter events
        addListener('examTypeFilter', 'change', (e) => {
            this.state.filters.examType = e.target.value;
            this.renderExamSchedules();
        });

        addListener('programFilter', 'change', async (e) => {
            this.state.filters.program = e.target.value;
            this.state.filters.year = '';
            this.state.filters.subject = '';
            await this.loadYears(e.target.value);
            this.renderExamSchedules();
        });

        addListener('yearFilter', 'change', async (e) => {
            this.state.filters.year = e.target.value;
            this.state.filters.subject = '';
            await this.loadSubjects();
            this.renderExamSchedules();
        });

        addListener('subjectFilter', 'change', (e) => {
            this.state.filters.subject = e.target.value;
            this.renderExamSchedules();
        });

        addListener('statusFilter', 'change', (e) => {
            this.state.filters.status = e.target.value;
            this.renderExamSchedules();
        });

        addListener('resetFilters', 'click', () => this.resetFilters());

        // Modal events
        addListener('modalClose', 'click', () => this.closeModal());
        addListener('cancelBtn', 'click', () => this.closeModal());
        addListener('verifyBtn', 'click', () => this.verifyAllMarks());
        addListener('rejectBtn', 'click', () => this.rejectAllMarks());
        addListener('sendVerifiedMarksWhatsAppBtn', 'click', () => this.sendVerifiedMarksWhatsApp());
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
            this.loadPrograms();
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

        this.renderSubjectOptions((filterOptions.subjects || []).map(s => ({
            code: s.subject__code,
            name: s.subject__name
        })));
    },

    renderSubjectOptions(subjects) {
        // Dedupe by subject code (same subject may exist for Year 1 and Year 2)
        const seen = new Set();
        const subjectFilter = document.getElementById('subjectFilter');
        subjectFilter.innerHTML = '<option value="">All Subjects</option>';
        subjects
            .filter(s => s && s.code && !seen.has(s.code) && seen.add(s.code))
            .sort((a, b) => String(a.code).localeCompare(String(b.code)))
            .forEach(s => {
                subjectFilter.innerHTML += `<option value="${Utils.escapeHtml(s.code)}">${Utils.escapeHtml(s.code)} - ${Utils.escapeHtml(s.name || '')}</option>`;
            });
    },

    async loadPrograms() {
        try {
            const response = await Api.get('/academic/programs/');
            this.state.programs = response.results || response || [];

            const programSelect = document.getElementById('programFilter');
            programSelect.innerHTML = '<option value="">All Programs</option>';
            this.state.programs.forEach(prog => {
                const option = document.createElement('option');
                option.value = prog.id;
                option.textContent = prog.short_name || prog.name;
                programSelect.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load programs:', error);
        }
    },

    async loadYears(programId) {
        const yearSelect = document.getElementById('yearFilter');

        if (!programId) {
            yearSelect.innerHTML = '<option value="">All Years</option>';
            yearSelect.disabled = true;
            this.renderSubjectOptions((this.state.filterOptions.subjects || []).map(s => ({
                code: s.subject__code,
                name: s.subject__name
            })));
            return;
        }

        try {
            const response = await Api.get(`/academic/course-years/?program=${programId}`);
            this.state.courseYears = response.results || response || [];

            yearSelect.innerHTML = '<option value="">All Years</option>';
            this.state.courseYears.forEach(yr => {
                const option = document.createElement('option');
                option.value = yr.id;
                option.textContent = `Year ${yr.year_number || ''}${yr.academic_year_year ? ' - ' + yr.academic_year_year : ''}`;
                yearSelect.appendChild(option);
            });
            yearSelect.disabled = false;

            await this.loadSubjects();
        } catch (error) {
            console.error('Failed to load years:', error);
            yearSelect.innerHTML = '<option value="">All Years</option>';
        }
    },

    async loadSubjects() {
        try {
            let courseSubjectList = [];

            if (this.state.filters.year) {
                // Scope subjects to the selected course year (no duplicates)
                const response = await Api.get(`/academic/course-subjects/?course_year=${this.state.filters.year}`);
                courseSubjectList = response.results || response || [];
            } else if (this.state.filters.program) {
                // All years of the selected program; deduped by code below
                const yearsResponse = await Api.get(`/academic/course-years/?program=${this.state.filters.program}`);
                const years = yearsResponse.results || yearsResponse || [];
                for (const year of years) {
                    const response = await Api.get(`/academic/course-subjects/?course_year=${year.id}`);
                    courseSubjectList = courseSubjectList.concat(response.results || response || []);
                }
            } else {
                // No scope selected: fall back to the (backend-deduped) full list
                this.renderSubjectOptions((this.state.filterOptions.subjects || []).map(s => ({
                    code: s.subject__code,
                    name: s.subject__name
                })));
                return;
            }

            // The course-subjects API returns 'subject' as a plain ID;
            // use the flat subject_code / subject_name fields
            this.renderSubjectOptions(courseSubjectList
                .filter(cs => cs && cs.subject_code)
                .map(cs => ({ code: cs.subject_code, name: cs.subject_name })));
        } catch (error) {
            console.error('Failed to load subjects:', error);
        }
    },

    renderExamSchedules() {
        const container = document.getElementById('examSchedulesContainer');
        const { filters } = this.state;

        let filtered = this.state.examSchedules;

        if (filters.examType) {
            filtered = filtered.filter(s => s.exam_type === filters.examType);
        }
        if (filters.program) {
            filtered = filtered.filter(s => String(s.program_id) === String(filters.program));
        }
        if (filters.year) {
            filtered = filtered.filter(s => String(s.course_year_id) === String(filters.year));
        }
        if (filters.subject) {
            // Subject filter option value is the subject code
            filtered = filtered.filter(s => s.subject_code === filters.subject);
        }
        if (filters.status) {
            filtered = filtered.filter(s => s.status === filters.status);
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

        // Check overall status to set appropriate title
        const hasEntered = schedule.entries.some(e => e.status === 'entered');
        const hasVerified = schedule.entries.some(e => e.status === 'verified');

        let titleAction = 'Verify';
        if (this.state.userRole === 'principal' || this.state.userRole === 'super_admin') {
            if (hasVerified) {
                titleAction = 'Approve';
            } else if (hasEntered) {
                titleAction = 'Verify';
            }
        }

        // Populate modal
        document.getElementById('modalTitle').textContent = `${titleAction} Marks - ${schedule.subject}`;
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

        // Check the status of entries to enable/disable buttons
        const hasEnteredStatus = entries.some(e => e.status === 'entered');
        const hasVerifiedStatus = entries.some(e => e.status === 'verified');

        const verifyBtn = document.getElementById('verifyBtn');
        // Enable/disable verify button based on status and role
        if (verifyBtn) {
            verifyBtn.disabled = !hasEnteredStatus;
            verifyBtn.style.opacity = hasEnteredStatus ? '1' : '0.5';
        }

        let html = '';
        entries.forEach(entry => {
            const statusBadge = this.getStatusBadge(entry.status || 'pending');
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
            const res = await Api.post('/examination/marks-entries/verify/', {
                exam_schedule_id: this.state.currentSchedule.id,
                marks_entry_ids: entryIds
            });

            const newIds = Array.isArray(res?.notification_ids) ? res.notification_ids.filter(Boolean) : [];
            if (newIds.length > 0) {
                this.state.pendingMarksNotificationIds = this.state.pendingMarksNotificationIds.concat(newIds);
                const waBtn = document.getElementById('sendVerifiedMarksWhatsAppBtn');
                if (waBtn) {
                    waBtn.style.display = 'inline-flex';
                    waBtn.disabled = false;
                }
            }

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

    async sendVerifiedMarksWhatsApp() {
        if (this.state.sendingVerifiedMarks) return;
        const ids = this.state.pendingMarksNotificationIds.slice();
        if (ids.length === 0) {
            Utils.showToast('No verified marks notifications to send yet. Verify marks first.', 'warning');
            return;
        }

        this.state.sendingVerifiedMarks = true;
        const btn = document.getElementById('sendVerifiedMarksWhatsAppBtn');
        if (btn) {
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i><span>Sending...</span>';
        }

        let sent = 0;
        let failed = 0;
        const errors = [];
        for (const id of ids) {
            try {
                const res = await Api.post(`/notifications/${id}/send-whatsapp/`);
                sent += res?.sent || 1;
            } catch (error) {
                failed += 1;
                errors.push(error?.data?.error || error?.data?.detail || 'send failed');
            }
        }

        this.state.pendingMarksNotificationIds = [];
        this.state.sendingVerifiedMarks = false;
        if (btn) {
            btn.style.display = 'inline-flex';
            btn.innerHTML = '<i class="fab fa-whatsapp"></i><span>Send Verified Marks WhatsApp</span>';
        }

        if (failed === 0) {
            Utils.showToast(`Verified marks WhatsApp sent to ${sent} recipient(s).`, 'success');
        } else {
            Utils.showToast(`${sent} sent, ${failed} failed. ${errors.join('; ')}`, 'warning');
        }
    },

    resetFilters() {
        this.state.filters = { examType: '', program: '', year: '', subject: '', status: '' };
        document.getElementById('examTypeFilter').value = '';
        document.getElementById('programFilter').value = '';
        document.getElementById('yearFilter').innerHTML = '<option value="">All Years</option>';
        document.getElementById('yearFilter').disabled = true;
        this.renderSubjectOptions((this.state.filterOptions.subjects || []).map(s => ({
            code: s.subject__code,
            name: s.subject__name
        })));
        document.getElementById('statusFilter').value = '';
        this.renderExamSchedules();
    },

    getStatusBadge(status) {
        const badges = {
            'entered': '<span class="badge badge-warning">Entered</span>',
            'pending': '<span class="badge badge-warning">Pending Verification</span>',
            'verified': '<span class="badge badge-info">Verified</span>',
            'approved': '<span class="badge badge-success">Approved</span>',
            'rejected': '<span class="badge badge-danger">Rejected</span>'
        };
        return badges[status] || '<span class="badge badge-secondary">Unknown</span>';
    }
};
