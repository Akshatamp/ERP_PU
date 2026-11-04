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
            await this.toggleFacultyLanguageFilter();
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
            document.getElementById('filterBar').style.display = 'flex';

            // Students only need the Subject / Academic Year / date filters -
            // the search box, dept/program selectors and language dropdown are
            // staff tools
            this.hideFilters(['studentSearch', 'departmentFilter', 'programFilter', 'languageFilter']);
            await this.loadAcademicYears();
            // No explicit AY selection: the backend resolves the student's
            // own section year (auto-selecting "current" could hide data)
            document.getElementById('academicYearFilter').value = '';

            // Students land directly in the single-student detail view - mark
            // it so filter change handlers route to loadSummary() (the detail
            // loader) instead of the staff list loader
            this.state.viewMode = 'detail';

            await this.loadStudentSubjects();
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
            if (el) {
                // Hide the wrapping group (e.g. search box wrapper) so no
                // leftover icons/containers stay visible
                const wrapper = el.closest('.student-search-wrapper, .form-group');
                (wrapper || el).style.display = 'none';
            }
        });
    },

    // Load the given student's registered subjects (My Subjects semantics)
    // and use them to build the Subject dropdown + scope the Language
    // dropdown to the student's registered language elective(s) only.
    // Without studentId the logged-in student's own subjects are used.
    async loadStudentSubjects(studentId = null) {
        const subjectSelect = document.getElementById('subjectFilter');
        const languageSelect = document.getElementById('languageFilter');
        if (!subjectSelect || !languageSelect) return;

        try {
            const params = studentId ? { student_id: studentId } : {};
            const response = await Api.get('/student/my-subjects/', params);
            const subjects = response.results || response || [];

            this.state.studentSubjects = subjects;
            subjectSelect.innerHTML = '<option value="">All Subjects</option>';
            subjects.forEach(sub => {
                const option = document.createElement('option');
                option.value = sub.course_subject;
                option.textContent = `${Utils.escapeHtml(sub.subject_code || '')} - ${Utils.escapeHtml(sub.subject_name || '')}`;
                subjectSelect.appendChild(option);
            });
            subjectSelect.style.display = subjects.length > 0 ? 'inline-block' : 'none';

            // Scope the Language dropdown to the student's registered
            // language electives only (institutions use real subject codes
            // like "01"/"02", so match by name too)
            const isLanguage = (s) => {
                const code = (s.subject_code || '').toUpperCase();
                const name = (s.subject_name || '').toUpperCase();
                return ['HIN', 'KAN', 'SAN'].includes(code) || /HINDI|KANNADA|SANSKRIT/.test(name);
            };

            const languageSubjects = subjects.filter(s => s.is_elective && isLanguage(s));

            if (languageSubjects.length === 0) {
                languageSelect.style.display = 'none';
                return;
            }

            languageSelect.style.display = 'inline-block';
            languageSelect.innerHTML = '<option value="">Language</option>';
            languageSubjects.forEach(sub => {
                const option = document.createElement('option');
                // Value is the course_subject id: in detail mode choosing a
                // language is a shortcut for selecting that subject
                option.value = sub.course_subject;
                option.textContent = Utils.escapeHtml(sub.subject_name || sub.subject_code);
                languageSelect.appendChild(option);
            });
        } catch (error) {
            console.warn('Could not load student subjects:', error);
            subjectSelect.style.display = 'none';
        }
    },

    // The Language filter only makes sense for faculty who teach a language
    // elective; hide it for everyone else. For language faculty, rebuild the
    // options from their own subjects so the values are the REAL subject
    // codes (institutions use e.g. "01"/"02" instead of HIN/KAN/SAN).
    async toggleFacultyLanguageFilter() {
        try {
            const response = await Api.get('/academic/faculty-subject-allocations/', { is_active: true, page_size: 100 });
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

                // Auto-select when the faculty teaches exactly one language so
                // the roster loads with only their language students
                if (byCode.size === 1) {
                    select.value = [...byCode.keys()][0];
                }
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
            academicYearFilter.addEventListener('change', async () => {
                // AY is the primary filter - reload the program dropdown
                // scoped to it (resetting stale selections), then the data
                const ayId = academicYearFilter.value || null;
                document.getElementById('programFilter').value = '';
                if (!this.state.isStudent) {
                    await this.loadPrograms(ayId);
                }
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
                    // In detail mode the option value is a course_subject id
                    // (the student's registered language elective) - select
                    // the same subject in the Subject dropdown
                    const subjectFilter = document.getElementById('subjectFilter');
                    if (subjectFilter && languageFilter.value) {
                        subjectFilter.value = languageFilter.value;
                    }
                    this.loadSummary();
                }
            });
        }

        // Subject filter handler (single-student detail view)
        const subjectFilter = document.getElementById('subjectFilter');
        if (subjectFilter) {
            subjectFilter.addEventListener('change', () => {
                if (this.state.studentId) {
                    this.loadSummary();
                }
            });
        }

        const backToListBtn = document.getElementById('backToListBtn');
        if (backToListBtn) {
            backToListBtn.addEventListener('click', () => this.showStudentList());
        }

        const monthlyWhatsAppBtn = document.getElementById('sendMonthlyWhatsAppBtn');
        if (monthlyWhatsAppBtn) {
            monthlyWhatsAppBtn.addEventListener('click', () => this.sendMonthlyWhatsApp());
        }
    },

    showStudentList() {
        this.state.viewMode = 'list';
        this.state.studentId = null;

        // Restore staff list-mode filters: subject dropdown hidden, language
        // dropdown back to the generic code-based list (it filters the
        // student list server-side)
        const subjectFilter = document.getElementById('subjectFilter');
        if (subjectFilter) {
            subjectFilter.value = '';
            subjectFilter.style.display = 'none';
        }
        const languageSelect = document.getElementById('languageFilter');
        if (languageSelect && !this.state.isFaculty) {
            languageSelect.style.display = 'inline-block';
            languageSelect.innerHTML = `
                <option value="">Language</option>
                <option value="HIN">Hindi</option>
                <option value="KAN">Kannada</option>
                <option value="SAN">Sanskrit</option>`;
            languageSelect.value = '';
        } else if (this.state.isFaculty) {
            // Faculty language options are their own allocated language
            // subjects (code-based) - rebuild them after drill-down replaced
            // the dropdown with the student's electives
            this.toggleFacultyLanguageFilter();
        }

        document.getElementById('studentView').style.display = 'none';
        document.getElementById('studentListView').style.display = 'block';
        document.getElementById('studentSearch').value = '';
        document.getElementById('selectedStudentId').value = '';

        // Hide Send Monthly Attendance WhatsApp button
        const btn = document.getElementById('sendMonthlyWhatsAppBtn');
        if (btn) btn.style.display = 'none';

        this.loadAllStudentsSummary();
    },

    showStudentDetail() {
        this.state.viewMode = 'detail';
        document.getElementById('studentListView').style.display = 'none';
        document.getElementById('studentView').style.display = 'block';

        // Show Send Monthly Attendance WhatsApp button
        const btn = document.getElementById('sendMonthlyWhatsAppBtn');
        if (btn) btn.style.display = 'inline-flex';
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

        // Build the subject dropdown + scope the language dropdown to THIS
        // student's registered subjects, then load the summary
        this.loadStudentSubjects(studentId).then(() => this.loadSummary());
    },

    async sendMonthlyWhatsApp() {

        if (!this.state.studentId) {

            Utils.showToast('Please select a student first', 'warning');

            return;

        }

        const now = new Date();

        const month = now.getMonth() + 1;

        const year = now.getFullYear();

        try {

            const btn = document.getElementById('sendMonthlyWhatsAppBtn');

            const original = btn.innerHTML;

            btn.disabled = true;

            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';

            const result = await Api.post('/api/attendance/monthly-report/notify/', {

                student_id: this.state.studentId,

                month: month,

                year: year,

                force: true

            });

            Utils.showToast(result.message || 'Monthly attendance WhatsApp sent successfully', 'success');

            btn.innerHTML = original;

            btn.disabled = false;

        } catch (error) {

            console.error('Monthly attendance WhatsApp failed:', error);

            let errorMsg = 'Failed to send WhatsApp';

            if (error.data) {

                if (typeof error.data === 'string') errorMsg = error.data;

                else if (error.data.detail) errorMsg = error.data.detail;

                else if (error.data.message) errorMsg = error.data.message;

            }

            Utils.showToast(errorMsg, 'danger');

            const btn = document.getElementById('sendMonthlyWhatsAppBtn');

            if (btn) {

                btn.disabled = false;

                btn.innerHTML = '<i class="fab fa-whatsapp"></i><span>Send Monthly Attendance WhatsApp</span>';

            }

        }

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

            // No default selection: the roster stays unscoped until the
            // user picks a year (auto-selecting "current" could hide
            // sections that belong to a different academic year)
            select.value = '';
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

    async loadPrograms(ayId = null) {
        try {
            const params = {};
            if (ayId) params.academic_year = ayId;
            const response = await Api.get('/academic/programs/', params);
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

            // Subject filter (student self-view / staff drill-down)
            const subjectId = document.getElementById('subjectFilter')?.value;
            if (subjectId) params.course_subject_id = subjectId;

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
            const hasClasses = subject.percentage !== null && subject.percentage !== undefined;
            const percentage = hasClasses ? subject.percentage : 0;
            const progressClass = this.getProgressClass(percentage);
            const statusBadge = hasClasses
                ? this.getStatusBadge(percentage)
                : '<span class="badge badge-secondary">No Classes</span>';
            const codeLabel = subject.subject_code
                ? Utils.escapeHtml(subject.subject_code)
                : (subject.subject_name === 'General (Section-wide)' ? 'GENERAL' : '-');

            return `
                <tr>
                    <td><span class="badge badge-info">${codeLabel}</span></td>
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
                            <span style="font-weight: 600; font-size: 13px; min-width: 45px;">${hasClasses ? percentage.toFixed(1) + '%' : '—'}</span>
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
        const subjectFilter = document.getElementById('subjectFilter');
        if (subjectFilter) subjectFilter.value = '';

        if (this.state.isStudent) {
            // Students keep the default AY resolution (no explicit selection)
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


