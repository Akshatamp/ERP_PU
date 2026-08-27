const EditMarksPage = {

    state: {
        exams: [],
        marksCount: {},
        page: 1,
        totalPages: 1,
        count: 0,
        filters: {
            examType: '',
            status: '',
            entry: '',
            search: ''
        }
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Faculty, HOD, Principal, Admin Staff, Super Admin can edit marks
        if (!Auth.hasAnyRole('super_admin', 'admin_staff', 'principal', 'hod', 'faculty')) {
            Utils.showToast('You do not have permission to view this page', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadExamTypes();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('examTypeFilter').addEventListener('change', (e) => {
            this.state.filters.examType = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.filters.status = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('entryFilter').addEventListener('change', (e) => {
            this.state.filters.entry = e.target.value;
            this.renderTable();
        });

        const searchInput = document.getElementById('searchInput');
        searchInput.addEventListener('input', Utils.debounce((e) => {
            this.state.filters.search = e.target.value.trim().toLowerCase();
            this.state.page = 1;
            this.renderTable();
        }, 300));

        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());
    },

    async loadExamTypes() {
        const select = document.getElementById('examTypeFilter');
        try {
            const response = await Api.get('/examination/exam-types/', { page_size: 100 });
            const types = response.results || response || [];
            select.innerHTML = '<option value="">All Exam Types</option>';
            types.forEach(t => {
                const option = document.createElement('option');
                option.value = t.id;
                option.textContent = `${t.code} - ${t.name}`;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load exam types:', error);
            select.innerHTML = '<option value="">All Exam Types</option>';
        }
    },

    async loadData() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">Loading exams...</td></tr>';

        try {
            // Server-side scoping: faculty see only their allocated subjects'
            // exams; HOD their department; admins everything
            const params = { page: this.state.page, page_size: 20 };
            if (this.state.filters.examType) params.exam_type = this.state.filters.examType;
            if (this.state.filters.status) params.status = this.state.filters.status;

            const [examsResponse, marksResponse] = await Promise.all([
                Api.get('/examination/exam-schedules/', params),
                Api.get('/examination/marks-entries/', { page_size: 100 })
            ]);

            const exams = examsResponse.results || examsResponse || [];
            this.state.totalPages = examsResponse.total_pages || 1;
            this.state.count = examsResponse.count ?? exams.length;

            // Count existing marks entries per exam schedule
            const marksList = marksResponse.results || marksResponse || [];
            const counts = {};
            marksList.forEach(m => {
                const sid = m.exam_schedule;
                counts[sid] = (counts[sid] || 0) + 1;
            });
            this.state.marksCount = counts;
            this.state.exams = exams;

            this.renderTable();
            this.renderPagination();
        } catch (error) {
            console.error('Failed to load exams:', error);
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load exams</td></tr>';
        }
    },

    renderTable() {
        const tbody = document.getElementById('tableBody');
        document.getElementById('totalCount').textContent = this.state.count;

        let filtered = this.state.exams;

        if (this.state.filters.search) {
            const q = this.state.filters.search;
            filtered = filtered.filter(e =>
                (e.subject_name || '').toLowerCase().includes(q) ||
                (e.subject_code || '').toLowerCase().includes(q) ||
                (e.program_name || '').toLowerCase().includes(q) ||
                (e.section_name || '').toLowerCase().includes(q) ||
                (e.exam_type_name || '').toLowerCase().includes(q)
            );
        }

        if (this.state.filters.entry === 'entered') {
            filtered = filtered.filter(e => (this.state.marksCount[e.id] || 0) > 0);
        } else if (this.state.filters.entry === 'pending') {
            filtered = filtered.filter(e => (this.state.marksCount[e.id] || 0) === 0);
        }

        if (filtered.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No exams found matching the criteria</td></tr>';
            return;
        }

        tbody.innerHTML = filtered.map(item => {
            const entered = this.state.marksCount[item.id] || 0;
            // Same gating as the Exam Schedule page: marks editable unless cancelled
            const canEditMarks = ['scheduled', 'in_progress', 'completed'].includes(item.status);

            return `
                <tr>
                    <td>${Utils.escapeHtml(item.program_name || '-')}</td>
                    <td>${this.getExamTypeBadge(item.exam_type_code)}</td>
                    <td>
                        <span class="badge badge-info">${Utils.escapeHtml(item.subject_code || '-')}</span>
                        <div style="font-size: 12px;">${Utils.escapeHtml(item.subject_name || '-')}</div>
                    </td>
                    <td>Section ${Utils.escapeHtml(item.section_name || '-')}</td>
                    <td>${item.exam_date ? Utils.formatDate(item.exam_date) : '-'}</td>
                    <td>${item.start_time && item.end_time ? `${item.start_time} - ${item.end_time}` : '-'}</td>
                    <td>${Utils.getStatusBadge(item.status || 'scheduled')}</td>
                    <td>
                        ${entered > 0
                            ? `<span class="badge badge-success">${entered} entered</span>`
                            : '<span class="badge badge-warning">Not entered</span>'}
                    </td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="EditMarksPage.editMarks('${item.id}')" ${!canEditMarks ? 'disabled title="Marks cannot be edited for cancelled exams"' : 'title="Enter / Edit Marks"'}>
                            <i class="fas fa-pen-to-square"></i> Edit Marks
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    getExamTypeBadge(code) {
        if (!code) return '<span class="badge badge-secondary">-</span>';
        const map = {
            'IA1': 'primary', 'IA2': 'info', 'IA3': 'warning',
            'MID': 'warning', 'SEE': 'danger', 'FINAL': 'danger'
        };
        const color = map[code.toUpperCase()] || 'secondary';
        return `<span class="badge badge-${color}">${Utils.escapeHtml(code)}</span>`;
    },

    editMarks(id) {
        window.location.href = `/exams/marks/${id}/`;
    },

    renderPagination() {
        if (typeof Utils.renderPagination === 'function') {
            Utils.renderPagination('pagination-container', this.state.page, this.state.totalPages, 'EditMarksPage.goTo');
        }
    },

    goTo(page) {
        this.state.page = page;
        this.loadData();
    },

    resetFilters() {
        this.state.filters = { examType: '', status: '', entry: '', search: '' };
        this.state.page = 1;
        document.getElementById('examTypeFilter').value = '';
        document.getElementById('statusFilter').value = '';
        document.getElementById('entryFilter').value = '';
        document.getElementById('searchInput').value = '';
        this.loadData();
    }
};
