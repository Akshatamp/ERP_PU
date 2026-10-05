const MyMarks = {

    state: {
        page: 1,
        totalPages: 1,
        count: 0,
        marks: [],
        search: '',
        examTypeFilter: '',
        examTypes: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        const user = Api.getUser();

        if (role !== 'student' || !user || !user.student_profile) {
            document.getElementById('accessDenied').style.display = 'block';
            return;
        }

        const fullName = `${user.first_name || ''} ${user.last_name || ''}`.trim() || 'Student';
        const roll = user.student_profile.roll_number || user.student_profile.student_id || '';
        document.getElementById('studentInfo').textContent = roll ? `${fullName} (${roll})` : fullName;
        document.getElementById('marksSection').style.display = 'block';

        this.bindEvents();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('searchInput').addEventListener('input', Utils.debounce((e) => {
            this.state.search = e.target.value.trim().toLowerCase();
            this.state.page = 1;
            this.renderTable();
        }, 300));

        document.getElementById('examTypeFilter').addEventListener('change', (e) => {
            this.state.examTypeFilter = e.target.value;
            this.state.page = 1;
            this.renderTable();
        });

        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());
    },

    async loadData() {
        Utils.showLoading('marksBody');

        try {
            const params = {
                page: this.state.page,
                page_size: 50
            };

            const response = await Api.get('/examination/marks-entries/', params);
            const results = response.results || response || [];
            this.state.totalPages = response.total_pages || 1;
            this.state.count = response.count ?? results.length;
            this.state.marks = results;

            this.collectExamTypes(results);
            this.renderTable();
            Utils.renderPagination(
                'pagination-container',
                this.state.page,
                this.state.totalPages,
                'MyMarks.goTo'
            );
        } catch (error) {
            Utils.showError('marksBody', 'Failed to load marks. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());
        }
    },

    collectExamTypes(results) {
        const seen = new Set(this.state.examTypes.map(t => t.value));
        results.forEach(m => {
            const name = m.exam_type_name;
            if (name && !seen.has(name)) {
                seen.add(name);
                this.state.examTypes.push({ value: name, label: name });
            }
        });

        const select = document.getElementById('examTypeFilter');
        const current = this.state.examTypeFilter;
        select.innerHTML = '<option value="">All Exam Types</option>' + this.state.examTypes
            .map(t => `<option value="${Utils.escapeHtml(t.value)}">${Utils.escapeHtml(t.label)}</option>`)
            .join('');
        select.value = current;
    },

    getFilteredMarks() {
        return this.state.marks.filter(m => {
            if (this.state.examTypeFilter && m.exam_type_name !== this.state.examTypeFilter) return false;
            if (this.state.search) {
                const haystack = `${m.subject_code || ''} ${m.subject_name || ''} ${m.exam_type_name || ''}`.toLowerCase();
                if (!haystack.includes(this.state.search)) return false;
            }
            return true;
        });
    },

    renderTable() {
        const tbody = document.getElementById('marksBody');
        const filtered = this.getFilteredMarks();

        if (!filtered.length) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No marks available yet. Marks appear once exams are completed and approved.</td></tr>';
            return;
        }

        tbody.innerHTML = filtered.map(m => {
            const max = Number(m.max_marks) || 0;
            const marks = m.is_absent ? null : Number(m.marks_obtained);
            const passMarks = m.pass_marks != null ? Number(m.pass_marks) : Math.ceil(0.4 * max);
            const pct = (marks != null && max > 0) ? Math.round((marks / max) * 1000) / 10 : null;
            const isPass = marks != null && marks >= passMarks;

            let resultCell;
            if (m.is_absent) {
                resultCell = '<span class="badge badge-danger">Absent</span>';
            } else {
                resultCell = `
                    <div><strong>${marks}</strong> / ${max}${pct != null ? ` <span class="text-secondary">(${pct}%)</span>` : ''}</div>
                    ${isPass
                        ? '<span class="badge badge-success">Pass</span>'
                        : '<span class="badge badge-danger">Fail</span>'}
                `;
            }

            return `
                <tr>
                    <td>${m.exam_date ? Utils.formatDate(m.exam_date) : '-'}</td>
                    <td>
                        <div><strong>${Utils.escapeHtml(m.subject_code || '-')}</strong></div>
                        <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(m.subject_name || '-')}</div>
                    </td>
                    <td><span class="badge badge-secondary">${Utils.escapeHtml(m.exam_type_name || '-')}</span></td>
                    <td>${m.is_absent ? '-' : `<strong>${marks}</strong>`}</td>
                    <td>${max || '-'}</td>
                    <td>${resultCell}</td>
                </tr>
            `;
        }).join('');
    },

    goTo(page) {
        this.state.page = page;
        this.loadData();
    },

    resetFilters() {
        this.state.search = '';
        this.state.examTypeFilter = '';
        this.state.page = 1;
        document.getElementById('searchInput').value = '';
        document.getElementById('examTypeFilter').value = '';
        this.renderTable();
    }
};
