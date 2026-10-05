const ViewMarksPage = {

    state: {
        marks: [],
        page: 1,
        totalPages: 1,
        count: 0,
        filters: {
            exam: '',
            status: '',
            search: ''
        },
        scheduleId: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Read-only scores page: faculty, HOD, principal, super admin, admin staff
        if (!Auth.hasAnyRole('super_admin', 'admin_staff', 'principal', 'hod', 'faculty')) {
            Utils.showToast('You do not have permission to view this page', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        // Deep-link: /exams/view-marks/?schedule=<id>
        const params = new URLSearchParams(window.location.search);
        const schedule = params.get('schedule');
        if (schedule && !isNaN(parseInt(schedule))) {
            this.state.scheduleId = parseInt(schedule);
            this.state.filters.exam = String(this.state.scheduleId);
        }

        this.bindEvents();
        this.loadExamOptions();
        this.loadMarks();
    },

    bindEvents() {
        document.getElementById('examFilter').addEventListener('change', (e) => {
            this.state.filters.exam = e.target.value;
            this.state.page = 1;
            this.loadMarks();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.filters.status = e.target.value;
            this.state.page = 1;
            this.loadMarks();
        });

        const searchInput = document.getElementById('studentSearch');
        searchInput.addEventListener('input', Utils.debounce((e) => {
            this.state.filters.search = e.target.value.trim().toLowerCase();
            this.state.page = 1;
            this.loadMarks();
        }, 300));

        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());
    },

    async loadExamOptions() {
        const select = document.getElementById('examFilter');
        try {
            const response = await Api.get('/examination/exam-schedules/', { page_size: 100 });
            const schedules = response.results || response || [];

            select.innerHTML = '<option value="">All Exams</option>';
            schedules.forEach(s => {
                const label = `${s.exam_type_code || ''} - ${s.subject_code || s.subject_name || ''} (${s.section_name || 'All Sections'}) ${s.exam_date || ''}`.trim();
                const option = document.createElement('option');
                option.value = s.id;
                option.textContent = label;
                select.appendChild(option);
            });

            if (this.state.filters.exam) {
                select.value = this.state.filters.exam;
            }
        } catch (error) {
            console.error('Failed to load exam options:', error);
            select.innerHTML = '<option value="">All Exams</option>';
        }
    },

    async loadMarks() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">Loading marks...</td></tr>';

        try {
            const params = {
                page: this.state.page,
                page_size: 50
            };
            if (this.state.filters.exam) params.exam_schedule = this.state.filters.exam;
            if (this.state.filters.status) params.status = this.state.filters.status;

            const response = await Api.get('/examination/marks-entries/', params);
            let results = response.results || response || [];
            this.state.totalPages = response.total_pages || 1;
            this.state.count = response.count ?? results.length;

            // Client-side student search (server filter is by student pk)
            if (this.state.filters.search) {
                const q = this.state.filters.search;
                results = results.filter(m =>
                    (m.student_name || '').toLowerCase().includes(q) ||
                    (m.student_id || '').toLowerCase().includes(q) ||
                    (m.roll_number || '').toLowerCase().includes(q)
                );
            }

            this.state.marks = results;
            this.renderTable();
            this.renderPagination();
        } catch (error) {
            console.error('Failed to load marks:', error);
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load marks</td></tr>';
        }
    },

    renderTable() {
        const tbody = document.getElementById('tableBody');
        document.getElementById('totalCount').textContent = this.state.count;

        if (this.state.marks.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No marks found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.marks.map(m => {
            const initials = ((m.student_name?.[0] || '') + (m.student_name?.[1] || '')).toUpperCase();
            return `
                <tr>
                    <td><span class="badge badge-info">${Utils.escapeHtml(m.roll_number || m.student_id || '-')}</span></td>
                    <td>
                        <div style="display: flex; align-items: center; gap: 10px;">
                            <div class="user-avatar-sm">${Utils.escapeHtml(initials)}</div>
                            <div>
                                <div class="font-weight-bold">${Utils.escapeHtml(m.student_name || '-')}</div>
                                <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(m.student_id || '')}</div>
                            </div>
                        </div>
                    </td>
                    <td>
                        <div><strong>${Utils.escapeHtml(m.subject_code || '-')}</strong></div>
                        <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(m.subject_name || '-')}</div>
                    </td>
                    <td><span class="badge badge-secondary">${Utils.escapeHtml(m.exam_type_name || '-')}</span></td>
                    <td>${m.exam_date ? Utils.formatDate(m.exam_date) : '-'}</td>
                    <td>
                        ${m.is_absent
                            ? '<span class="badge badge-danger">AB</span>'
                            : `<strong>${m.marks_obtained}</strong> <span class="text-secondary">/ ${m.max_marks}</span>`}
                    </td>
                    <td>${m.is_absent ? '<span class="badge badge-danger">Yes</span>' : '<span class="badge badge-success">No</span>'}</td>
                    <td>${this.getStatusBadge(m.status)}</td>
                    <td>${Utils.escapeHtml(m.entered_by_name || 'System')}</td>
                </tr>
            `;
        }).join('');
    },

    getStatusBadge(status) {
        const badges = {
            'entered': '<span class="badge badge-warning">Entered</span>',
            'verified': '<span class="badge badge-info">Verified</span>',
            'approved': '<span class="badge badge-success">Approved</span>',
            'rejected': '<span class="badge badge-danger">Rejected</span>'
        };
        return badges[status] || `<span class="badge badge-secondary">${Utils.escapeHtml(status || '-')}</span>`;
    },

    renderPagination() {
        if (typeof Utils.renderPagination === 'function') {
            Utils.renderPagination('pagination-container', this.state.page, this.state.totalPages, 'ViewMarksPage.goTo');
        }
    },

    goTo(page) {
        this.state.page = page;
        this.loadMarks();
    },

    resetFilters() {
        this.state.filters = { exam: '', status: '', search: '' };
        this.state.page = 1;
        document.getElementById('examFilter').value = '';
        document.getElementById('statusFilter').value = '';
        document.getElementById('studentSearch').value = '';
        this.loadMarks();
    }
};
