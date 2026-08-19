const TimetableView = {

    state: {

        viewType: 'section',

        academicYears: [],

        programs: [],

        semesters: [],

        sections: [],

        faculty: [],

        timeSlots: [],

        timetableData: null,

        sectionContext: null,

        facultyContext: null,

        canAddEntry: false

    },



    init() {

        if (!Auth.requireAuth()) return;

        if (Auth.getRole() === 'student') {
            this.initStudentMode();
            return;
        }

        this.bindEvents();

        this.loadAcademicYears();

        this.loadTimeSlots();

        this.checkPermissions();

    },

    initStudentMode() {
        // Hide the filter controls; students only see their own timetable
        const controls = document.querySelector('.timetable-controls');
        if (controls && controls.closest('.card')) {
            controls.closest('.card').style.display = 'none';
        }

        const printBtn = document.getElementById('printBtn');
        if (printBtn) {
            printBtn.addEventListener('click', () => window.print());
        }

        this.loadTimeSlots().then(() => this.loadStudentTimetable());
    },

    async loadStudentTimetable() {
        const user = Api.getUser();
        if (!user || !user.student_profile) {
            Utils.showToast('Student profile not found', 'danger');
            return;
        }

        const sp = user.student_profile;
        const tbody = document.getElementById('grid-body');

        if (!sp.current_section || !sp.academic_year) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Your section or academic year is not assigned yet.</td></tr>';
            return;
        }

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading timetable...</td></tr>';

        try {
            const response = await Api.get('/timetable/timetable/by-section/', {
                section_id: sp.current_section,
                academic_year_id: sp.academic_year
            });
            this.state.timetableData = response;
            this.renderGrid();
        } catch (error) {
            Utils.showError('grid-body', 'Failed to load timetable. ' + (error.data?.detail || 'Please try again.'), () => this.loadStudentTimetable());
        }
    },



    bindEvents() {

        // View type toggle

        document.querySelectorAll('input[name="viewType"]').forEach(radio => {

            radio.addEventListener('change', (e) => {

                this.state.viewType = e.target.value;

                this.toggleViewFilters();

                this.clearGrid();

            });

        });



        // Fetch button
        document.getElementById('fetchBtn').addEventListener('click', () => this.fetchTimetable());



        // Print button

        document.getElementById('printBtn').addEventListener('click', () => window.print());



        // Add Time Slot button

        const addTimeSlotBtn = document.getElementById('addTimeSlotBtn');
        if (addTimeSlotBtn) {
            addTimeSlotBtn.addEventListener('click', () => this.showAddTimeSlotModal());
        }



        // Time Slot Modal events

        const closeTimeSlotModal = document.getElementById('closeTimeSlotModal');
        if (closeTimeSlotModal) {
            closeTimeSlotModal.addEventListener('click', () => this.hideTimeSlotModal());
        }

        const cancelTimeSlot = document.getElementById('cancelTimeSlot');
        if (cancelTimeSlot) {
            cancelTimeSlot.addEventListener('click', () => this.hideTimeSlotModal());
        }

        const saveTimeSlot = document.getElementById('saveTimeSlot');
        if (saveTimeSlot) {
            saveTimeSlot.addEventListener('click', () => this.saveTimeSlot());
        }



        // Section filter dropdowns

        document.getElementById('academicYear').addEventListener('change', (e) => {

            const programSelect = document.getElementById('program');

            programSelect.innerHTML = '<option value="">-- Select Program --</option>';

            programSelect.disabled = !e.target.value;

            this.resetSectionDropdowns();



            if (e.target.value) {

                this.loadPrograms(e.target.value);

            }

        });



        document.getElementById('program').addEventListener('change', (e) => {

            const semesterSelect = document.getElementById('semester');

            semesterSelect.innerHTML = '<option value="">-- Select Year --</option>';

            semesterSelect.disabled = !e.target.value;

            document.getElementById('section').innerHTML = '<option value="">-- Select Year First --</option>';

            document.getElementById('section').disabled = true;



            if (e.target.value) {

                this.loadSemesters(e.target.value);

            }

        });



        document.getElementById('semester').addEventListener('change', (e) => {

            const sectionSelect = document.getElementById('section');

            sectionSelect.innerHTML = '<option value="">-- Select Section --</option>';

            sectionSelect.disabled = !e.target.value;



            if (e.target.value) {

                const programId = document.getElementById('program').value;
                this.loadSections(e.target.value, programId);

            }

        });



        // Faculty filter dropdowns

        document.getElementById('facultyAcademicYear').addEventListener('change', (e) => {

            const facultySelect = document.getElementById('faculty');

            facultySelect.innerHTML = '<option value="">-- Select Faculty --</option>';

            facultySelect.disabled = !e.target.value;



            if (e.target.value) {

                this.loadFaculty(e.target.value);

            }

        });

    },



    toggleViewFilters() {

        const sectionFilters = document.getElementById('sectionFilters');

        const facultyFilters = document.getElementById('facultyFilters');



        if (this.state.viewType === 'section') {

            sectionFilters.style.display = 'block';

            facultyFilters.style.display = 'none';

        } else {

            sectionFilters.style.display = 'none';

            facultyFilters.style.display = 'block';

        }

    },



    resetSectionDropdowns() {

        document.getElementById('semester').innerHTML = '<option value="">-- Select Program First --</option>';

        document.getElementById('semester').disabled = true;

        document.getElementById('section').innerHTML = '<option value="">-- Select Year First --</option>';

        document.getElementById('section').disabled = true;

    },



    async loadAcademicYears() {

        try {

            const response = await Api.get('/academic/academic-years/');

            this.state.academicYears = response.results || response;



            const sectionYearSelect = document.getElementById('academicYear');

            const facultyYearSelect = document.getElementById('facultyAcademicYear');



            sectionYearSelect.innerHTML = '<option value="">-- Select Academic Year --</option>';

            facultyYearSelect.innerHTML = '<option value="">-- Select Academic Year --</option>';



            this.state.academicYears.forEach(year => {

                const option1 = document.createElement('option');

                option1.value = year.id;

                option1.textContent = Utils.escapeHtml(year.year);

                sectionYearSelect.appendChild(option1);



                const option2 = document.createElement('option');

                option2.value = year.id;

                option2.textContent = Utils.escapeHtml(year.year);

                facultyYearSelect.appendChild(option2);

            });

        } catch (error) {

            console.error('Failed to load academic years:', error);

        }

    },



    async loadPrograms(academicYearId) {

        try {

            const response = await Api.get(`/academic/programs/?academic_year=${academicYearId}`);

            this.state.programs = response.results || response;



            const select = document.getElementById('program');

            select.innerHTML = '<option value="">-- Select Program --</option>';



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

            this.state.semesters = response.results || response;



            const select = document.getElementById('semester');

            select.innerHTML = '<option value="">-- Select Year --</option>';



            this.state.semesters.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = `Year ${(sem.year_number)} - ${Utils.escapeHtml(sem.name || '')}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadSections(semesterId, programId = null) {

        try {

            // Filter by course_year, and optionally by program
            let url = `/academic/sections/?course_year=${semesterId}`;
            if (programId) {
                url += `&program=${programId}`;
            }

            const response = await Api.get(url);

            this.state.sections = response.results || response;



            const select = document.getElementById('section');

            select.innerHTML = '<option value="">-- Select Section --</option>';



            // Group sections by program for better organization
            const groupedByProgram = {};
            this.state.sections.forEach(sec => {
                const programName = sec.course_year_program || 'Unknown Program';
                if (!groupedByProgram[programName]) {
                    groupedByProgram[programName] = [];
                }
                groupedByProgram[programName].push(sec);
            });

            // Create optgroups for each program
            Object.keys(groupedByProgram).sort().forEach(programName => {
                const optgroup = document.createElement('optgroup');
                optgroup.label = programName;

                groupedByProgram[programName].forEach(sec => {
                    const option = document.createElement('option');
                    option.value = sec.id;
                    option.textContent = `SECTION ${Utils.escapeHtml(sec.name)}`;
                    optgroup.appendChild(option);
                });

                select.appendChild(optgroup);
            });

        } catch (error) {

            console.error('Failed to load sections:', error);

        }

    },



    async loadFaculty(academicYearId) {

        try {

            console.log('[LoadFaculty] Loading faculty...');

            const response = await Api.get(`/auth/users/?role=faculty&is_active=true`);

            this.state.faculty = response.results || response;

            console.log('[LoadFaculty] Faculty data loaded:', this.state.faculty);



            const select = document.getElementById('faculty');

            select.innerHTML = '<option value="">-- Select Faculty --</option>';



            this.state.faculty.forEach(fac => {
                const option = document.createElement('option');
                option.value = fac.id;

                // Build a clean display name - try multiple fields
                let displayName = 'Unknown';

                // Try full_name first
                if (fac.full_name && fac.full_name.trim() && fac.full_name !== ' ') {
                    displayName = fac.full_name.trim();
                }
                // Try first_name + last_name
                else if (fac.first_name || fac.last_name) {
                    const parts = [fac.first_name, fac.last_name].filter(n => n && n && n.trim());
                    if (parts.length > 0) {
                        displayName = parts.join(' ');
                    }
                }
                // Try username
                if (displayName === 'Unknown' && fac.username) {
                    displayName = fac.username;
                }
                // Try email
                if (displayName === 'Unknown' && fac.email) {
                    displayName = fac.email.split('@')[0];
                }
                // Fallback to ID
                if (displayName === 'Unknown') {
                    displayName = `Faculty ${fac.id}`;
                }

                console.log('Faculty member:', fac.id, '→', displayName);
                option.textContent = displayName;

                select.appendChild(option);
            });

        } catch (error) {

            console.error('Failed to load faculty:', error);

        }

    },



    async loadTimeSlots() {

        try {

            const response = await Api.get('/timetable/time-slots/');

            this.state.timeSlots = response.results || response;

        } catch (error) {

            console.error('Failed to load time slots:', error);

        }

    },



    async fetchTimetable() {

        if (this.state.viewType === 'section') {

            await this.fetchSectionTimetable();

        } else {

            await this.fetchFacultyTimetable();

        }

    },



    async fetchSectionTimetable() {

        const sectionId = document.getElementById('section').value;

        const academicYearId = document.getElementById('academicYear').value;



        if (!sectionId || !academicYearId) {

            Utils.showToast('Please select academic year and section', 'warning');

            return;

        }



        const programId = document.getElementById('program').value || '';

        const sectionObj = (this.state.sections || []).find(s => String(s.id) === String(sectionId));

        this.state.sectionContext = {

            academic_year: academicYearId,

            program: programId,

            course_year: sectionObj ? sectionObj.course_year : '',

            section: sectionId

        };



        const tbody = document.getElementById('grid-body');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading timetable...</td></tr>';



        try {

            const params = {

                section_id: sectionId,

                academic_year_id: academicYearId

            };



            const response = await Api.get('/timetable/timetable/by-section/', params);

            this.state.timetableData = response;

            this.renderGrid();

        } catch (error) {

            Utils.showError('grid-body', 'Failed to load timetable. ' + (error.data?.detail || 'Please try again.'), () => this.fetchSectionTimetable());

        }

    },



    async fetchFacultyTimetable() {

        const facultyId = document.getElementById('faculty').value;

        const academicYearId = document.getElementById('facultyAcademicYear').value;



        if (!facultyId || !academicYearId) {

            Utils.showToast('Please select academic year and faculty', 'warning');

            return;

        }



        const tbody = document.getElementById('grid-body');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading timetable...</td></tr>';



        try {

        const params = {

            faculty_id: facultyId,

            academic_year_id: academicYearId

        };

        console.log('Fetching faculty timetable with params:', params);

        this.state.facultyContext = {

            academic_year: academicYearId,

            faculty: facultyId

        };


            const response = await Api.get('/timetable/timetable/by-faculty/', params);

            this.state.timetableData = response;

            this.renderGrid();

        } catch (error) {

            Utils.showError('grid-body', 'Failed to load timetable. ' + (error.data?.detail || 'Please try again.'), () => this.fetchFacultyTimetable());

        }

    },



    renderGrid() {

        const tbody = document.getElementById('grid-body');



        if (!this.state.timeSlots || this.state.timeSlots.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No time slots configured</td></tr>';

            return;

        }



        const days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];

        const dayLabels = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];



        // Build rows for each time slot

        let html = '';



        this.state.timeSlots.forEach(slot => {

            const slotLabel = `${this.formatTime(slot.start_time)} - ${this.formatTime(slot.end_time)}`;



            html += '<tr>';

            html += `<td>${slotLabel}</td>`;



            days.forEach((day, index) => {

                const entries = this.getEntriesForDayAndSlot(day, slot.start_time, slot.end_time);



                if (entries.length > 0) {
                    html += '<td>';
                    entries.forEach(entry => {
                        const classes = ['tt-entry'];
                        // Backend returns 'room' as either classroom room_number or laboratory lab_code
                        // We can detect lab by checking if the entry has 'section' field (faculty view) vs 'faculty' field (section view)
                        // Or check if room contains lab code pattern
                        const isLab = this.state.viewType === 'faculty' &&
                                     entry.section && entry.room && entry.room.match(/^LAB-/i);
                        if (isLab) classes.push('lab');

                        // Privileged roles (same gating as the "+" on empty cells) can click
                        // an assigned slot to edit it
                        if (this.state.canAddEntry && entry.id) {
                            classes.push('tt-entry-editable');
                            html += `<div class="${classes.join(' ')}" role="button" tabindex="0" title="Edit timetable entry" onclick="TimetableView.editEntry(${entry.id})" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();TimetableView.editEntry(${entry.id})}">`;
                        } else {
                            html += `<div class="${classes.join(' ')}">`;
                        }
                        html += `<span class="tt-subject">${Utils.escapeHtml(entry.subject_code || '')}</span>`;
                        // For section view, show faculty; for faculty view, show section
                        if (this.state.viewType === 'section') {
                            html += `<span class="tt-faculty">${Utils.escapeHtml(entry.faculty || '')}</span>`;
                        } else {
                            html += `<span class="tt-faculty">${Utils.escapeHtml(entry.section || '')}</span>`;
                        }
                        html += `<span class="tt-room">${Utils.escapeHtml(entry.room || '-')}</span>`;
                        html += `</div>`;
                    });
                    html += '</td>';
                } else {
                    if (this.state.canAddEntry) {
                        const url = this.buildCreateUrl(day, slot);
                        html += `<td class="tt-empty-cell"><a class="tt-empty tt-add" href="${url}" title="Add timetable entry in this slot"><i class="fas fa-plus"></i></a></td>`;
                    } else {
                        html += '<td><span class="tt-empty">-</span></td>';
                    }
                }

            });



            html += '</tr>';

        });



        tbody.innerHTML = html;

    },



    getEntriesForDayAndSlot(day, startTime, endTime) {
        if (!this.state.timetableData) return [];

        const dayEntries = this.state.timetableData[day] || [];
        const startTimeStr = this.formatTime(startTime);
        const endTimeStr = this.formatTime(endTime);

        console.log(`Checking ${day} for slot ${startTimeStr}-${endTimeStr}:`, dayEntries.length, 'entries found');

        return dayEntries.filter(entry => {
            // Backend returns 'slot' as "HH:MM-HH:MM", need to split and compare
            const entrySlot = entry.slot || '';
            const entryStart = entrySlot.split('-')[0];
            const entryEnd = entrySlot.split('-')[1] || '';

            const match = entryStart === startTimeStr && entryEnd === endTimeStr;
            if (match) {
                console.log('Matched entry:', entry);
            }
            return match;
        });
    },



    formatTime(timeStr) {

        if (!timeStr) return '';

        // Format "HH:MM:SS" to "HH:MM"

        if (timeStr.includes(':')) {

            const parts = timeStr.split(':');

            return `${parts[0]}:${parts[1]}`;

        }

        return timeStr;

    },



    buildCreateUrl(day, slot) {

        const ctx = this.state.viewType === 'section' ? this.state.sectionContext : this.state.facultyContext;

        const params = new URLSearchParams();

        if (ctx) {
            if (ctx.academic_year) params.set('academic_year', ctx.academic_year);
            if (ctx.program) params.set('program', ctx.program);
            if (ctx.course_year) params.set('course_year', ctx.course_year);
            if (ctx.section) params.set('section', ctx.section);
        }

        params.set('day', day);

        if (slot && slot.id) params.set('time_slot', slot.id);

        return `/timetable/create/?${params.toString()}`;

    },



    editEntry(entryId) {

        window.location.href = `/timetable/create/?edit_id=${entryId}`;

    },



    clearGrid() {

        const tbody = document.getElementById('grid-body');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Select filters and click "Fetch Timetable" to view</td></tr>';

    },



    checkPermissions() {
        // Super Admin / Platform Admin / HOD can add entries by clicking empty slots
        this.state.canAddEntry = Auth.hasRole('super_admin') || Auth.hasRole('platform_admin') || Auth.hasRole('hod');
    },



    showAddTimeSlotModal() {
        const modal = document.getElementById('timeSlotModal');
        if (modal) {
            modal.classList.add('active');
            const form = document.getElementById('timeSlotForm');
            if (form) {
                form.reset();
            }
        }
    },

    hideTimeSlotModal() {
        const modal = document.getElementById('timeSlotModal');
        if (modal) {
            modal.classList.remove('active');
        }
    },



    async saveTimeSlot() {
        const slotNumber = document.getElementById('slotNumber').value;
        const startTime = document.getElementById('startTime').value;
        const endTime = document.getElementById('endTime').value;
        const breakType = document.getElementById('breakType').value;
        const isActive = document.getElementById('isActive').checked;

        if (!slotNumber || !startTime || !endTime) {
            Utils.showToast('Please fill in all required fields', 'warning');
            return;
        }

        try {
            const data = {
                slot_number: parseInt(slotNumber),
                start_time: startTime,
                end_time: endTime,
                break_type: breakType,
                is_active: isActive
            };

            await Api.post('/timetable/time-slots/', data);
            Utils.showToast('Time slot created successfully', 'success');
            this.hideTimeSlotModal();
            this.loadTimeSlots(); // Reload time slots
        } catch (error) {
            Utils.showToast('Failed to create time slot: ' + (error.data?.detail || error.message), 'error');
        }
    }

};

