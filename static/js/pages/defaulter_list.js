const DefaultersList = {

    state: {

        page: 1,

        academicYearFilter: '',

        programFilter: '',

        yearFilter: '',

        sectionFilter: '',

        subjectFilter: '',

        languageFilter: '',

        threshold: 75,

        academicYears: [],

        programs: [],

        years: [],

        sections: [],

        subjects: [],

        defaulters: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        this.bindEvents();



        // Faculty: sections/subjects come from their allocations - the
        // AY/Program/Year cascade is unnecessary
        if (Auth.hasRole('faculty')) {
            this.setupFacultyFilters();
        } else {
            this.loadAcademicYears();
        }

    },



    setupFacultyFilters() {

        ['academicYearFilter', 'programFilter', 'yearFilter'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.style.display = 'none';
        });

        this.loadFacultyFilterOptions();
        this.loadDefaulters();

    },



    async loadFacultyFilterOptions() {

        try {

            const [secResp, allocResp] = await Promise.all([
                Api.get('/academic/faculty-allocated-sections/'),
                Api.get('/academic/faculty-subject-allocations/', { is_active: true })
            ]);



            // Sections from this faculty's allocations
            const sections = secResp.results || secResp || [];
            this.state.sections = sections;

            const secSelect = document.getElementById('sectionFilter');
            secSelect.innerHTML = '<option value="">Section</option>';
            sections.forEach(sec => {
                const option = document.createElement('option');
                option.value = sec.id;
                option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;
                secSelect.appendChild(option);
            });



            // Subjects from the course years this faculty teaches
            const allocs = allocResp.results || allocResp || [];
            const yearIds = [...new Set(allocs.map(a => a.course_year).filter(Boolean))];

            // Language filter only makes sense if this faculty teaches a
            // language elective; hide it otherwise. For language faculty,
            // rebuild the options with their REAL subject codes (institutions
            // use e.g. "01"/"02" instead of HIN/KAN/SAN).
            const isLanguage = (a) => {
                const code = (a.course_subject_code || '').toUpperCase();
                const name = (a.course_subject_name || '').toUpperCase();
                return ['HIN', 'KAN', 'SAN'].includes(code) || /HINDI|KANNADA|SANSKRIT/.test(name);
            };
            const languageAllocs = allocs.filter(isLanguage);

            const langSelect = document.getElementById('languageFilter');
            if (languageAllocs.length === 0) {
                if (langSelect) langSelect.style.display = 'none';
            } else if (langSelect) {
                const byCode = new Map();
                languageAllocs.forEach(a => {
                    const code = (a.course_subject_code || '').trim();
                    if (code && !byCode.has(code)) {
                        byCode.set(code, a.course_subject_name || code);
                    }
                });
                langSelect.innerHTML = '<option value="">All Languages</option>';
                byCode.forEach((name, code) => {
                    const option = document.createElement('option');
                    option.value = code;
                    option.textContent = Utils.escapeHtml(name);
                    langSelect.appendChild(option);
                });
            }

            const subjMap = new Map();
            for (const yid of yearIds) {
                const resp = await Api.get(`/academic/course-subjects/?course_year=${yid}`);
                (resp.results || resp || []).forEach(cs => subjMap.set(cs.subject, cs));
            }
            this.state.subjects = [...subjMap.values()];

            const subjSelect = document.getElementById('subjectFilter');
            subjSelect.innerHTML = '<option value="">All Subjects</option>';
            this.state.subjects.forEach(subj => {
                const option = document.createElement('option');
                option.value = subj.subject;
                option.textContent = `${Utils.escapeHtml(subj.subject_code)} - ${Utils.escapeHtml(subj.subject_name)}`;
                subjSelect.appendChild(option);
            });

        } catch (error) {

            console.error('Failed to load faculty filter options:', error);

        }

    },



    bindEvents() {

        // Academic Year change -> Load Programs

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {

            this.state.academicYearFilter = e.target.value;

            this.state.programFilter = '';

            this.state.yearFilter = '';

            this.state.sectionFilter = '';

            this.state.subjectFilter = '';



            this.resetProgramFilter();

            this.resetYearFilter();

            this.resetSectionFilter();

            this.resetSubjectFilter();



            if (e.target.value) {

                this.loadPrograms(e.target.value); this.loadDefaulters();

            }

        });



        // Program change -> Load years

        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.programFilter = e.target.value;

            this.state.yearFilter = '';

            this.state.sectionFilter = '';

            this.state.subjectFilter = '';



            this.resetYearFilter();

            this.resetSectionFilter();

            this.resetSubjectFilter();



            if (e.target.value) {

                this.loadSemesters(e.target.value);

            }

        });



        // Year change -> Load Sections and Subjects

        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.yearFilter = e.target.value;

            this.state.sectionFilter = '';

            this.state.subjectFilter = '';



            this.resetSectionFilter();

            this.resetSubjectFilter();



            if (e.target.value) {

                this.loadSectionsAndSubjects(e.target.value);

            }

        });



        // Section and Subject filters

        document.getElementById('sectionFilter').addEventListener('change', (e) => {

            this.state.sectionFilter = e.target.value;

        });



        document.getElementById('subjectFilter').addEventListener('change', (e) => {

            this.state.subjectFilter = e.target.value;

        });



        document.getElementById('languageFilter').addEventListener('change', (e) => {

            this.state.languageFilter = e.target.value;

        });



        // Threshold input

        document.getElementById('threshold').addEventListener('change', (e) => {

            this.state.threshold = parseInt(e.target.value) || 75;

        });



        // Apply button

        document.getElementById('applyBtn').addEventListener('click', () => {

            this.state.page = 1;

            this.loadDefaulters();

        });



        // Reset button

        document.getElementById('resetBtn').addEventListener('click', () => this.reset());



        // Export button

        document.getElementById('exportBtn').addEventListener('click', () => this.exportToCSV());



        document.getElementById('selectAllDefaulters').addEventListener('change', (e) => {

            document.querySelectorAll('.defaulter-checkbox').forEach(cb => { cb.checked = e.target.checked; });

            this.updateDefaulterSelection();

        });



        document.getElementById('notifyDefaultersBtn').addEventListener('click', () => this.notifySelected());

    },



    resetProgramFilter() {

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

    },



    resetYearFilter() {

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

    },



    resetSectionFilter() {

        document.getElementById('sectionFilter').innerHTML = '<option value="">Section</option>';

    },



    resetSubjectFilter() {

        document.getElementById('subjectFilter').innerHTML = '<option value="">All Subjects</option>';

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

                option.textContent = Utils.escapeHtml(year.year);

                select.appendChild(option);

            });



            // Auto-select current academic year

            const currentYear = this.state.academicYears.find(y => y.is_current);

            if (currentYear) {

                select.value = currentYear.id;

                this.state.academicYearFilter = currentYear.id;

                this.loadPrograms(currentYear.id);

	                // Auto-load defaulters with current academic year

	                this.loadDefaulters();

            }

        } catch (error) {

            console.error('Failed to load academic years:', error);

        }

    },



    async loadPrograms(academicYearId) {

        try {

            const response = await Api.get(`/academic/programs/?academic_year=${academicYearId}`);

            this.state.programs = response.results || response;



            const select = document.getElementById('programFilter');

            select.innerHTML = '<option value="">Program</option>';



            const user = Api.getUser();

            const userDept = user?.employee_profile?.department;



            let programsToShow = this.state.programs;



            // If HOD, filter by their department

            if (Auth.hasRole('hod') && userDept) {

                programsToShow = this.state.programs.filter(p => p.department === userDept);

            }



            programsToShow.forEach(prog => {

                const option = document.createElement('option');

                option.value = prog.id;

                option.textContent = Utils.escapeHtml(prog.short_name || prog.name);

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load programs:', error);

        }

    },



    async loadSemesters(programId) {

        try {

            const response = await Api.get(`/academic/course-years/?program=${programId}`);

            this.state.years = response.results || response;



            const select = document.getElementById('yearFilter');

            select.innerHTML = '<option value="">Year</option>';



            this.state.years.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = `Year ${sem.year_number} - ${Utils.escapeHtml(sem.name || '')}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadSectionsAndSubjects(semesterId) {

        try {

            const [secResp, subjResp] = await Promise.all([

                Api.get(`/academic/sections/?course_year=${semesterId}`),

                Api.get(`/academic/course-subjects/?course_year=${semesterId}`)

            ]);



            this.state.sections = secResp.results || secResp;

            this.state.subjects = subjResp.results || subjResp;



            // Populate sections

            const secSelect = document.getElementById('sectionFilter');

            secSelect.innerHTML = '<option value="">Section</option>';

            this.state.sections.forEach(sec => {

                const option = document.createElement('option');

                option.value = sec.id;

                option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;

                secSelect.appendChild(option);

            });



            // Populate subjects

            const subjSelect = document.getElementById('subjectFilter');

            subjSelect.innerHTML = '<option value="">All Subjects</option>';

            this.state.subjects.forEach(subj => {

                const option = document.createElement('option');

                option.value = subj.subject;

                option.textContent = `${Utils.escapeHtml(subj.subject_code)} - ${Utils.escapeHtml(subj.subject_name)}`;

                subjSelect.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load sections/subjects:', error);

        }

    },



    async loadDefaulters() {

        const tbody = document.getElementById('tableBody');

        tbody.innerHTML = '<tr><td colspan="10" class="text-center text-secondary">Loading...</td></tr>';



        try {

            const params = {

                page: this.state.page,

                threshold: this.state.threshold

            };



            if (this.state.academicYearFilter) params.academic_year_id = this.state.academicYearFilter;

            if (this.state.programFilter) params.program = this.state.programFilter;

            if (this.state.yearFilter) params.course_year = this.state.yearFilter;

            if (this.state.sectionFilter) params.section_id = this.state.sectionFilter;

            if (this.state.subjectFilter) params.course_subject_id = this.state.subjectFilter;

            if (this.state.languageFilter) params.language = this.state.languageFilter;



            const response = await Api.get('/attendance/defaulter-list/', params);

            this.state.defaulters = response.results || response;



            this.renderTable();

            this.renderStats();



            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'DefaultersList.goTo');



            // Show export button if there's data

            document.getElementById('exportBtn').style.display = this.state.defaulters.length > 0 ? 'inline-flex' : 'none';

        } catch (error) {

            tbody.innerHTML = '<tr><td colspan="10" class="text-center text-danger">Failed to load defaulters list</td></tr>';

            console.error('Failed to load defaulters:', error);

        }

    },



    renderTable() {

        const tbody = document.getElementById('tableBody');



        if (this.state.defaulters.length === 0) {

            tbody.innerHTML = '<tr><td colspan="10" class="text-center text-secondary">No defaulters found matching the criteria</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.defaulters.map(defaulter => {

            const percentage = defaulter.percentage || 0;

            const isCritical = percentage < 50;

            const studentName = defaulter.student_name || (defaulter.first_name && defaulter.last_name ? `${defaulter.first_name} ${defaulter.last_name}` : defaulter.first_name || defaulter.last_name || '-');

            // Link each defaulter row to their attendance summary
            const rowStyles = [
                isCritical ? 'background: #fee;' : '',
                defaulter.id ? 'cursor: pointer;' : ''
            ].filter(Boolean).join(' ');

            const rowClick = defaulter.id
                ? ` onclick="DefaultersList.viewSummary(${defaulter.id}, '${Utils.escapeHtml(studentName).replace(/'/g, "\\'")}')"`
                : '';



            return `

                <tr style="${rowStyles}"${rowClick} data-student-id="${defaulter.id || ''}">

                    <td style="text-align: center;"><input type="checkbox" class="defaulter-checkbox" data-student-id="${defaulter.id}" onclick="event.stopPropagation(); DefaultersList.updateDefaulterSelection();"></td>

                    <td><span class="badge badge-info">${Utils.escapeHtml(defaulter.student_id || '-')}</span></td>

                    <td>

                        <div style="display: flex; align-items: center; gap: 10px;">

                            <div>

                                <div class="font-weight-bold">${Utils.escapeHtml(studentName)}</div>

                            </div>

                        </div>

                    </td>

                    <td>Section ${Utils.escapeHtml(defaulter.section_name || '-')}</td>

                    <td>${this.state.subjectFilter ? Utils.escapeHtml(defaulter.subject_name || '-') : '<span class="text-secondary">Overall</span>'}</td>

                    <td>${defaulter.total_classes || 0}</td>

                    <td style="color: var(--success); font-weight: 600;">${defaulter.present || 0}</td>

                    <td style="color: var(--danger); font-weight: 600;">${defaulter.absent || 0}</td>

                    <td>

                        <div style="display: flex; align-items: center; gap: 8px;">

                            <div class="progress-container" style="width: 60px;">

                                <div class="progress-bar ${this.getProgressClass(percentage)}" style="width: ${percentage}%"></div>

                            </div>

                            <span style="font-weight: 600; font-size: 13px;">${percentage.toFixed(1)}%</span>

                        </div>

                    </td>

                    <td>${this.getStatusBadge(percentage)}</td>

                </tr>

            `;

        }).join('');



        this.updateDefaulterSelection();

    },



    updateDefaulterSelection() {

        const boxes = [...document.querySelectorAll('.defaulter-checkbox')];

        const checked = boxes.filter(cb => cb.checked).length;

        const selectAll = document.getElementById('selectAllDefaulters');

        if (selectAll) selectAll.checked = boxes.length > 0 && checked === boxes.length;

        const btn = document.getElementById('notifyDefaultersBtn');

        if (btn) btn.disabled = checked === 0;

    },



    notifyParams() {

        const params = { threshold: this.state.threshold };

        if (this.state.academicYearFilter) params.academic_year_id = this.state.academicYearFilter;

        if (this.state.programFilter) params.program = this.state.programFilter;

        if (this.state.yearFilter) params.course_year = this.state.yearFilter;

        if (this.state.sectionFilter) params.section_id = this.state.sectionFilter;

        if (this.state.subjectFilter) params.course_subject_id = this.state.subjectFilter;

        if (this.state.languageFilter) params.language = this.state.languageFilter;

        return params;

    },



    async notifySelected() {

        const ids = [...document.querySelectorAll('.defaulter-checkbox:checked')]

            .map(cb => Number(cb.dataset.studentId))

            .filter(Boolean);

        if (ids.length === 0) {

            Utils.showToast('Select at least one student to notify.', 'warning');

            return;

        }

        if (!confirm(`Send a WhatsApp defaulter alert to ${ids.length} selected student(s)?`)) {

            return;

        }

        const btn = document.getElementById('notifyDefaultersBtn');

        const label = btn.querySelector('span');

        btn.disabled = true;

        if (label) label.textContent = 'Sending...';

        try {

            const payload = { ...this.notifyParams(), student_ids: ids };

            const res = await Api.post('/attendance/defaulter-notify/', payload);

            Utils.showToast(`Defaulter alert sent to ${res?.count || 0} student(s).`, 'success');

            document.querySelectorAll('.defaulter-checkbox').forEach(cb => { cb.checked = false; });

            this.updateDefaulterSelection();

        } catch (error) {

            Utils.showToast('Failed to send WhatsApp. ' + (error.data?.error || error.data?.detail || ''), 'danger');

        } finally {

            if (label) label.textContent = 'Notify Selected on WhatsApp';

            btn.disabled = false;

            this.updateDefaulterSelection();

        }

    },



    viewSummary(studentId, studentName) {

        // Open the attendance summary page for this student
        window.location.href = `/attendance/summary/?student=${studentId}&name=${encodeURIComponent(studentName || '')}`;

    },



    renderStats() {

        const container = document.getElementById('statsSummary');



        const total = this.state.defaulters.length;

        const critical = this.state.defaulters.filter(d => d.percentage < 50).length;

        const warning = this.state.defaulters.filter(d => d.percentage >= 50 && d.percentage < this.state.threshold).length;

        const safe = this.state.defaulters.filter(d => d.percentage >= this.state.threshold).length;



        container.innerHTML = `

            <div class="card" style="padding: 16px; flex: 1; text-align: center;">

                <div style="font-size: 24px; font-weight: 700; color: var(--primary);">${total}</div>

                <div style="font-size: 13px; color: var(--text-secondary);">Total Defaulters</div>

            </div>

            <div class="card" style="padding: 16px; flex: 1; text-align: center;">

                <div style="font-size: 24px; font-weight: 700; color: var(--danger);">${critical}</div>

                <div style="font-size: 13px; color: var(--text-secondary);">Critical (&lt;50%)</div>

            </div>

            <div class="card" style="padding: 16px; flex: 1; text-align: center;">

                <div style="font-size: 24px; font-weight: 700; color: var(--warning);">${warning}</div>

                <div style="font-size: 13px; color: var(--text-secondary);">Warning (50-75%)</div>

            </div>

            <div class="card" style="padding: 16px; flex: 1; text-align: center;">

                <div style="font-size: 24px; font-weight: 700; color: var(--success);">${safe}</div>

                <div style="font-size: 13px; color: var(--text-secondary);">Safe (&ge;${this.state.threshold}%)</div>

            </div>

        `;

    },



    getProgressClass(percentage) {

        if (percentage >= 85) return 'progress-success';

        if (percentage >= 75) return 'progress-warning';

        return 'progress-danger';

    },



    getStatusBadge(percentage) {

        if (percentage >= this.state.threshold) {

            return '<span class="badge badge-success">Safe</span>';

        } else if (percentage >= 50) {

            return '<span class="badge badge-warning">Warning</span>';

        } else {

            return '<span class="badge badge-danger">Critical</span>';

        }

    },



    goTo(page) {

        this.state.page = page;

        this.loadDefaulters();

    },



    reset() {

        document.getElementById('academicYearFilter').value = '';

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

        document.getElementById('sectionFilter').innerHTML = '<option value="">Section</option>';

        document.getElementById('subjectFilter').innerHTML = '<option value="">All Subjects</option>';

        document.getElementById('languageFilter').value = '';

        document.getElementById('threshold').value = 75;



        this.state.page = 1;

        this.state.academicYearFilter = '';

        this.state.programFilter = '';

        this.state.yearFilter = '';

        this.state.sectionFilter = '';

        this.state.subjectFilter = '';

        this.state.languageFilter = '';

        this.state.threshold = 75;

        this.state.defaulters = [];



        document.getElementById('tableBody').innerHTML = '<tr><td colspan="10" class="text-center text-secondary">Reloading defaulters...</td></tr>';

        document.getElementById('statsSummary').innerHTML = '';

        document.getElementById('pagination-container').innerHTML = '';

        document.getElementById('exportBtn').style.display = 'none';



        // Reload filters (faculty reload their allocation-based options)
        if (Auth.hasRole('faculty')) {
            this.loadFacultyFilterOptions();
            this.loadDefaulters();
        } else {
            this.loadAcademicYears();
        }

    },



    exportToCSV() {

        if (this.state.defaulters.length === 0) {

            Utils.showToast('No data to export', 'warning');

            return;

        }



        const headers = ['Student ID', 'Name', 'Section', 'Subject', 'Total Classes', 'Present', 'Absent', 'Percentage', 'Status'];

        const rows = this.state.defaulters.map(d => {

            const percentage = d.percentage || 0;

            const status = percentage >= this.state.threshold ? 'Safe' : (percentage >= 50 ? 'Warning' : 'Critical');



            return [

                d.student_id || '',

                `${d.first_name} ${d.last_name}`,

                d.section_name || '',

                d.subject_name || 'Overall',

                d.total_classes || 0,

                d.present || 0,

                d.absent || 0,

                `${percentage.toFixed(1)}%`,

                status

            ];

        });



        const csvContent = [headers, ...rows]

            .map(row => row.map(cell => `"${cell}"`).join(','))

            .join('\n');



        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });

        const link = document.createElement('a');

        link.href = URL.createObjectURL(blob);

        link.download = `defaulters_${new Date().toISOString().split('T')[0]}.csv`;

        link.click();

        URL.revokeObjectURL(link.href);



        Utils.showToast('CSV exported successfully', 'success');

    }

};

