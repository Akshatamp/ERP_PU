const MarkAttendance = {

    state: {

        academicYears: [],

        departments: [],

        programs: [],

        courseYears: [],

        sections: [],

        students: [],

        subjects: [], // subjects markable in the selected section

        records: {}, // student_id -> status

        recordRemarks: {}, // student_id -> remark

        sessionRemarks: '',

        editingId: null,

        attendanceId: null,

        lastAttendanceNotificationId: null,

        sendingAttendance: false

    },



    init() {

        console.log('[MarkAttendance] init called');

        console.log('[MarkAttendance] Checking authentication...');

        if (!Auth.requireAuth()) {

            console.log('[MarkAttendance] User not authenticated, redirecting to login');
            return;
        }

        console.log('[MarkAttendance] User authenticated, checking role...');



        // Only faculty and super admin can mark attendance

        const userRole = Auth.getRole();

        console.log('[MarkAttendance] User role:', userRole);

        if (!Auth.hasRole('faculty') && !Auth.hasRole('super_admin')) {

            console.error('[MarkAttendance] User is not faculty or super admin, cannot mark attendance');

            Utils.showToast('Only faculty and super admin can mark attendance', 'danger');

            return;

        }

        console.log('[MarkAttendance] User is faculty or super admin, loading data...');

        console.log('[MarkAttendance] Binding events...');

        this.bindEvents();

        // Faculty only need Section + Date + Subject: their sections come
        // directly from their allocations, so skip the AY/Dept/Program/Year
        // cascade entirely (avoids mismatched-year empty dropdowns)
        if (Auth.hasRole('faculty')) {
            this.simplifyFacultyControls();
            this.loadFacultySections();
        } else {
            console.log('[MarkAttendance] Loading academic years...');
            this.loadAcademicYears();
        }

        console.log('[MarkAttendance] Setting default date...');

        this.setDefaultDate();

        console.log('[MarkAttendance] Init complete');

    },



    simplifyFacultyControls() {
        // Hide the AY/Dept/Program cascade; the Year select stays visible and
        // is repopulated from the faculty's allocated sections
        ['academicYear', 'department', 'program'].forEach(id => {
            const group = document.getElementById(id)?.closest('.form-group');
            if (group) group.style.display = 'none';
        });
    },



    // Load the subjects that can be marked for the selected section.
    // Faculty see only their own allocated subjects for that section;
    // admins see every subject of the selected course year. Selecting a
    // subject tags the attendance session with it (per-subject attendance),
    // and elective subjects narrow the roster to registered students.
    async loadSubjectsForSection(sectionId) {
        const subjectSelect = document.getElementById('subject');
        this.state.subjects = [];

        if (!sectionId) {
            subjectSelect.innerHTML = '<option value="">-- Select Section First --</option>';
            subjectSelect.disabled = true;
            return;
        }

        subjectSelect.disabled = true;
        subjectSelect.innerHTML = '<option value="">Loading subjects...</option>';

        try {
            let subjects = [];

            if (Auth.hasRole('faculty')) {
                const resp = await Api.get('/academic/faculty-subject-allocations/', {
                    section: sectionId,
                    is_active: true,
                    page_size: 100
                });
                const allocs = resp.results || resp || [];
                const seen = new Set();
                allocs.forEach(a => {
                    if (a.course_subject && !seen.has(a.course_subject)) {
                        seen.add(a.course_subject);
                        subjects.push({
                            id: a.course_subject,
                            code: a.course_subject_code,
                            name: a.course_subject_name,
                            is_elective: !!a.course_subject_is_elective
                        });
                    }
                });
            } else {
                const courseYearId = document.getElementById('courseYear').value;
                const resp = await Api.get('/academic/course-subjects/', {
                    course_year: courseYearId,
                    page_size: 100
                });
                const courseSubjects = resp.results || resp || [];
                subjects = courseSubjects.map(cs => ({
                    id: cs.id,
                    code: cs.subject_code,
                    name: cs.subject_name,
                    is_elective: !!cs.is_elective
                }));
            }

            this.state.subjects = subjects;
            subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';
            subjects.forEach(s => {
                const option = document.createElement('option');
                option.value = s.id;
                option.textContent = `${Utils.escapeHtml(s.code || '')} - ${Utils.escapeHtml(s.name || '')}`.replace(/^ - /, '');
                subjectSelect.appendChild(option);
            });

            subjectSelect.disabled = subjects.length === 0;
            if (subjects.length === 0) {
                subjectSelect.innerHTML = '<option value="">-- No subjects available --</option>';
            } else if (subjects.length === 1) {
                subjectSelect.value = subjects[0].id;
            }
        } catch (error) {
            console.error('[MarkAttendance] Failed to load subjects:', error);
            subjectSelect.innerHTML = '<option value="">-- Failed to load subjects --</option>';
            subjectSelect.disabled = true;
        }
    },



    async loadFacultySections() {
        const select = document.getElementById('section');
        select.innerHTML = '<option value="">-- Select --</option>';
        try {
            // No filters: the API already scopes to this faculty's allocations
            const response = await Api.get('/academic/faculty-allocated-sections/');
            const allSections = response.results || response;
            this.state.sections = allSections;

            // Populate the Year filter from the faculty's allocated sections
            this.populateFacultyYearFilter(allSections);

            this.renderFacultySections(allSections);
        } catch (error) {
            console.error('[MarkAttendance] Failed to load faculty sections:', error);
            select.innerHTML = '<option value="">-- Error loading sections --</option>';
        }
    },



    populateFacultyYearFilter(sections) {
        const yearSelect = document.getElementById('courseYear');
        const yearNumbers = [...new Set(
            (sections || []).map(s => s.course_year_year_number).filter(Boolean)
        )].sort((a, b) => a - b);

        yearSelect.innerHTML = '<option value="">All Years</option>';
        yearNumbers.forEach(yn => {
            const option = document.createElement('option');
            option.value = yn;
            option.textContent = `Year ${yn}`;
            yearSelect.appendChild(option);
        });
        // The template ships this select disabled (admin cascade enables it
        // via Program change) - faculty must enable it explicitly
        yearSelect.disabled = false;
        yearSelect.value = '';
    },



    filterFacultySectionsByYear(yearNumber) {
        const sections = this.state.sections || [];
        const filtered = yearNumber
            ? sections.filter(s => String(s.course_year_year_number) === String(yearNumber))
            : sections;
        this.renderFacultySections(filtered);
    },



    renderFacultySections(sections) {
        const select = document.getElementById('section');
        const sorted = [...(sections || [])].sort((a, b) => {
            const nameA = a.name || '';
            const nameB = b.name || '';
            return nameA.localeCompare(nameB);
        });

        select.innerHTML = '<option value="">-- Select --</option>';

        sorted.forEach(sec => {
            const option = document.createElement('option');
            option.value = sec.id;
            const section = sec.name || '';
            const displaySection = section.toUpperCase().startsWith('SECTION')
                ? Utils.escapeHtml(section)
                : `Section ${Utils.escapeHtml(section)}`;
            option.textContent = displaySection;
            select.appendChild(option);
        });

        select.disabled = sorted.length === 0;

        // Section list changed - the subject dropdown no longer matches
        this.loadSubjectsForSection(null);

        if (sorted.length === 0) {
            select.innerHTML = '<option value="">-- No sections allocated to you --</option>';
            console.warn('Faculty has no allocated sections for this filter');
        } else if (sorted.length === 1) {
            select.value = sorted[0].id;
            this.loadSubjectsForSection(sorted[0].id);
        }
    },



    bindEvents() {

        console.log('[MarkAttendance] bindEvents called');
        // Academic Year change -> Load Departments
        document.getElementById('academicYear').addEventListener('change', (e) => {

            console.log('[MarkAttendance] Academic year changed to:', e.target.value);

            const yearId = e.target.value;

            // Reset downstream dropdowns
            const deptSelect = document.getElementById('department');
            const programSelect = document.getElementById('program');
            const courseYearSelect = document.getElementById('courseYear');
            const sectionSelect = document.getElementById('section');
            const subjectSelect = document.getElementById('subject');

            deptSelect.innerHTML = '<option value="">-- Select --</option>';
            deptSelect.disabled = !yearId;

            programSelect.innerHTML = '<option value="">-- Select Department First --</option>';
            programSelect.disabled = true;

            courseYearSelect.innerHTML = '<option value="">-- Select Program First --</option>';
            courseYearSelect.disabled = true;

            sectionSelect.innerHTML = '<option value="">-- Select Year First --</option>';
            sectionSelect.disabled = true;

            subjectSelect.innerHTML = '<option value="">-- Select Section First --</option>';
            subjectSelect.disabled = true;



            if (yearId) {
                this.loadDepartments(yearId);
            }

        });

        // Department change -> Load Programs
        document.getElementById('department').addEventListener('change', (e) => {
            console.log('[MarkAttendance] Department changed to:', e.target.value);

            const deptId = e.target.value;
            const yearId = document.getElementById('academicYear').value;

            // Reset downstream dropdowns
            const programSelect = document.getElementById('program');
            const courseYearSelect = document.getElementById('courseYear');
            const sectionSelect = document.getElementById('section');
            const subjectSelect = document.getElementById('subject');

            programSelect.innerHTML = '<option value="">-- Select --</option>';
            programSelect.disabled = !deptId;

            courseYearSelect.innerHTML = '<option value="">-- Select Program First --</option>';
            courseYearSelect.disabled = true;

            sectionSelect.innerHTML = '<option value="">-- Select Year First --</option>';
            sectionSelect.disabled = true;

            subjectSelect.innerHTML = '<option value="">-- Select Section First --</option>';
            subjectSelect.disabled = true;



            if (deptId && yearId) {
                this.loadPrograms(yearId, deptId);
            }

        });

        // Program change -> Load Years (Course Years)
        document.getElementById('program').addEventListener('change', (e) => {
            console.log('[MarkAttendance] Program changed to:', e.target.value);

            const programId = e.target.value;
            const yearId = document.getElementById('academicYear').value;

            // Reset downstream dropdowns
            const courseYearSelect = document.getElementById('courseYear');
            const sectionSelect = document.getElementById('section');
            const subjectSelect = document.getElementById('subject');

            courseYearSelect.innerHTML = '<option value="">-- Select --</option>';
            courseYearSelect.disabled = !programId;

            sectionSelect.innerHTML = '<option value="">-- Select Year First --</option>';
            sectionSelect.disabled = true;

            subjectSelect.innerHTML = '<option value="">-- Select Section First --</option>';
            subjectSelect.disabled = true;



            if (programId && yearId) {
                this.loadCourseYears(yearId, programId);
            }

        });

        // Year (Course Year) change -> Load Sections
        document.getElementById('courseYear').addEventListener('change', (e) => {
            console.log('[MarkAttendance] Course year changed to:', e.target.value);

            const courseYearId = e.target.value;

            // Faculty: the Year filter narrows their allocated sections in
            // the Section dropdown (values are year numbers, not course-year ids)
            if (Auth.hasRole('faculty')) {
                this.filterFacultySectionsByYear(courseYearId);
                return;
            }

            const yearId = document.getElementById('academicYear').value;
            const programId = document.getElementById('program').value;

            // Reset downstream dropdown
            const sectionSelect = document.getElementById('section');
            const subjectSelect = document.getElementById('subject');

            sectionSelect.innerHTML = '<option value="">-- Select --</option>';
            sectionSelect.disabled = !courseYearId;

            subjectSelect.innerHTML = '<option value="">-- Select Section First --</option>';
            subjectSelect.disabled = true;



            if (courseYearId && yearId) {
                this.loadSections(yearId, programId, courseYearId);
            }

        });



        // Section change -> load the subjects markable in that section
        document.getElementById('section').addEventListener('change', (e) => {
            this.resetGrid();
            this.loadSubjectsForSection(e.target.value);
        });

        // Subject change -> reset grid (roster / existing session differ
        // per subject)
        document.getElementById('subject').addEventListener('change', () => {
            this.resetGrid();
        });



        // Load Students button

        const loadBtn = document.getElementById('loadStudentsBtn');
        console.log('[MarkAttendance] Load Students button element:', loadBtn);

        if (loadBtn) {
            loadBtn.addEventListener('click', () => {
                console.log('[MarkAttendance] Load Students button clicked');
                this.loadStudents();
            });
            console.log('[MarkAttendance] Load Students button event bound');
        } else {
            console.error('[MarkAttendance] Load Students button not found!');
        }



        // Submit buttons

        document.getElementById('submitBtn').addEventListener('click', (e) => this.handleSubmit(e));

        document.getElementById('notifyAbsenteesBtn').addEventListener('click', () => this.sendAbsenteeWhatsApp());

        document.getElementById('selectAllNotify').addEventListener('change', (e) => {

            document.querySelectorAll('.notify-checkbox').forEach(cb => { cb.checked = e.target.checked; });

            this.updateSelectAllNotify();

        });

        document.getElementById('studentGrid').addEventListener('change', (e) => {

            if (e.target.classList.contains('notify-checkbox')) this.updateSelectAllNotify();

        });

        document.getElementById('resetBtn').addEventListener('click', () => this.resetGrid());



        // Select All Present

        document.getElementById('selectAllPresent').addEventListener('change', (e) => {

            if (e.target.checked) {

                this.markAllPresent();

            } else {

                this.clearAllSelections();

            }

        });



        // Select All Absent

        document.getElementById('selectAllAbsent').addEventListener('change', (e) => {

            if (e.target.checked) {

                this.markAllAbsent();

            } else {

                this.clearAllSelections();

            }

        });



        // Status button clicks - Event Delegation

        document.getElementById('studentGrid').addEventListener('click', (e) => {

            const btn = e.target.closest('.status-btn');

            if (btn) {

                this.handleStatusClick(btn);

            }

        });

        // Per-student remarks - keep them in state as the user types
        document.getElementById('studentGrid').addEventListener('input', (e) => {

            const input = e.target.closest('.remarks-input');

            if (input) {

                this.state.recordRemarks[input.dataset.studentId] = input.value;

            }

        });

        // Session-level remarks
        const sessionRemarksInput = document.getElementById('sessionRemarks');
        if (sessionRemarksInput) {
            sessionRemarksInput.addEventListener('input', (e) => {
                this.state.sessionRemarks = e.target.value;
            });
        }

    },



    setDefaultDate() {

        const now = new Date();
        const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;

        // Attendance is markable for today and yesterday only
        const yesterdayDate = new Date(now);
        yesterdayDate.setDate(now.getDate() - 1);
        const yesterday = `${yesterdayDate.getFullYear()}-${String(yesterdayDate.getMonth() + 1).padStart(2, '0')}-${String(yesterdayDate.getDate()).padStart(2, '0')}`;

        console.log('Setting default date to:', today, '| min date:', yesterday);

        const dateInput = document.getElementById('attDate');

        dateInput.value = today;

        // Only today and the previous day are selectable
        dateInput.min = yesterday;
        dateInput.max = today;

    },



    async loadAcademicYears() {

        try {

            console.log('Loading academic years...');

            const response = await Api.get('/academic/academic-years/');

            console.log('Academic years response:', response);

            // Handle both paginated and non-paginated responses
            this.state.academicYears = response.results || response;

            console.log('Parsed academic years:', this.state.academicYears);
            console.log('Number of academic years:', Array.isArray(this.state.academicYears) ? this.state.academicYears.length : 'Not an array');



            const select = document.getElementById('academicYear');

            select.innerHTML = '<option value="">-- Select --</option>';



            if (Array.isArray(this.state.academicYears) && this.state.academicYears.length > 0) {

                this.state.academicYears.forEach(year => {

                    console.log('Processing academic year:', year);

                    const option = document.createElement('option');

                    option.value = year.id;

                    // Handle multiple possible field names for backward compatibility
                    const yearText = year.year || year.name || year.display_name || `${year.start_date?.split('-')[0]}-${year.end_date?.split('-')[0]}`;

                    option.textContent = Utils.escapeHtml(yearText);

                    console.log('Created option - value:', option.value, 'text:', option.textContent);

                    select.appendChild(option);

                });

            } else {

                console.warn('No academic years found or invalid data format');

                select.innerHTML = '<option value="">-- No Academic Years Available --</option>';

            }



            // Auto-select current academic year if available
            // First try to match by institution ID, then fall back to any current year
            const user = Api.getUser();
            const userInstitutionId = user && user.institution && typeof user.institution === 'object' ? user.institution.id : user.institution;

            let currentYear = null;

            // Try to find a current year matching the user's institution
            if (userInstitutionId) {
                currentYear = this.state.academicYears.find(y => y.is_current && y.institution === userInstitutionId);
            }

            // Fall back to any current year if no match found or user has no institution
            if (!currentYear) {
                currentYear = this.state.academicYears.find(y => y.is_current);
            }

            // Final fallback: if no current year exists, select the first available year
            if (!currentYear && this.state.academicYears.length > 0) {
                currentYear = this.state.academicYears[0];
            }

            if (currentYear) {
                select.value = currentYear.id;
                console.log('Auto-selected academic year:', currentYear.year);
                // Trigger load
                select.dispatchEvent(new Event('change'));
            } else {
                console.warn('No academic years available to auto-select');
            }

        } catch (error) {

            console.error('Failed to load academic years:', error);

            console.error('Error details:', error.message, error.stack);

            const select = document.getElementById('academicYear');

            if (select) {

                select.innerHTML = '<option value="">-- Error Loading --</option>';

            }

        }

    },



    async loadDepartments(academicYearId) {
        console.log('[MarkAttendance] Loading departments for academic year:', academicYearId);

        const select = document.getElementById('department');

        if (!academicYearId) {
            select.innerHTML = '<option value="">-- Invalid Year --</option>';
            return;
        }

        try {
            // Load departments - faculty gets their department, admins get all
            const userRole = Auth.getRole();

            if (userRole === 'faculty') {
                let user = Api.getUser();

                // Sessions saved before employee_profile was added to the
                // profile payload lack it - refresh the stored user once
                if (!user || !user.employee_profile) {
                    try {
                        const me = await Api.get('/auth/me/');
                        if (me && me.user) {
                            user = me.user;
                            Api.setUser(user);
                        }
                    } catch (e) {
                        console.warn('[MarkAttendance] Could not refresh user profile:', e);
                    }
                }

                if (user && user.employee_profile && user.employee_profile.department) {
                    const dept = user.employee_profile.department;
                    select.innerHTML = `<option value="${dept.id}">${Utils.escapeHtml(dept.name)}</option>`;
                    select.value = dept.id;
                    // Store department in state
                    this.state.departments = [dept];
                    // Trigger program load
                    select.dispatchEvent(new Event('change'));
                } else {
                    // Faculty without department assignment - show all departments
                    console.warn('[MarkAttendance] Faculty user has no department assigned, loading all departments');
                    const response = await Api.get('/academic/departments/');
                    const allDepts = response.results || response;
                    this.state.departments = allDepts;

                    select.innerHTML = '<option value="">-- Select --</option>';

                    allDepts.forEach(dept => {
                        const option = document.createElement('option');
                        option.value = dept.id;
                        option.textContent = Utils.escapeHtml(dept.name);
                        select.appendChild(option);
                    });

                    // Auto-select first department if only one exists
                    if (allDepts.length === 1) {
                        select.value = allDepts[0].id;
                        select.dispatchEvent(new Event('change'));
                    }
                }
            } else {
                // Admins and super admins can see all departments
                const response = await Api.get('/academic/departments/');
                const allDepts = response.results || response;
                this.state.departments = allDepts;

                select.innerHTML = '<option value="">-- Select --</option>';

                allDepts.forEach(dept => {
                    const option = document.createElement('option');
                    option.value = dept.id;
                    option.textContent = Utils.escapeHtml(dept.name);
                    select.appendChild(option);
                });

                // Auto-select first department if only one exists
                if (allDepts.length === 1) {
                    select.value = allDepts[0].id;
                    select.dispatchEvent(new Event('change'));
                }
            }

            console.log('[MarkAttendance] Loaded departments count:', this.state.departments.length);

        } catch (error) {
            console.error('[MarkAttendance] Failed to load departments:', error);
            select.innerHTML = '<option value="">-- Error Loading --</option>';
        }
    },

    async loadPrograms(academicYearId, departmentId) {
        console.log('[MarkAttendance] Loading programs for academic year:', academicYearId, 'department:', departmentId);

        const select = document.getElementById('program');

        if (!academicYearId || !departmentId) {
            select.innerHTML = '<option value="">-- Invalid Selection --</option>';
            return;
        }

        try {
            // Load programs for the selected department and academic year
            const params = { department: departmentId, academic_year: academicYearId };
            const response = await Api.get('/academic/programs/', params);
            const allPrograms = response.results || response;
            this.state.programs = allPrograms;

            select.innerHTML = '<option value="">-- Select --</option>';

            allPrograms.forEach(prog => {
                const option = document.createElement('option');
                option.value = prog.id;
                option.textContent = Utils.escapeHtml(prog.name || prog.short_name);
                select.appendChild(option);
            });

            console.log('[MarkAttendance] Loaded programs count:', this.state.programs.length);

        } catch (error) {
            console.error('[MarkAttendance] Failed to load programs:', error);
            select.innerHTML = '<option value="">-- Error Loading --</option>';
        }
    },

    async loadCourseYears(academicYearId, programId) {
        console.log('[MarkAttendance] Loading course years for academic year:', academicYearId, 'program:', programId);

        const select = document.getElementById('courseYear');

        if (!academicYearId || !programId) {
            select.innerHTML = '<option value="">-- Invalid Selection --</option>';
            return;
        }

        try {
            const params = { program: programId, academic_year: academicYearId };

            const response = await Api.get('/academic/course-years/', params);
            const allYears = response.results || response;

            // A program can have course-year rows across multiple academic years;
            // dedupe by year_number (preferring the current row) so the dropdown
            // shows "Year I" / "Year II" once each.
            const seen = new Map();
            allYears.forEach(y => {
                const key = y.year_number;
                const existing = seen.get(key);
                if (!existing || (y.is_current && !existing.is_current)) {
                    seen.set(key, y);
                }
            });
            const years = [...seen.values()].sort((a, b) => (a.year_number || 0) - (b.year_number || 0));

            this.state.courseYears = years;

            select.innerHTML = '<option value="">-- Select --</option>';

            years.forEach(y => {
                const option = document.createElement('option');
                option.value = y.id;
                const label = y.name || `Year ${y.year_number}`;
                option.textContent = Utils.escapeHtml(label);
                select.appendChild(option);
            });

            console.log('[MarkAttendance] Loaded course years count:', years.length);

            if (years.length === 0) {
                select.innerHTML = '<option value="">-- No Years found --</option>';
                return;
            }

            // Default the Year selection from the academic year's status:
            // Current academic year -> Year 1, Upcoming academic year -> Year 2.
            const selectedAy = (this.state.academicYears || []).find(
                y => String(y.id) === String(academicYearId)
            );
            const isUpcoming = selectedAy && String(selectedAy.status || '').toLowerCase() === 'upcoming';
            const targetYearNumber = isUpcoming ? 2 : 1;

            let defaultYear = years.find(y => y.year_number === targetYearNumber);

            // Fallback: if the mapped year doesn't exist and only one year is
            // available, auto-select that one (keeps prior behavior).
            if (!defaultYear && years.length === 1) {
                defaultYear = years[0];
            }

            if (defaultYear) {
                select.value = defaultYear.id;
                // Cascade to sections automatically
                select.dispatchEvent(new Event('change'));
            }

        } catch (error) {
            console.error('[MarkAttendance] Failed to load course years:', error);
            select.innerHTML = '<option value="">-- Error Loading --</option>';
        }
    },

    async loadSections(academicYearId, programId = null, courseYearId = null) {
        console.log('[MarkAttendance] Loading sections for academic year:', academicYearId, 'program:', programId);

        const select = document.getElementById('section');

        if (!academicYearId) {
            select.innerHTML = '<option value="">-- Invalid Year --</option>';
            return;
        }

        try {
            // Build query parameters for API call
            const params = {};
            if (programId) {
                params.program = programId;
            }
            if (courseYearId) {
                params.course_year = courseYearId;
            }
            if (academicYearId) {
                params.academic_year = academicYearId;
            }

            // Load only sections allocated to the faculty (or all sections for admins)
            const response = await Api.get('/academic/faculty-allocated-sections/', params);
            const allSections = response.results || response;
            this.state.sections = allSections;



            select.innerHTML = '<option value="">-- Select --</option>';



            // Sort sections by course year program and name

            const sortedSections = [...this.state.sections].sort((a, b) => {

                const programA = a.course_year_program || a.program_name || '';

                const programB = b.course_year_program || b.program_name || '';

                const yearA = a.course_year_name || a.year_name || '';

                const yearB = b.course_year_name || b.year_name || '';

                const nameA = a.name || '';

                const nameB = b.name || '';



                if (programA !== programB) return programA.localeCompare(programB);

                if (yearA !== yearB) return yearA.localeCompare(yearB);

                return nameA.localeCompare(nameB);

            });



            sortedSections.forEach(sec => {

                const option = document.createElement('option');

                option.value = sec.id;

                // Display only the section name (clean format)
                const section = sec.name || '';

                // If section name already starts with "SECTION", just show it as is
                // Otherwise add "Section" prefix for better readability
                const displaySection = section.toUpperCase().startsWith('SECTION')
                    ? Utils.escapeHtml(section)
                    : `Section ${Utils.escapeHtml(section)}`;

                option.textContent = displaySection;

                select.appendChild(option);

            });



            if (this.state.sections.length === 0) {

                const userRole = Auth.getRole();

                if (userRole === 'faculty') {

                    select.innerHTML = '<option value="">-- No sections allocated to you --</option>';

                    console.warn('Faculty has no allocated sections');

                } else {

                    select.innerHTML = '<option value="">-- No sections found --</option>';

                }

            }



        } catch (error) {

            console.error('Failed to load sections:', error);

            select.innerHTML = '<option value="">-- Error loading sections --</option>';

        }

    },



    async loadStudents() {

        console.log('[MarkAttendance] loadStudents called');

        // Validate filters

        const section = document.getElementById('section').value;

        // Prefer the academic year belonging to the selected section (robust when the
        // global academic-year selector doesn't match the section's institution/year).
        const sectionObj = this.state.sections.find(s => String(s.id) === String(section));
        const academicYear = (sectionObj && sectionObj.academic_year)
            ? sectionObj.academic_year
            : document.getElementById('academicYear').value;

        const attDate = document.getElementById('attDate').value;

        const subjectId = document.getElementById('subject').value;

        console.log('[MarkAttendance] Filters - academicYear:', academicYear, 'section:', section, 'subject:', subjectId, 'date:', attDate);



        if (!academicYear || !section || !subjectId || !attDate) {

            console.log('[MarkAttendance] Validation failed - missing filters');
            this.showAlert('Please select all filters (Academic Year, Section, Subject, Date) before loading students', 'danger');

            return;

        }

        // Attendance can only be marked for today or the previous day
        const selDate = new Date(attDate + 'T00:00:00');
        const now = new Date();
        const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
        const minStart = new Date(todayStart);
        minStart.setDate(todayStart.getDate() - 1);
        if (selDate < minStart || selDate > todayStart) {
            this.showAlert('Attendance can only be marked for today or the previous day.', 'danger');
            return;
        }

        console.log('[MarkAttendance] Validation passed, loading students...');



        this.hideAlert();

        this.showLoading();



        try {

            // Load students. Elective subjects (e.g. language options) are
            // only taken by students who registered for them, so the roster
            // is narrowed server-side; core subjects take the whole section.
            console.log('[MarkAttendance] Fetching students for section:', section);
            const studentsParams = { current_section: section, is_active: true };
            if (academicYear) {
                studentsParams.academic_year = academicYear;
            }
            const selectedSubject = (this.state.subjects || []).find(s => String(s.id) === String(subjectId));
            if (selectedSubject && selectedSubject.is_elective) {
                studentsParams.elective_subject = subjectId;
            }
            const studentsResponse = await Api.get('/student/students/', studentsParams);

            console.log('[MarkAttendance] Students response:', studentsResponse);
            this.state.students = studentsResponse.results || studentsResponse;

            console.log('[MarkAttendance] Loaded students count:', this.state.students.length);



            // Check if attendance already exists for this section, date and
            // subject. The lookup omits academic_year so it matches the
            // server's unique key (section, date, course_subject): a session
            // tagged with a different academic year is still found and edited
            // instead of a duplicate create being attempted.

            console.log('[MarkAttendance] Checking existing attendance for section:', section, 'date:', attDate, 'subject:', subjectId);
            const courseSubjectId = subjectId;
            let attUrl = `/attendance/?section=${section}&date=${attDate}&course_subject=${courseSubjectId}`;
            const attResponse = await Api.get(attUrl);

            console.log('[MarkAttendance] Attendance response:', attResponse);
            const sessions = attResponse.results || [];
            const existingAttendance = sessions.find(s => String(s.course_subject) === String(courseSubjectId)) || null;

            console.log('[MarkAttendance] Existing attendance:', existingAttendance);



            // Reset any previously loaded state so a reload never carries
            // statuses/remarks from another section/subject/date.
            this.state.records = {};
            this.state.recordRemarks = {};
            this.state.sessionRemarks = '';
            const sessionRemarksInput = document.getElementById('sessionRemarks');
            if (sessionRemarksInput) sessionRemarksInput.value = '';

            if (existingAttendance) {

                this.state.editingId = existingAttendance.id;

                this.state.attendanceId = existingAttendance.id;

                // Fetch detail endpoint to get records

                console.log('[MarkAttendance] Fetching attendance details for ID:', existingAttendance.id);
                const detailResponse = await Api.get(`/attendance/${existingAttendance.id}/`);

                console.log('[MarkAttendance] Attendance details:', detailResponse);

                this.state.sessionRemarks = detailResponse.remarks || '';
                if (sessionRemarksInput) sessionRemarksInput.value = this.state.sessionRemarks;

                if (detailResponse.records) {

                    detailResponse.records.forEach(record => {

                        this.state.records[record.student] = record.status;
                        this.state.recordRemarks[record.student] = record.remarks || '';

                    });

                    console.log('[MarkAttendance] Loaded existing records for', Object.keys(this.state.records).length, 'students');

                }

            } else {

                this.state.editingId = null;

                this.state.attendanceId = null;

                // Default all to present

                console.log('[MarkAttendance] No existing attendance, defaulting all to present');
                this.state.students.forEach(student => {

                    this.state.records[student.id] = 'present';

                });

            }



            console.log('[MarkAttendance] Rendering grid with', this.state.students.length, 'students');
            this.renderGrid();

        } catch (error) {

            console.error('[MarkAttendance] Error loading students:', error);

            console.error('[MarkAttendance] Error status:', error.status);

            console.error('[MarkAttendance] Error data:', error.data);

            let errorMsg = 'Failed to load students. ';

            if (error.data?.detail) {

                errorMsg += error.data.detail;

            } else if (error.status === 403) {

                errorMsg += 'You do not have permission to view students in this section.';

            } else if (error.status === 404) {

                errorMsg += 'No students found in this section.';

            } else {

                errorMsg += 'Please try again.';

            }

            this.showAlert(errorMsg, 'danger');

        }

    },



    renderGrid() {

        document.getElementById('loadingState').style.display = 'none';

        document.getElementById('attTable').style.display = 'table';

        document.getElementById('submitBtn').style.display = 'inline-flex';

        document.getElementById('resetBtn').style.display = 'inline-flex';



        const tbody = document.getElementById('studentGrid');



        if (this.state.students.length === 0) {

            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-secondary">No students found in this section</td></tr>';

            return;

        }



        // Sort by roll number if available

        const sortedStudents = [...this.state.students].sort((a, b) => {

            if (a.roll_number && b.roll_number) {

                return a.roll_number.localeCompare(b.roll_number, undefined, { numeric: true });

            }

            return 0;

        });



        tbody.innerHTML = sortedStudents.map(student => {

            const status = this.state.records[student.id] || 'present';

            const remark = this.state.recordRemarks[student.id] || '';

            return `

                <tr data-student-id="${student.id}">

                    <td><span class="badge badge-info">${Utils.escapeHtml(student.roll_number || '-')}</span></td>

                    <td>

                        <div style="display: flex; align-items: center; gap: 10px;">

                            <div class="user-avatar-sm">${Utils.escapeHtml((student.first_name?.[0] || '') + (student.last_name?.[0] || ''))}</div>

                            <div>

                                <div class="font-weight-bold">${Utils.escapeHtml(student.first_name + ' ' + student.last_name)}</div>

                                <div class="text-secondary" style="font-size: 12px;">@${Utils.escapeHtml(student.username || '')}</div>

                            </div>

                        </div>

                    </td>

                    <td style="text-align: center;">

                        <input type="checkbox" class="notify-checkbox" data-student-id="${student.id}" ${status !== 'present' ? 'checked' : ''} title="Notify this student on WhatsApp">

                    </td>

                    <td>

                        <div class="status-btn-group" data-student-id="${student.id}">

                            <button class="status-btn ${status === 'present' ? 'active-present' : ''}" data-status="present">P</button>

                            <button class="status-btn ${status === 'absent' ? 'active-absent' : ''}" data-status="absent">A</button>

                            <button class="status-btn ${status === 'late' ? 'active-late' : ''}" data-status="late">L</button>

                            <button class="status-btn ${status === 'leave' ? 'active-leave' : ''}" data-status="leave">LV</button>

                            <button class="status-btn ${status === 'medical_leave' ? 'active-medical_leave' : ''}" data-status="medical_leave">ML</button>

                        </div>

                    </td>

                    <td>

                        <input type="text" class="remarks-input form-control" data-student-id="${student.id}" value="${Utils.escapeHtml(remark)}" placeholder="Optional remark" style="width: 100%; font-size: 13px; padding: 6px 10px;">

                    </td>

                </tr>

            `;

        }).join('');



        // Update select all checkboxes

        this.updateSelectAllCheckboxes();

        this.updateSelectAllNotify();

        const notifyBtn = document.getElementById('notifyAbsenteesBtn');

        if (notifyBtn) {

            notifyBtn.style.display = this.state.attendanceId ? 'inline-flex' : 'none';

        }

    },



    handleStatusClick(btn) {

        const group = btn.closest('.status-btn-group');

        const studentId = group.dataset.studentId;

        const status = btn.dataset.status;



        // Remove all active classes from buttons in this group

        group.querySelectorAll('.status-btn').forEach(b => {

            b.classList.remove('active-present', 'active-absent', 'active-late', 'active-leave', 'active-medical_leave');

        });



        // Add active class to clicked button

        btn.classList.add(`active-${status}`);



        // Update state

        this.state.records[studentId] = status;



        const notifyBox = document.querySelector(`.notify-checkbox[data-student-id="${studentId}"]`);

        if (notifyBox) {

            notifyBox.checked = status !== 'present';

            this.updateSelectAllNotify();

        }



        // Update select all checkboxes

        this.updateSelectAllCheckboxes();

    },



    markAllPresent() {

        document.querySelectorAll('.notify-checkbox').forEach(cb => { cb.checked = false; });

        document.querySelectorAll('.status-btn-group').forEach(group => {

            const studentId = group.dataset.studentId;

            this.state.records[studentId] = 'present';



            group.querySelectorAll('.status-btn').forEach(btn => {

                btn.classList.remove('active-present', 'active-absent', 'active-late', 'active-leave', 'active-medical_leave');

                if (btn.dataset.status === 'present') {

                    btn.classList.add('active-present');

                }

            });

        });

        this.updateSelectAllCheckboxes();

        this.updateSelectAllNotify();

    },



    markAllAbsent() {

        document.querySelectorAll('.notify-checkbox').forEach(cb => { cb.checked = true; });

        document.querySelectorAll('.status-btn-group').forEach(group => {

            const studentId = group.dataset.studentId;

            this.state.records[studentId] = 'absent';



            group.querySelectorAll('.status-btn').forEach(btn => {

                btn.classList.remove('active-present', 'active-absent', 'active-late', 'active-leave', 'active-medical_leave');

                if (btn.dataset.status === 'absent') {

                    btn.classList.add('active-absent');

                }

            });

        });

        this.updateSelectAllCheckboxes();

        this.updateSelectAllNotify();

    },



    updateSelectAllCheckboxes() {

        const records = Object.values(this.state.records);

        const hasRecords = records.length > 0;

        const allPresent = hasRecords && records.every(s => s === 'present');

        const allAbsent = hasRecords && records.every(s => s === 'absent');

        document.getElementById('selectAllPresent').checked = allPresent;

        document.getElementById('selectAllAbsent').checked = allAbsent;

    },



    updateSelectAllNotify() {

        const boxes = [...document.querySelectorAll('.notify-checkbox')];

        const selectAll = document.getElementById('selectAllNotify');

        if (selectAll) {

            selectAll.checked = boxes.length > 0 && boxes.every(cb => cb.checked);

        }

    },



    clearAllSelections() {

        document.querySelectorAll('.status-btn-group').forEach(group => {

            const studentId = group.dataset.studentId;

            delete this.state.records[studentId];



            group.querySelectorAll('.status-btn').forEach(btn => {

                btn.classList.remove('active-present', 'active-absent', 'active-late', 'active-leave', 'active-medical_leave');

            });

        });

        this.updateSelectAllCheckboxes();

    },



    resetGrid() {

        this.state.records = {};

        this.state.recordRemarks = {};

        this.state.sessionRemarks = '';

        const sessionRemarksInput = document.getElementById('sessionRemarks');
        if (sessionRemarksInput) sessionRemarksInput.value = '';

        this.state.editingId = null;

        this.state.attendanceId = null;

        document.getElementById('attTable').style.display = 'none';

        document.getElementById('loadingState').style.display = 'block';

        document.getElementById('submitBtn').style.display = 'none';

        document.getElementById('resetBtn').style.display = 'none';

        document.getElementById('selectAllPresent').checked = false;

        document.getElementById('selectAllAbsent').checked = false;

        document.getElementById('notifyAbsenteesBtn').style.display = 'none';

        const selectAllNotify = document.getElementById('selectAllNotify');

        if (selectAllNotify) selectAllNotify.checked = false;

    },



    async handleSubmit(e) {

        e.preventDefault();



        // For faculty the Academic Year dropdown is hidden — derive it from
        // the selected section (same fallback as loadStudents)
        const section = document.getElementById('section').value;

        const sectionObj = this.state.sections.find(s => String(s.id) === String(section));

        const academicYear = (sectionObj && sectionObj.academic_year)

            ? sectionObj.academic_year

            : document.getElementById('academicYear').value;

        const attDate = document.getElementById('attDate').value;

        const courseSubjectId = document.getElementById('subject').value;



        // Validate all required fields before saving

        if (!academicYear || !section || !courseSubjectId || !attDate) {

            this.showAlert('Please ensure all fields are selected (Academic Year, Section, Subject, Date)', 'danger');

            return;

        }



        // Build records array

        const records = Object.keys(this.state.records).map(studentId => ({

            student: studentId,

            status: this.state.records[studentId],

            remarks: this.state.recordRemarks[studentId] || ''

        }));



        if (records.length === 0) {

            this.showAlert('No attendance records to save', 'danger');

            return;

        }



        // Every session is tagged with its subject so attendance is
        // recorded per subject (multiple subjects can be marked for the
        // same section on the same day)
        const payload = {

            section: section,

            date: attDate,

            academic_year: academicYear,

            course_subject: courseSubjectId,

            // Save the session as submitted so it is finalised immediately -
            // matching the mobile app - while remaining editable afterwards.
            status: 'submitted',

            remarks: this.state.sessionRemarks || '',

            records: records

        };



        try {

            const submitBtn = document.getElementById('submitBtn');

            const btnText = submitBtn.querySelector('span');

            submitBtn.disabled = true;

            btnText.textContent = 'Saving...';



            let response = null;

            if (this.state.editingId) {

                response = await Api.patch(`/attendance/${this.state.editingId}/`, {
                    records: payload.records,
                    remarks: payload.remarks
                });

            } else {

                response = await Api.post('/attendance/', payload);

            }

            this.state.attendanceId = response?.id || this.state.editingId || null;
            this.state.lastAttendanceNotificationId = response?.notification_id || null;
            const notifyBtn = document.getElementById('notifyAbsenteesBtn');
            if (notifyBtn) {
                notifyBtn.style.display = this.state.attendanceId ? 'inline-flex' : 'none';
            }



            this.showSuccessAlert(`Attendance saved successfully! (${records.length} students)`);

            // Reload to show it was saved

            setTimeout(() => this.loadStudents(), 1000);

        } catch (error) {

            console.error('Attendance save error:', error);

            console.error('Error data:', error.data);

            console.error('Error status:', error.status);

            console.error('Payload:', payload);



            // Show detailed error message

            let errorMsg = 'Failed to save attendance. ';

            if (error.data) {

                if (typeof error.data === 'string') {

                    errorMsg += error.data;

                } else if (error.data.detail) {

                    errorMsg += error.data.detail;

                } else if (error.data.non_field_errors) {

                    errorMsg += error.data.non_field_errors.join(', ');

                } else {

                    // Show all validation errors

                    const errors = [];

                    for (const [key, value] of Object.entries(error.data)) {

                        if (Array.isArray(value)) {

                            errors.push(`${key}: ${value.join(', ')}`);

                        } else {

                            errors.push(`${key}: ${value}`);

                        }

                    }

                    errorMsg += errors.join('; ');

                }

            } else {

                errorMsg += error.message || 'Please try again.';

            }

            this.showAlert(errorMsg, 'danger');



        } finally {

            const submitBtn = document.getElementById('submitBtn');

            const btnText = submitBtn.querySelector('span');

            submitBtn.disabled = false;

            btnText.textContent = 'Save Attendance';

        }

    },



    async sendAbsenteeWhatsApp() {
        if (this.state.sendingAttendance) return;
        const attendanceId = this.state.attendanceId || this.state.editingId;
        if (!attendanceId) {
            this.showAlert('No attendance session found. Save attendance first.', 'warning');
            return;
        }

        const userIds = [];
        document.querySelectorAll('.notify-checkbox:checked').forEach(cb => {
            const sid = cb.dataset.studentId;
            if (sid) userIds.push(Number(sid));
        });
        if (userIds.length === 0) {
            this.showAlert('Select at least one student to notify.', 'warning');
            return;
        }

        this.state.sendingAttendance = true;
        const btn = document.getElementById('notifyAbsenteesBtn');
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';

        try {
            const res = await Api.post(`/attendance/${attendanceId}/notify-absent/`, { user_ids: userIds });
            const sent = res?.count || userIds.length;
            this.showAlert(`Absence WhatsApp sent to ${sent} student(s).`, 'success');
            this.showSuccessAlert(`Absence alerts sent to ${sent} student(s).`);
        } catch (error) {
            this.showAlert('Failed to send WhatsApp. ' + (error.data?.error || error.data?.detail || ''), 'danger');
        } finally {
            this.state.sendingAttendance = false;
            btn.innerHTML = '<i class="fab fa-whatsapp"></i><span>Notify Absentees</span>';
        }
    },



    moveToNextDay() {

        const currentDate = new Date(document.getElementById('attDate').value);

        let nextDate = new Date(currentDate);

        nextDate.setDate(nextDate.getDate() + 1);



        // Skip Sundays

        while (nextDate.getDay() === 0) {

            nextDate.setDate(nextDate.getDate() + 1);

        }



        const nextDateStr = nextDate.toISOString().split('T')[0];

        document.getElementById('attDate').value = nextDateStr;



        // Reset grid and reload

        this.resetGrid();

        this.showSuccessAlert('Moved to next working day: ' + nextDateStr);

        // Automatically load students for the new date

        this.loadStudents();

    },



    showLoading() {

        document.getElementById('loadingState').style.display = 'block';

        document.getElementById('loadingState').innerHTML = '<i class="fas fa-spinner fa-spin" style="font-size: 32px; color: var(--primary);"></i><p style="margin-top: 16px;">Loading students...</p>';

        document.getElementById('attTable').style.display = 'none';

    },



    showAlert(message, type) {

        const alertBox = document.getElementById('formAlert');

        alertBox.textContent = message;

        alertBox.className = `alert alert-${type}`;

        alertBox.style.display = 'block';

        document.getElementById('successAlert').style.display = 'none';

    },



    showSuccessAlert(message) {

        const alertBox = document.getElementById('successAlert');

        alertBox.textContent = message;

        alertBox.style.display = 'block';

        document.getElementById('formAlert').style.display = 'none';

    },



    hideAlert() {

        document.getElementById('formAlert').style.display = 'none';

        document.getElementById('successAlert').style.display = 'none';

    }



};
