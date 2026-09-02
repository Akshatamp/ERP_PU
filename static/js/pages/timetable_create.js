const TimetableCreate = {

    state: {

        isEditMode: false,

        editId: null,

        academicYears: [],

        programs: [],

        years: [],

        sections: [],

        facultyAllocations: [],

        timeSlots: [],

        classrooms: [],

        laboratories: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Check for edit mode

        const editId = Utils.getParam('edit_id');

        if (editId) {

            this.state.isEditMode = true;

            this.state.editId = editId;

            document.getElementById('formTitle').textContent = 'Edit Timetable Entry';

            this.loadEntryForEdit(editId);

        }



        this.bindEvents();

        this.loadRoomsAndLabs();

        this.applyPreset();

    },



    bindEvents() {

        document.getElementById('backToListBtn').addEventListener('click', () => {

            window.location.href = '/timetable/';

        });



        document.getElementById('cancelBtn').addEventListener('click', () => {

            window.location.href = '/timetable/';

        });



        document.getElementById('submitBtn').addEventListener('click', (e) => this.handleSubmit(e, false));

        document.getElementById('saveAndAddBtn').addEventListener('click', (e) => this.handleSubmit(e, true));



        // Chained dropdowns

        document.getElementById('academic_year').addEventListener('change', async (e) => {

            const yearId = e.target.value;

            const programSelect = document.getElementById('program');



            programSelect.innerHTML = '<option value="">-- Select Program --</option>';

            programSelect.disabled = !yearId;

            this.resetyear();

            this.resetSection();

            this.resetSubjectFaculty();



            if (yearId) {

                programSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                try {

                    await this.loadPrograms(yearId);

                } catch (error) {

                    programSelect.innerHTML = '<option value="">-- Select Program --</option>';

                }

            }

        });



        document.getElementById('program').addEventListener('change', async (e) => {

            const programId = e.target.value;

            const yearSelect = document.getElementById('year');



            this.resetyear();

            this.resetSection();

            this.resetSubjectFaculty();



            if (programId) {

                yearSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                yearSelect.disabled = true;

                try {

                    await this.loadyears(programId);

                } catch (error) {

                    yearSelect.innerHTML = '<option value="">-- Select Year --</option>';

                    yearSelect.disabled = false;

                }

            }

        });



        document.getElementById('year').addEventListener('change', async (e) => {

            const yearId = e.target.value;

            const sectionSelect = document.getElementById('section');

            const allocationSelect = document.getElementById('subject_faculty_allocation');



            this.resetSection();

            this.resetSubjectFaculty();



            if (yearId) {

                sectionSelect.disabled = true;

                allocationSelect.disabled = true;

                sectionSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                allocationSelect.innerHTML = '<option value="" disabled>Loading...</option>';



                try {

                    await Promise.all([

                        this.loadSections(yearId),

                        this.loadFacultyAllocations(yearId)

                    ]);

                } catch (error) {

                    sectionSelect.innerHTML = '<option value="">-- Select Section --</option>';

                    allocationSelect.innerHTML = '<option value="">-- Select Subject & Faculty --</option>';

                    sectionSelect.disabled = false;

                    allocationSelect.disabled = false;

                }

            }

        });



        // Section change: reload the Subject & Faculty dropdown scoped to
        // the selected section (same faculty in Sections A and B then only
        // shows the selected section's allocation)
        document.getElementById('section').addEventListener('change', async (e) => {

            const sectionId = e.target.value;
            const yearId = document.getElementById('year').value;
            if (!yearId) return;

            const allocationSelect = document.getElementById('subject_faculty_allocation');
            allocationSelect.innerHTML = '<option value="" disabled>Loading...</option>';
            allocationSelect.disabled = true;

            try {
                await this.loadFacultyAllocations(yearId, sectionId || null);
            } catch (error) {
                allocationSelect.innerHTML = '<option value="">-- Select Subject & Faculty --</option>';
                allocationSelect.disabled = false;
            }

        });



        document.getElementById('room_type').addEventListener('change', (e) => {

            const isLab = e.target.value === 'lab';

            document.getElementById('classroomGroup').style.display = isLab ? 'none' : 'block';

            document.getElementById('laboratoryGroup').style.display = isLab ? 'block' : 'none';



            // Clear the opposite selection

            if (isLab) {

                document.getElementById('classroom').value = '';

            } else {

                document.getElementById('laboratory').value = '';

            }

        });

    },



    async applyPreset() {

        const params = new URLSearchParams(window.location.search);

        const academicYear = params.get('academic_year');

        const program = params.get('program');

        const courseYear = params.get('course_year');

        const section = params.get('section');

        const day = params.get('day');

        const timeSlot = params.get('time_slot');



        await this.loadAcademicYears();

        await this.loadTimeSlots();



        if (academicYear) {

            const aySelect = document.getElementById('academic_year');

            aySelect.value = academicYear;

            if (!aySelect.value) {

                Utils.showToast('Academic year from link not found', 'warning');

            } else {

                await this.loadPrograms(academicYear);

                if (program) {

                    const progSelect = document.getElementById('program');

                    progSelect.value = program;

                    if (!progSelect.value) {

                        Utils.showToast('Program from link not found', 'warning');

                    } else {

                        await this.loadyears(program);

                        if (courseYear) {

                            const yearSelect = document.getElementById('year');

                            yearSelect.value = courseYear;

                            if (!yearSelect.value) {

                                Utils.showToast('Year from link not found', 'warning');

                            } else {

                                await this.loadSections(courseYear);

                                // Set the section BEFORE loading allocations so
                                // the dropdown is scoped to it (View page + link)
                                if (section) {

                                    document.getElementById('section').value = section;

                                }

                                await this.loadFacultyAllocations(courseYear, section || null);

                            }

                        }

                    }

                }

            }

        }



        if (day) {

            document.getElementById('day').value = day;

        }



        if (timeSlot) {

            const tsSelect = document.getElementById('time_slot');

            tsSelect.value = timeSlot;

            if (!tsSelect.value) {

                Utils.showToast('Time slot from link not found', 'warning');

            }

        }

    },



    resetyear() {

        document.getElementById('year').innerHTML = '<option value="">-- Select Program First --</option>';

        document.getElementById('year').disabled = true;

    },



    resetSection() {

        document.getElementById('section').innerHTML = '<option value="">-- Select Year First --</option>';

        document.getElementById('section').disabled = true;

    },



    resetSubjectFaculty() {

        document.getElementById('subject_faculty_allocation').innerHTML = '<option value="">-- Select Year First --</option>';

        document.getElementById('subject_faculty_allocation').disabled = true;

        // Remove help message if exists

        const existingHelp = document.getElementById('allocation-help');

        if (existingHelp) existingHelp.remove();

    },



    async loadAcademicYears() {

        try {

            console.log('[TimetableCreate] Loading academic years...');

            const response = await Api.get('/academic/academic-years/');

            console.log('[TimetableCreate] API response:', response);

            this.state.academicYears = response.results || response;

            console.log('[TimetableCreate] Parsed academic years:', this.state.academicYears);

            console.log('[TimetableCreate] Is array?', Array.isArray(this.state.academicYears));



            const select = document.getElementById('academic_year');

            if (!select) {

                console.error('[TimetableCreate] Select element not found!');

                return;

            }

            select.innerHTML = '<option value="">-- Select Academic Year --</option>';



            if (Array.isArray(this.state.academicYears) && this.state.academicYears.length > 0) {

                this.state.academicYears.forEach((sem, index) => {

                    console.log(`[TimetableCreate] Processing year ${index}:`, sem);

                    const option = document.createElement('option');

                    option.value = sem.id;

                    option.textContent = Utils.escapeHtml(sem.year || sem.name || `Year ${sem.id}`);

                    console.log(`[TimetableCreate] Created option: value=${option.value}, text=${option.textContent}`);

                    select.appendChild(option);

                });

                console.log(`[TimetableCreate] Total options added: ${select.options.length - 1}`);

            } else {

                console.warn('[TimetableCreate] No academic years found!');

                select.innerHTML = '<option value="">-- No Academic Years --</option>';

            }

        } catch (error) {

            console.error('[TimetableCreate] Failed to load academic years:', error);

            const select = document.getElementById('academic_year');

            if (select) {

                select.innerHTML = '<option value="">-- Error Loading --</option>';

            }

        }

    },



    async loadPrograms(academicYearId) {

        try {

            const response = await Api.get(`/academic/programs/?academic_year=${academicYearId}`);

            this.state.programs = response.results || response;



            const select = document.getElementById('program');

            select.innerHTML = '<option value="">-- Select Program --</option>';

            select.disabled = false;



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

            throw error;

        }

    },



    async loadyears(programId) {

        try {

            const response = await Api.get(`/academic/course-years/?program=${programId}`);

            this.state.years = response.results || response;



            const select = document.getElementById('year');

            select.innerHTML = '<option value="">-- Select Year --</option>';

            select.disabled = false;



            this.state.years.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = `Year ${sem.year_number || ''} - ${Utils.escapeHtml(sem.name || '')}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load years:', error);

            throw error;

        }

    },



    async loadSections(yearId) {

        try {

            const response = await Api.get(`/academic/sections/?course_year=${yearId}`);

            this.state.sections = response.results || response;



            const select = document.getElementById('section');

            select.innerHTML = '<option value="">-- Select Section --</option>';

            select.disabled = false;



            this.state.sections.forEach(sec => {

                const option = document.createElement('option');

                option.value = sec.id;

                option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load sections:', error);

            throw error;

        }

    },



    async loadFacultyAllocations(yearId, sectionId = null) {

        try {

            // Filter by the selected section (and the form's Academic Year -
            // a course year spans multiple AYs) so only that scope's
            // faculty/subject allocations are listed. Without this, the same
            // faculty+subject appears once per section/year.
            let url = `/academic/faculty-subject-allocations/?course_year=${yearId}&is_active=true`;
            if (sectionId) {
                url += `&section=${sectionId}`;
            }
            const academicYearId = document.getElementById('academic_year')?.value;
            if (academicYearId) {
                url += `&academic_year=${academicYearId}`;
            }
            const response = await Api.get(url);

            let allocations = response.results || response || [];

            // Belt-and-braces: never render identical faculty+subject options
            // twice (dedupe by faculty+course_subject+section, keep first)
            const seen = new Set();
            allocations = allocations.filter(a => {
                const key = `${a.faculty}|${a.course_subject}|${a.section}`;
                if (seen.has(key)) return false;
                seen.add(key);
                return true;
            });

            this.state.facultyAllocations = allocations;

            console.log('Faculty allocations loaded:', this.state.facultyAllocations.length, 'allocations');

            const select = document.getElementById('subject_faculty_allocation');

            select.innerHTML = '<option value="">-- Select Subject & Faculty --</option>';

            select.disabled = false;

            if (this.state.facultyAllocations.length === 0) {
                const option = document.createElement('option');
                option.value = '';
                option.disabled = true;
                option.textContent = sectionId
                    ? 'No faculty allocations for this section'
                    : 'No faculty allocations found - Configure first';
                option.style.color = '#94A3B8';
                select.appendChild(option);
                console.warn('No faculty-subject allocations configured for year:', yearId, 'section:', sectionId);

                // Show helpful message
                const helpDiv = document.createElement('div');
                helpDiv.id = 'allocation-help';
                helpDiv.style.cssText = 'margin-top: 8px; padding: 10px; background: #fef3c7; border: 1px solid #F59E0B; border-radius: 4px; font-size: 13px;';
                helpDiv.innerHTML = `
                    <i class="fas fa-info-circle" style="color: #92400E;"></i>
                    <strong style="color: #92400E;">No Faculty Allocations Found</strong><br>
                    You need to configure faculty-subject allocations first.
                    <a href="/faculty-allocations/" target="_blank" style="color: #0066cc; text-decoration: underline;">Open Faculty Allocations</a>
                `;
                select.parentElement.appendChild(helpDiv);
            } else {

                // Remove any existing help message
                const existingHelp = document.getElementById('allocation-help');
                if (existingHelp) existingHelp.remove();

                this.state.facultyAllocations.forEach(alloc => {

                    const option = document.createElement('option');

                    option.value = alloc.id;

                    // When no section is selected yet, allocations across
                    // sections are listed - suffix the section name so the
                    // same faculty+subject is clearly distinguishable
                    const base = `${Utils.escapeHtml(alloc.course_subject_code)} - ${Utils.escapeHtml(alloc.course_subject_name)} (${Utils.escapeHtml(alloc.faculty_name)})`;
                    option.textContent = sectionId
                        ? base
                        : `${base} - ${Utils.escapeHtml(alloc.section_name || 'Section ' + alloc.section)}`;

                    select.appendChild(option);

                });
            }
        } catch (error) {

            console.error('Failed to load faculty allocations:', error);

            const select = document.getElementById('subject_faculty_allocation');

            select.innerHTML = '<option value="" disabled>Error loading allocations</option>';

            throw error;

        }

    },



    async loadTimeSlots() {

        try {

            const response = await Api.get('/timetable/time-slots/');

            this.state.timeSlots = response.results || response;



            const select = document.getElementById('time_slot');

            select.innerHTML = '<option value="">-- Select Time Slot --</option>';



            this.state.timeSlots.forEach(slot => {

                const option = document.createElement('option');

                option.value = slot.id;

                const startTime = this.formatTime(slot.start_time);

                const endTime = this.formatTime(slot.end_time);

                option.textContent = `${startTime} - ${endTime}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load time slots:', error);

            const select = document.getElementById('time_slot');

            if (select) {

                select.innerHTML = '<option value="">-- Error Loading --</option>';

            }

        }

    },



    async loadRoomsAndLabs() {

        try {

            const [classroomResp, labResp] = await Promise.all([

                Api.get('/timetable/classrooms/'),

                Api.get('/timetable/laboratories/')

            ]);



            this.state.classrooms = classroomResp.results || classroomResp;

            this.state.laboratories = labResp.results || labResp;



            // Populate classrooms

            const classroomSelect = document.getElementById('classroom');

            classroomSelect.innerHTML = '<option value="">-- Select Classroom --</option>';

            this.state.classrooms.forEach(room => {

                const option = document.createElement('option');

                option.value = room.id;

                option.textContent = `${Utils.escapeHtml(room.room_number)} - ${Utils.escapeHtml(room.building || '')} (Cap: ${room.capacity || '-'})`;

                classroomSelect.appendChild(option);

            });



            // Populate laboratories

            const labSelect = document.getElementById('laboratory');

            labSelect.innerHTML = '<option value="">-- Select Laboratory --</option>';

            this.state.laboratories.forEach(lab => {

                const option = document.createElement('option');

                option.value = lab.id;

                option.textContent = `${Utils.escapeHtml(lab.lab_name)} - ${Utils.escapeHtml(lab.building || '')} (Cap: ${lab.capacity || '-'})`;

                labSelect.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load rooms/labs:', error);

            const classroomSelect = document.getElementById('classroom');

            const labSelect = document.getElementById('laboratory');

            if (classroomSelect) {

                classroomSelect.innerHTML = '<option value="">-- Error Loading --</option>';

            }

            if (labSelect) {

                labSelect.innerHTML = '<option value="">-- Error Loading --</option>';

            }

        }

    },



    formatTime(timeStr) {

        if (!timeStr) return '';

        return timeStr.substring(0, 5);

    },



    async loadEntryForEdit(id) {

        try {

            const data = await Api.get(`/timetable/timetable-entries/${id}/`);



            // Load dependent data in order

            if (data.academic_year) {

                await this.loadPrograms(data.academic_year);

                document.getElementById('academic_year').value = data.academic_year;

            }



            if (data.program) {

                await this.loadyears(data.program);

                document.getElementById('program').value = data.program;

            }



            if (data.course_year) {

                await this.loadSections(data.course_year);

                document.getElementById('year').value = data.course_year;

                // Set the section BEFORE loading allocations so the dropdown
                // is scoped to the entry's section (edit mode)
                document.getElementById('section').value = data.section || '';

                await this.loadFacultyAllocations(data.course_year, data.section || null);

            } else {

                document.getElementById('section').value = data.section || '';

            }

            document.getElementById('subject_faculty_allocation').value = data.faculty_subject_allocation || '';

            document.getElementById('day').value = data.day || '';

            document.getElementById('time_slot').value = data.time_slot || '';

            document.getElementById('room_type').value = data.is_lab ? 'lab' : 'lecture';

            document.getElementById('classroom').value = data.classroom || '';

            document.getElementById('laboratory').value = data.laboratory || '';

            document.getElementById('is_published').checked = data.is_published || false;



            // Toggle room type display

            document.getElementById('classroomGroup').style.display = data.is_lab ? 'none' : 'block';

            document.getElementById('laboratoryGroup').style.display = data.is_lab ? 'block' : 'none';

        } catch (error) {

            Utils.showToast('Failed to load entry details', 'danger');

            console.error(error);

        }

    },



    clearErrors() {

        document.querySelectorAll('.form-group').forEach(group => group.classList.remove('has-error'));

        document.querySelectorAll('.error-text').forEach(span => span.textContent = '');

        document.getElementById('formAlert').style.display = 'none';

    },



    showError(field, message) {

        const group = document.getElementById(field)?.closest('.form-group');

        const errorSpan = document.getElementById(`${field}-error`);

        if (group && errorSpan) {

            group.classList.add('has-error');

            errorSpan.textContent = message;

        }

    },



    showNonFieldErrors(errors) {

        const alertBox = document.getElementById('formAlert');

        if (alertBox && errors) {

            alertBox.innerHTML = errors.join('<br>');

            alertBox.style.display = 'block';

        }

    },



    async handleSubmit(e, saveAndAdd) {

        e.preventDefault();



        this.clearErrors();



        const roomType = document.getElementById('room_type').value;

        const classroom = roomType === 'lecture' ? document.getElementById('classroom').value : null;

        const laboratory = roomType === 'lab' ? document.getElementById('laboratory').value : null;



        const formData = {
            // Note: faculty_subject_allocation will be converted to faculty and course_subject by the serializer
            faculty_subject_allocation: document.getElementById('subject_faculty_allocation').value || null,
            academic_year: document.getElementById('academic_year').value || null,
            course_year: document.getElementById('year').value || null,
            section: document.getElementById('section').value || null,
            day: document.getElementById('day').value || null,
            time_slot: document.getElementById('time_slot').value || null,
            classroom: classroom,
            laboratory: laboratory,
            is_published: document.getElementById('is_published').checked
        };

        console.log('Submitting form data:', formData); // Debug log



        // Validation

        if (!formData.academic_year) {

            this.showError('academic_year', 'Academic year is required');

            return;

        }

        if (!formData.course_year) {

            this.showError('year', 'Year is required');

            return;

        }

        if (!formData.section) {

            this.showError('section', 'Section is required');

            return;

        }

        if (!formData.faculty_subject_allocation) {

            this.showError('subject_faculty_allocation', 'Subject & Faculty is required');

            return;

        }

        if (!formData.day) {

            this.showError('day', 'Day is required');

            return;

        }

        if (!formData.time_slot) {

            this.showError('time_slot', 'Time slot is required');

            return;

        }

        if (roomType === 'lecture' && !formData.classroom) {

            this.showError('classroom', 'Classroom is required for lecture type');

            return;

        }

        if (roomType === 'lab' && !formData.laboratory) {

            this.showError('laboratory', 'Laboratory is required for lab type');

            return;

        }



        try {

            const submitBtn = saveAndAdd ? document.getElementById('saveAndAddBtn') : document.getElementById('submitBtn');

            const btnText = submitBtn.querySelector('.btn-text');

            submitBtn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.isEditMode) {

                await Api.patch(`/timetable/timetable-entries/${this.state.editId}/`, formData);

                Utils.showToast('Timetable entry updated successfully', 'success');

            } else {

                await Api.post('/timetable/timetable-entries/', formData);

                Utils.showToast('Timetable entry created successfully', 'success');

            }



            if (saveAndAdd && !this.state.isEditMode) {

                // Reset form for new entry

                document.getElementById('timetableForm').reset();

                this.clearErrors();

                document.getElementById('classroomGroup').style.display = 'block';

                document.getElementById('laboratoryGroup').style.display = 'none';

            } else {

                // Redirect to list

                window.location.href = '/timetable/';

            }

        } catch (error) {
            console.error('Failed to save timetable entry:', error);
            console.error('Error response data:', error.data);
            console.error('Error status:', error.status);

            const errorMsg = error.data?.detail || 'Failed to save timetable entry';
            Utils.showToast(errorMsg, 'danger');



            // Handle conflict errors
            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    if (field === 'non_field_errors' || field === 'detail') {
                        const errors = Array.isArray(error.data[field]) ? error.data[field] : [error.data[field]];
                        this.showNonFieldErrors(errors);
                    } else if (Array.isArray(error.data[field])) {
                        this.showError(field, error.data[field][0]);

                    }

                });

            }

        } finally {

            const submitBtn = saveAndAdd ? document.getElementById('saveAndAddBtn') : document.getElementById('submitBtn');

            const btnText = submitBtn.querySelector('.btn-text');

            submitBtn.disabled = false;

            btnText.textContent = saveAndAdd ? 'Save & Add Another' : 'Save Entry';

        }

    }

};

