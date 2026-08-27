const AttendanceSummary = {
    state: {
        isStudent: false,
        isPrincipal: false,
        studentId: null,
        academicYears: [],
        departments: [],
        programs: [],
        searchResults: [],
        allStudentsData: [],
        currentPage: 1,
        searchTimeout: null,
        viewMode: 'list'
    },

    async init() {
        if (!Auth.requireAuth()) return;

        const user = Api.getUser();
        this.state.isStudent = Auth.hasRole('student');
        this.state.isPrincipal = Auth.hasRole('principal');
        this.state.isFaculty = Auth.hasRole('faculty');
        this.state.isHod = Auth.hasRole('hod');

        this.bindEvents();

        // Faculty: their students are fixed by allocated sections - hide the
        // AY/Dept/Program selectors (and skip loading them so no stale params
        // are sent). HOD: department is implicit - hide it only.
        if (this.state.isFaculty) {
            this.hideFilters(['academicYearFilter', 'departmentFilter', 'programFilter']);
            this.toggleFacultyLanguageFilter();
        } else {
            if (this.state.isHod) {
                this.hideFilters(['departmentFilter']);
            }
            await this.loadAcademicYears();
            await this.loadDepartments();
            await this.loadPrograms();
        }

        if (this.state.isStudent && user?.student_profile?.id) {
            this.state.studentId = user.student_profile.id;
            document.getElementById('studentView').style.display = 'block';
            this.loadSummary();
        } else {
            document.getElementById('filterBar').style.display = 'flex';
            this.setupSearch();

            // Deep-link support (e.g. from Defaulter page): /attendance/summary/?student=<id>&name=<name>
            const params = new URLSearchParams(window.location.search);
            const linkedStudentId = params.get('student');
            let linkedStudentName = params.get('name') || '';
            try { linkedStudentName = decodeURIComponent(linkedStudentName); } catch (e) { /* keep raw */ }

            if (linkedStudentId && !isNaN(parseInt(linkedStudentId))) {
                this.selectStudent(parseInt(linkedStudentId), linkedStudentName);
            } else {
                this.showStudentList();
                this.loadAllStudentsSummary();
            }
        }
    },

    hideFilters(ids) {
        ids.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.style.display = 'none';
        });
    },

    // The Language filter only makes sense for faculty who teach a language
    // elective; hide it for everyone else. For language faculty, rebuild the
    // options from their own subjects so the values are the REAL subject
    // codes (institutions use e.g. "01"/"02" instead of HIN/KAN/SAN).
    async toggleFacultyLanguageFilter() {
        try {
            const response = await Api.get('/academic/faculty-subject-allocations/', { is_active: true });
            const allocs = response.results || response || [];

            const isLanguage = (a) => {
                const code = (a.course_subject_code || '').toUpperCase();
                const name = (a.course_subject_name || '').toUpperCase();
                return ['HIN', 'KAN', 'SAN'].includes(code) || /HINDI|KANNADA|SANSKRIT/.test(name);
            };

            const languageAllocs = allocs.filter(isLanguage);

            if (languageAllocs.length === 0) {
                this.hideFilters(['languageFilter']);
                return;
            }

            const byCode = new Map();
            languageAllocs.forEach(a => {
                const code = (a.course_subject_code || '').trim();
                if (code && !byCode.has(code)) {
                    byCode.set(code, a.course_subject_name || code);
                }
            });

            const select = document.getElementById('languageFilter');
            if (select) {
                select.innerHTML = '<option value="">Language</option>';
                byCode.forEach((name, code) => {
                    const option = document.createElement('option');
                    option.value = code;
                    option.textContent = Utils.escapeHtml(name);
                    select.appendChild(option);
                });
            }
        } catch (error) {
            console.warn('Could not determine language allocations:', error);
        }
    },

    bindEvents() {
        const resetFilters = document.getElementById('resetFilters');
        if (resetFilters) {
            resetFilters.addEventListener('click', () => this.resetFilters());
        }

        const academicYearFilter = document.getElementById('academicYearFilter');
        if (academicYearFilter) {
            academicYearFilter.addEventListener('change', () => {
                if (this.state.viewMode === 'list') {
                    this.loadAllStudentsSummary();
                } else if (this.state.studentId) {
                    this.loadSummary();
                }
            });
        }

        // Department filter handler
        const departmentFilter = document.getElementById('departmentFilter');
        if (departmentFilter) {
            departmentFilter.addEventListener('change', () => {
                this.state.currentPage = 1;
                if (this.state.viewMode === 'list') {
                    this.loadAllStudentsSummary();
                } else if (this.state.studentId) {
                    this.loadSummary();
                }
            });
        }

        // Program filter handler
        const programFilter = document.getElementById('programFilter');
        if (programFilter) {
            programFilter.addEventListener('change', () => {
                this.state.currentPage = 1;
                if (this.state.viewMode === 'list') {
                    this.loadAllStudentsSummary();
                } else if (this.state.studentId) {
                    this.loadSummary();
                }
            });
        }

        // Date from filter handler
        const dateFromFilter = document.getElementById('dateFromFilter');
        if (dateFromFilter) {
            dateFromFilter.addEventListener('change', () => {
                this.state.currentPage = 1;
                if (this.state.viewMode === 'list') {
                    this.loadAllStudentsSummary();
                } else if (this.state.studentId) {
                    this.loadSummary();
                }
            });
        }

        // Date to filter handler
        const dateToFilter = document.getElementById('dateToFilter');
        if (dateToFilter) {
            dateToFilter.addEventListener('change', () => {
                this.state.currentPage = 1;
                if (this.state.viewMode === 'list') {
                    this.loadAllStudentsSummary();
                } else if (this.state.studentId) {
                    this.loadSummary();
                }
            });
        }

        // Language filter handler
        const languageFilter = document.getElementById('languageFilter');
        if (languageFilter) {
            languageFilter.addEventListener('change', () => {
                this.state.currentPage = 1;
                if (this.state.viewMode === 'list') {
                    this.loadAllStudentsSummary();
                } else if (this.state.studentId) {
                    this.loadSummary();
                }
            });
        }

        const backToListBtn = document.getElementById('backToListBtn');
        if (backToListBtn) {
            backToListBtn.addEventListener('click', () => this.showStudentList());
        }
    },

    showStudentList() {
        this.state.viewMode = 'list';
        this.state.studentId = null;
        document.getElementById('studentView').style.display = 'none';
        document.getElementById('studentListView').style.display = 'block';
        document.getElementById('studentSearch').value = '';
        document.getElementById('selectedStudentId').value = '';
        this.loadAllStudentsSummary();
    },

    showStudentDetail() {
        this.state.viewMode = 'detail';
        document.getElementById('studentListView').style.display = 'none';
        document.getElementById('studentView').style.display = 'block';
    },

    setupSearch() {
        const searchInput = document.getElementById('studentSearch');
        if (!searchInput) return;

        searchInput.addEventListener('input', Utils.debounce((e) => {
            const query = e.target.value.trim();
            this.state.currentPage = 1;
            this.loadAllStudentsSummary(query);
        }, 300));
    },

    selectStudent(studentId, name) {
        this.state.studentId = studentId;
        document.getElementById('selectedStudentId').value = studentId;
        document.getElementById('studentSearch').value = name;
        this.showStudentDetail();
        this.loadSummary();
    },

    async loadAcademicYears() {
        try {
            const response = await Api.get('/academic/academic-years/');
            this.state.academicYears = response.results || response;

            const select = document.getElementById('academicYearFilter');
            select.innerHTML = '<option value="">Academic Year</option>';

            this.state.academicYears.forEach(year => {
                const option = document.createElement('option');
                option.value = year.id;
                option.textContent = Utils.escapeHtml(year.year || year.name || `${year.start_year}-${year.end_year}`);
                select.appendChild(option);
            });

            const currentYear = this.state.academicYears.find(y => y.is_current);
            if (currentYear) {
                select.value = currentYear.id;
            }
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },

    async loadDepartments() {
        try {
            const response = await Api.get('/academic/departments/');
            this.state.departments = response.results || response;

            const select = document.getElementById('departmentFilter');
            select.innerHTML = '<option value="">Department</option>';

            this.state.departments.forEach(dept => {
                const option = document.createElement('option');
                option.value = dept.id;
                option.textContent = Utils.escapeHtml(dept.name);
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load departments:', error);
        }
    },

    async loadPrograms() {
        try {
            const response = await Api.get('/academic/programs/');
            this.state.programs = response.results || response;

            const select = document.getElementById('programFilter');
            select.innerHTML = '<option value="">Program</option>';

            this.state.programs.forEach(prog => {
                const option = document.createElement('option');
                option.value = prog.id;
                option.textContent = Utils.escapeHtml(prog.name);
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load programs:', error);
        }
    },

    async loadSummary() {
        if (!this.state.studentId) return;

        const tbody = document.getElementById('detailTableBody');
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading...</td></tr>';

        try {
            const params = { student_id: this.state.studentId };
            const academicYearId = document.getElementById('academicYearFilter').value;
            const departmentId = document.getElementById('departmentFilter').value;
            const programId = document.getElementById('programFilter').value;

            if (academicYearId) params.academic_year_id = academicYearId;
            if (departmentId) params.department_id = departmentId;
            if (programId) params.program_id = programId;

            // Add date filters
            const dateFrom = document.getElementById('dateFromFilter')?.value;
            const dateTo = document.getElementById('dateToFilter')?.value;

            if (dateFrom) params.date_from = dateFrom;
            if (dateTo) params.date_to = dateTo;

            const response = await Api.get('/attendance/student-summary/', params);
            this.renderSummary(response);
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load attendance summary</td></tr>';
            console.error('Failed to load summary:', error);
        }
    },

    renderSummary(data) {
        const tbody = document.getElementById('detailTableBody');
        const overallDiv = document.getElementById('overallPercentage');

        const overall = data.overall_percentage || 0;
        overallDiv.textContent = overall.toFixed(1) + '%';
        overallDiv.className = 'att-percentage-large ' + this.getPercentageColorClass(overall);

        const subjectWise = data.subjects || data.subject_wise || [];

        if (subjectWise.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No attendance records found</td></tr>';
            return;
        }

        tbody.innerHTML = subjectWise.map(subject => {
            const percentage = subject.percentage || 0;
            const progressClass = this.getProgressClass(percentage);
            const statusBadge = this.getStatusBadge(percentage);

            return `
                <tr>
                    <td><span class="badge badge-info">${Utils.escapeHtml(subject.subject_code || '-')}</span></td>
                    <td>${Utils.escapeHtml(subject.subject_name || '-')}</td>
                    <td>${subject.total_classes || 0}</td>
                    <td style="color: var(--success); font-weight: 600;">${subject.present_count || 0}</td>
                    <td style="color: var(--danger); font-weight: 600;">${subject.absent_count || 0}</td>
                    <td style="color: var(--warning); font-weight:600;">${subject.leave_count || 0}</td>
                    <td style="width: 200px;">
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <div class="progress-container" style="flex: 1;">
                                <div class="progress-bar ${progressClass}" style="width: ${percentage}%"></div>
                            </div>
                            <span style="font-weight: 600; font-size: 13px; min-width: 45px;">${percentage.toFixed(1)}%</span>
                        </div>
                    </td>
                    <td>${statusBadge}</td>
                </tr>
            `;
        }).join('');
    },

    getPercentageColorClass(percentage) {
        if (percentage >= 85) return 'green';
        if (percentage >= 75) return 'yellow';
        return 'red';
    },

    getProgressClass(percentage) {
        if (percentage >= 85) return 'progress-success';
        if (percentage >= 75) return 'progress-warning';
        return 'progress-danger';
    },

    getStatusBadge(percentage) {
        if (percentage >= 75) {
            return '<span class="badge badge-success">Safe</span>';
        } else {
            return '<span class="badge badge-danger">Defaulter</span>';
        }
    },

    resetFilters() {
        document.getElementById('studentSearch').value = '';
        document.getElementById('selectedStudentId').value = '';
        document.getElementById('departmentFilter').value = '';
        document.getElementById('programFilter').value = '';
        document.getElementById('academicYearFilter').value = '';
        document.getElementById('dateFromFilter').value = '';
        document.getElementById('dateToFilter').value = '';
        document.getElementById('languageFilter').value = '';

        if (this.state.isStudent) {
            this.loadSummary();
        } else {
            this.showStudentList();
        }
    },

    goTo(page) {
        this.state.currentPage = page;
        this.loadAllStudentsSummary(document.getElementById('studentSearch').value.trim());
    },

    async loadAllStudentsSummary(searchQuery = '') {
        const tbody = document.getElementById('studentListBody');
        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">Loading students...</td></tr>';

        try {
            const params = { is_active: true, page: this.state.currentPage };
            if (searchQuery) {
                params.search = searchQuery;
            }

            // Add filters
            const academicYearId = document.getElementById('academicYearFilter')?.value;
            const departmentId = document.getElementById('departmentFilter')?.value;
            const programId = document.getElementById('programFilter')?.value;
            const language = document.getElementById('languageFilter')?.value;
            const dateFrom = document.getElementById('dateFromFilter')?.value;
            const dateTo = document.getElementById('dateToFilter')?.value;

            if (academicYearId) params.academic_year_id = academicYearId;
            if (departmentId) params.department_id = departmentId;
            if (programId) params.program_id = programId;
            if (language) params.language = language;
            if (dateFrom) params.date_from = dateFrom;
            if (dateTo) params.date_to = dateTo;

            const response = await Api.get('/attendance/all-students-summary/', params);
            const students = response.results || [];

            if (students.length === 0) {
                tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No students found</td></tr>';
                return;
            }

            tbody.innerHTML = students.map(student => `
                <tr>
                    <td><code>${Utils.escapeHtml(student.student_id || '-')}</code></td>
                    <td>${Utils.escapeHtml(`${student.first_name || ''} ${student.last_name || ''}`.trim() || '-')}</td>
                    <td>${Utils.escapeHtml(student.current_section_name || '-')}</td>
                    <td>${Utils.escapeHtml(student.program_name || '-')}</td>
                    <td>${Utils.escapeHtml(student.current_year_name || student.current_semester_name || '-')}</td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="AttendanceSummary.selectStudent('${student.id}', '${Utils.escapeHtml(student.first_name)} ${Utils.escapeHtml(student.last_name)}')">
                            <i class="fas fa-eye"></i> View
                        </button>
                    </td>
                </tr>
            `).join('');

            // Render pagination
            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'AttendanceSummary.goTo');

        } catch (error) {
            console.error('Failed to load students:', error);
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load students</td></tr>';
        }
    }
};


