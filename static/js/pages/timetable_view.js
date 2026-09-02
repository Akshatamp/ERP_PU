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

        canAddEntry: false,

        canManageTimeSlots: false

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

        // Add Timetable Entry modal (the + icon on empty grid cells)
        const closeTtEntryModal = document.getElementById('closeTtEntryModal');
        if (closeTtEntryModal) {
            closeTtEntryModal.addEventListener('click', () => this.hideEntryModal());
        }
        const cancelTtEntry = document.getElementById('cancelTtEntry');
        if (cancelTtEntry) {
            cancelTtEntry.addEventListener('click', () => this.hideEntryModal());
        }
        const saveTtEntry = document.getElementById('saveTtEntry');
        if (saveTtEntry) {
            saveTtEntry.addEventListener('click', () => this.saveEntryModal());
        }
        const ttEntryFaculty = document.getElementById('ttEntryFaculty');
        if (ttEntryFaculty) {
            ttEntryFaculty.addEventListener('change', () => this.onEntryFacultyChange());
        }
        const ttEntryRoomType = document.getElementById('ttEntryRoomType');
        if (ttEntryRoomType) {
            ttEntryRoomType.addEventListener('change', () => this.onEntryRoomTypeChange());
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



            // Faculty can only view their own timetable - restrict the dropdown to self
            if (Auth.getRole() === 'faculty') {
                const me = Api.getUser();
                if (me && me.id) {
                    const option = document.createElement('option');
                    option.value = me.id;
                    const parts = [me.first_name, me.last_name].filter(n => n && n.trim());
                    option.textContent = parts.length > 0 ? parts.join(' ') : (me.username || me.email || 'My Timetable');
                    select.appendChild(option);
                    select.value = me.id;
                }
                return;
            }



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

            // Time-slot cell: privileged roles can click it to add a new time slot
            if (this.state.canManageTimeSlots) {
                html += `<td class="tt-slot-cell" role="button" tabindex="0" title="Add time slot" onclick="TimetableView.showAddTimeSlotModal()" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();TimetableView.showAddTimeSlotModal()}"><i class="fas fa-plus tt-slot-add-icon"></i>${slotLabel}</td>`;
            } else {
                html += `<td>${slotLabel}</td>`;
            }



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
                        html += `<td class="tt-empty-cell"><a class="tt-empty tt-add" role="button" tabindex="0" title="Add timetable entry in this slot" onclick="TimetableView.openAddEntryModal('${day}', ${slot.id})" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();TimetableView.openAddEntryModal('${day}', ${slot.id})}"><i class="fas fa-plus"></i></a></td>`;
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



    // editEntry(entryId) is defined with the Add/Edit Entry modal below -
    // clicking a filled cell opens the edit popup (no page redirect)



    clearGrid() {

        const tbody = document.getElementById('grid-body');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Select filters and click "Fetch Timetable" to view</td></tr>';

    },



    checkPermissions() {
        // Super Admin / Platform Admin / HOD can add entries by clicking empty slots
        this.state.canAddEntry = Auth.hasRole('super_admin') || Auth.hasRole('platform_admin') || Auth.hasRole('hod');
        // Roles allowed by the API to create time slots (POST /timetable/time-slots/)
        this.state.canManageTimeSlots = Auth.hasAnyRole('super_admin', 'hod', 'principal');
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
            await this.loadTimeSlots(); // Reload time slots
            this.renderGrid(); // Re-render grid so the new slot row appears
        } catch (error) {
            Utils.showToast('Failed to create time slot: ' + (error.data?.detail || error.message), 'error');
        }
    },

    // ---- Add/Edit Timetable Entry modal (+ icon / clicking an entry) ----

    async openAddEntryModal(day, slotId) {
        const slot = (this.state.timeSlots || []).find(s => s.id === slotId);
        if (!slot) {
            Utils.showToast('Time slot not found', 'warning');
            return;
        }

        const ctx = this.state.viewType === 'section' ? this.state.sectionContext : this.state.facultyContext;
        if (!ctx) {
            Utils.showToast('Please fetch a timetable first', 'warning');
            return;
        }

        this.state.entryModal = {
            mode: 'add',
            entryId: null,
            day,
            slotId,
            slotLabel: `${this.formatTime(slot.start_time)} - ${this.formatTime(slot.end_time)}`,
            allocations: [],
            classrooms: [],
            laboratories: [],
            // Fixed context for section-view saves (edit mode fills its own)
            academicYear: this.state.viewType === 'section' ? ctx.academic_year : undefined,
            courseYear: this.state.viewType === 'section' ? ctx.course_year : undefined,
            section: this.state.viewType === 'section' ? ctx.section : undefined
        };

        const dayLabel = day.charAt(0).toUpperCase() + day.slice(1);
        let contextHtml = `<strong>${dayLabel}</strong> &middot; ${this.state.entryModal.slotLabel}`;
        if (this.state.viewType === 'section') {
            const sectionSelect = document.getElementById('section');
            const sectionText = sectionSelect && sectionSelect.selectedIndex >= 0
                ? sectionSelect.options[sectionSelect.selectedIndex].textContent
                : (ctx.section || '');
            contextHtml += ` &middot; Section: <strong>${Utils.escapeHtml(sectionText)}</strong>`;
        } else {
            contextHtml += ` &middot; Faculty view`;
        }
        document.getElementById('ttEntryContext').innerHTML = contextHtml;

        document.getElementById('ttEntryModalTitle').textContent = 'Add Timetable Entry';
        document.getElementById('ttEntryPublished').checked = true;

        // Load allocations + rooms in parallel, then populate the modal
        const modal = document.getElementById('ttEntryModal');
        modal.classList.add('active');

        try {
            const allocOpts = this.state.viewType === 'section'
                ? { courseYear: ctx.course_year, section: ctx.section }
                : { faculty: ctx.faculty, academicYear: ctx.academic_year };
            await Promise.all([
                this.loadEntryAllocations(allocOpts),
                this.loadEntryRooms()
            ]);
            this.populateEntryFaculty();
            this.onEntryFacultyChange();
            document.getElementById('ttEntryRoomType').value = 'classroom';
            this.onEntryRoomTypeChange();
        } catch (error) {
            console.error('Failed to prepare entry modal:', error);
            Utils.showToast('Failed to load options. ' + (error.data?.detail || error.message || ''), 'danger');
        }
    },

    async editEntry(entryId) {
        let entry;
        try {
            entry = await Api.get(`/timetable/timetable-entries/${entryId}/`);
        } catch (error) {
            Utils.showToast('Failed to load entry. ' + (error.data?.detail || error.message || ''), 'danger');
            return;
        }

        const slotInfo = entry.time_slot_info || {};
        this.state.entryModal = {
            mode: 'edit',
            entryId: entry.id,
            day: entry.day,
            slotId: entry.time_slot,
            slotLabel: (slotInfo.start_time && slotInfo.end_time)
                ? `${this.formatTime(slotInfo.start_time)} - ${this.formatTime(slotInfo.end_time)}`
                : '',
            allocations: [],
            classrooms: [],
            laboratories: [],
            academicYear: entry.academic_year,
            courseYear: entry.course_year,
            section: entry.section
        };

        const dayLabel = entry.day ? (entry.day.charAt(0).toUpperCase() + entry.day.slice(1)) : '';
        document.getElementById('ttEntryContext').innerHTML =
            `<strong>${dayLabel}</strong> &middot; ${this.state.entryModal.slotLabel}` +
            ` &middot; Section: <strong>${Utils.escapeHtml(entry.section_name || entry.section || '')}</strong>`;

        document.getElementById('ttEntryModalTitle').textContent = 'Edit Timetable Entry';

        const modal = document.getElementById('ttEntryModal');
        modal.classList.add('active');

        try {
            await Promise.all([
                this.loadEntryAllocations({ courseYear: entry.course_year, section: entry.section }),
                this.loadEntryRooms()
            ]);
            this.populateEntryFaculty(entry.faculty);
            this.onEntryFacultyChange(entry.faculty_subject_allocation);

            const roomType = entry.is_lab ? 'laboratory' : 'classroom';
            document.getElementById('ttEntryRoomType').value = roomType;
            this.onEntryRoomTypeChange();
            const roomId = roomType === 'laboratory' ? entry.laboratory : entry.classroom;
            document.getElementById('ttEntryRoom').value = roomId || '';

            document.getElementById('ttEntryPublished').checked = !!entry.is_published;
        } catch (error) {
            console.error('Failed to prepare edit modal:', error);
            Utils.showToast('Failed to load options. ' + (error.data?.detail || error.message || ''), 'danger');
        }
    },

    hideEntryModal() {
        const modal = document.getElementById('ttEntryModal');
        if (modal) modal.classList.remove('active');
    },

    // Options: { courseYear, section } scopes to one section's allocations;
    // { faculty, academicYear } scopes to one faculty's allocations
    async loadEntryAllocations({ courseYear, section, faculty, academicYear } = {}) {
        let url;
        if (courseYear) {
            // Section scope (add in section view / any edit)
            url = `/academic/faculty-subject-allocations/?course_year=${courseYear}&is_active=true`;
            if (section) url += `&section=${section}`;
        } else if (faculty) {
            // Faculty scope (add in faculty view)
            url = `/academic/faculty-subject-allocations/?faculty=${faculty}&is_active=true`;
        } else {
            url = `/academic/faculty-subject-allocations/?is_active=true`;
        }
        const response = await Api.get(url);
        let allocations = response.results || response || [];

        // Client-side scoping for the faculty view (AY not a server filter)
        if (!courseYear && academicYear) {
            allocations = allocations.filter(a => String(a.academic_year) === String(academicYear));
        }

        this.state.entryModal.allocations = allocations;
    },

    async loadEntryRooms() {
        const [classroomRes, labRes] = await Promise.all([
            Api.get('/timetable/classrooms/', { is_active: true }),
            Api.get('/timetable/laboratories/', { is_active: true })
        ]);
        this.state.entryModal.classrooms = classroomRes.results || classroomRes || [];
        this.state.entryModal.laboratories = labRes.results || labRes || [];
    },

    populateEntryFaculty(selectedFacultyId = null) {
        const em = this.state.entryModal;
        const facultySelect = document.getElementById('ttEntryFaculty');
        const subjectSelect = document.getElementById('ttEntrySubject');

        const ctx = this.state.viewType === 'section' ? this.state.sectionContext : this.state.facultyContext;

        // Distinct faculties from the scoped allocations
        const seen = new Set();
        const faculties = [];
        em.allocations.forEach(a => {
            if (a.faculty && !seen.has(a.faculty)) {
                seen.add(a.faculty);
                faculties.push({ id: a.faculty, name: a.faculty_name || `Faculty #${a.faculty}` });
            }
        });

        facultySelect.innerHTML = '<option value="">-- Select Faculty --</option>';
        faculties.forEach(f => {
            const option = document.createElement('option');
            option.value = f.id;
            option.textContent = Utils.escapeHtml(f.name);
            facultySelect.appendChild(option);
        });

        if (selectedFacultyId) {
            facultySelect.value = selectedFacultyId;
        }

        // Faculty view ADD: the faculty is fixed by the filter - lock it.
        // Edit mode keeps it selectable (options are scoped to the entry's
        // section, so any listed faculty is valid).
        if (em.mode !== 'edit' && this.state.viewType === 'faculty' && ctx.faculty) {
            facultySelect.value = ctx.faculty;
            facultySelect.disabled = true;
        } else {
            facultySelect.disabled = faculties.length === 0;
        }

        subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';
        subjectSelect.disabled = true;

        if (em.allocations.length === 0) {
            facultySelect.innerHTML = '<option value="">No faculty allocations for this context</option>';
            Utils.showToast('No active faculty-subject allocations found for the selected filters', 'warning');
        }
    },

    onEntryFacultyChange(selectedAllocationId = null) {
        const em = this.state.entryModal;
        if (!em) return;
        const facultyId = document.getElementById('ttEntryFaculty').value;
        const subjectSelect = document.getElementById('ttEntrySubject');

        const options = em.allocations.filter(a => String(a.faculty) === String(facultyId));
        subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';
        options.forEach(a => {
            const option = document.createElement('option');
            option.value = a.id; // allocation id - the API resolves faculty+subject from it
            const label = this.state.viewType === 'section'
                ? `${a.course_subject_code || ''} - ${a.course_subject_name || ''}`
                : `${a.course_subject_code || ''} - ${a.course_subject_name || ''} (${a.section_name || 'Section ' + a.section})`;
            option.textContent = Utils.escapeHtml(label);
            subjectSelect.appendChild(option);
        });
        if (selectedAllocationId) {
            subjectSelect.value = selectedAllocationId;
        }
        subjectSelect.disabled = options.length === 0;
    },

    onEntryRoomTypeChange() {
        const em = this.state.entryModal;
        if (!em) return;
        const roomType = document.getElementById('ttEntryRoomType').value;
        const roomSelect = document.getElementById('ttEntryRoom');
        const rooms = roomType === 'laboratory' ? em.laboratories : em.classrooms;

        roomSelect.innerHTML = rooms.length
            ? '<option value="">-- Select Room --</option>'
            : `<option value="">No ${roomType === 'laboratory' ? 'laboratories' : 'classrooms'} available</option>`;
        rooms.forEach(r => {
            const option = document.createElement('option');
            option.value = r.id;
            option.textContent = Utils.escapeHtml(r.room_number || r.lab_code || r.name || `#${r.id}`);
            roomSelect.appendChild(option);
        });
        roomSelect.disabled = rooms.length === 0;
    },

    async saveEntryModal() {
        const em = this.state.entryModal;
        if (!em) return;

        const allocationId = document.getElementById('ttEntrySubject').value;
        const roomType = document.getElementById('ttEntryRoomType').value;
        const roomId = document.getElementById('ttEntryRoom').value;
        const isPublished = document.getElementById('ttEntryPublished').checked;

        if (!allocationId || !roomId) {
            Utils.showToast('Please select faculty, subject and room', 'warning');
            return;
        }

        const isEdit = em.mode === 'edit' && em.entryId;
        const payload = {
            faculty_subject_allocation: parseInt(allocationId),
            day: em.day,
            time_slot: em.slotId,
            is_published: isPublished
        };
        if (roomType === 'laboratory') {
            payload.laboratory = parseInt(roomId);
            // Clear the other room type (model forbids both being set)
            payload.classroom = null;
        } else {
            payload.classroom = parseInt(roomId);
            payload.laboratory = null;
        }
        if (em.courseYear && em.section) {
            // Fixed context: section view / edit mode
            payload.academic_year = em.academicYear;
            payload.course_year = em.courseYear;
            payload.section = em.section;
        } else {
            // Faculty view add: the allocation carries section/course year/AY
            const alloc = em.allocations.find(a => String(a.id) === String(allocationId));
            if (alloc) {
                payload.academic_year = alloc.academic_year;
                payload.course_year = alloc.course_year;
                payload.section = alloc.section;
            }
        }

        const saveBtn = document.getElementById('saveTtEntry');
        saveBtn.disabled = true;
        saveBtn.textContent = 'Saving...';

        try {
            if (isEdit) {
                await Api.patch(`/timetable/timetable-entries/${em.entryId}/`, payload);
                Utils.showToast('Timetable entry updated successfully', 'success');
            } else {
                await Api.post('/timetable/timetable-entries/', payload);
                Utils.showToast('Timetable entry added successfully', 'success');
            }
            this.hideEntryModal();
            // Refresh the grid for the active view
            if (this.state.viewType === 'faculty') {
                await this.fetchFacultyTimetable();
            } else {
                await this.fetchSectionTimetable();
            }
        } catch (error) {
            const detail = error.data?.detail || error.data?.error || error.message || (isEdit ? 'Failed to update entry' : 'Failed to add entry');
            // DRF validation errors may come as an object of field -> [msgs]
            if (error.data && typeof error.data === 'object' && !error.data.detail && !error.data.error) {
                const firstKey = Object.keys(error.data)[0];
                if (firstKey) {
                    const val = error.data[firstKey];
                    Utils.showToast(Array.isArray(val) ? val[0] : `${firstKey}: ${val}`, 'danger');
                    return;
                }
            }
            Utils.showToast(String(detail), 'danger');
        } finally {
            saveBtn.disabled = false;
            saveBtn.textContent = 'Save Entry';
        }
    }

};

