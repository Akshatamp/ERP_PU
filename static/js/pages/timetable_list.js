const TimetableList = {

    state: {

        page: 1,

        academicYearFilter: '',

        programFilter: '',

        yearFilter: '',

        sectionFilter: '',

        dayFilter: '',

        statusFilter: '',

        editingId: null,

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



        // Show Add and Publish buttons for Super Admin and HOD

        if (Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal')) {

            document.getElementById('addBtn').style.display = 'inline-flex';

            document.getElementById('publishAllBtn').style.display = 'inline-flex';

            const notifyBtn = document.getElementById('sendTimetableWhatsAppBtn');
            if (notifyBtn) notifyBtn.style.display = 'inline-flex';

        }

        // Excel bulk import

        ImportHelper.init({

            importUrl: '/timetable/timetable-entries/import/',

            templateUrl: '/timetable/timetable-entries/import/template/',

            filename: 'timetable_entries_import_template.xlsx',

            roles: ['super_admin', 'platform_admin', 'hod'],

            attachments: true,

            attachmentsUrl: '/timetable/timetable-entries/import/batches/',

            onComplete: () => this.loadData(),

        });



        this.bindEvents();

        this.loadAcademicYears();

        this.loadTimeSlots();

        this.loadRoomsAndLabs();

        this.loadData();

    },



    bindEvents() {

        document.getElementById('addBtn').addEventListener('click', () => this.openModal());

        document.getElementById('publishAllBtn').addEventListener('click', () => this.publishAllForSection());

        const notifyBtn = document.getElementById('sendTimetableWhatsAppBtn');
        if (notifyBtn) {
            notifyBtn.addEventListener('click', () => this.sendTimetableWhatsApp());
        }

        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());



        // Modal events

        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('modal').addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });

        document.getElementById('saveBtn').addEventListener('click', (e) => this.handleSubmit(e));



        // Filter events with chained dropdowns

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {

            this.state.academicYearFilter = e.target.value;

            this.state.programFilter = '';

            this.state.yearFilter = '';

            this.state.sectionFilter = '';

            this.state.page = 1;



            this.resetProgramFilter();

            this.resetyearFilter();

            this.resetSectionFilter();



            if (e.target.value) {

                this.loadPrograms(e.target.value, 'programFilter');

            }

            this.loadData();

        });



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.programFilter = e.target.value;

            this.state.yearFilter = '';

            this.state.sectionFilter = '';

            this.state.page = 1;



            this.resetyearFilter();

            this.resetSectionFilter();



            if (e.target.value) {

                this.loadyears(e.target.value, 'yearFilter', this.state.academicYearFilter);

            }

            this.loadData();

        });



        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.yearFilter = e.target.value;

            this.state.sectionFilter = '';

            this.state.page = 1;



            this.resetSectionFilter();



            if (e.target.value) {

                this.loadSections(e.target.value, 'sectionFilter');

            }

            this.loadData();

        });



        document.getElementById('sectionFilter').addEventListener('change', (e) => {

            this.state.sectionFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('dayFilter').addEventListener('change', (e) => {

            this.state.dayFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('statusFilter').addEventListener('change', (e) => {

            this.state.statusFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        // Modal dropdown events

        this.setupModalDropdowns();

    },



    setupModalDropdowns() {

        // Academic Year change -> Load Programs

        document.getElementById('academic_year').addEventListener('change', async (e) => {

            const yearId = e.target.value;

            const programSelect = document.getElementById('program');



            programSelect.innerHTML = '<option value="">-- Select Program --</option>';

            this.resetModalyear();

            this.resetModalSection();

            this.resetModalSubjectFaculty();



            if (yearId) {

                programSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                try {

                    await this.loadPrograms(yearId, 'program');

                } catch (error) {

                    programSelect.innerHTML = '<option value="">-- Select Program --</option>';

                }

            }

        });



        // Program change -> Load years

        document.getElementById('program').addEventListener('change', async (e) => {

            const programId = e.target.value;

            const yearSelect = document.getElementById('year');
            const academicYearId = document.getElementById('academic_year').value;



            this.resetModalyear();

            this.resetModalSection();

            this.resetModalSubjectFaculty();



            if (programId) {

                yearSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                try {

                    await this.loadyears(programId, 'year', academicYearId);

                } catch (error) {

                    yearSelect.innerHTML = '<option value="">-- Select Year --</option>';

                }

            }

        });



        // Year change -> Load Sections and Faculty Allocations

        document.getElementById('year').addEventListener('change', async (e) => {

            const yearId = e.target.value;

            const sectionSelect = document.getElementById('section');

            const allocationSelect = document.getElementById('subject_faculty_allocation');



            this.resetModalSection();

            this.resetModalSubjectFaculty();



            if (yearId) {

                sectionSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                allocationSelect.innerHTML = '<option value="" disabled>Loading...</option>';



                try {

                    await Promise.all([

                        this.loadSections(yearId, 'section'),

                        this.loadFacultyAllocations(yearId)

                    ]);

                } catch (error) {

                    sectionSelect.innerHTML = '<option value="">-- Select Section --</option>';

                    allocationSelect.innerHTML = '<option value="">-- Select Year First --</option>';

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
            } finally {
                allocationSelect.disabled = false;
            }

        });



        // Room type toggle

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



    resetProgramFilter() {

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

    },



    resetyearFilter() {

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

    },



    resetSectionFilter() {

        document.getElementById('sectionFilter').innerHTML = '<option value="">Section</option>';

    },



    resetModalyear() {

        document.getElementById('year').innerHTML = '<option value="">-- Select Year --</option>';

    },



    resetModalSection() {

        document.getElementById('section').innerHTML = '<option value="">-- Select Section --</option>';

    },



    resetModalSubjectFaculty() {

        document.getElementById('subject_faculty_allocation').innerHTML = '<option value="">-- Select Year First --</option>';

    },



    async loadAcademicYears() {
        try {
            const response = await Api.get('/academic/academic-years/');
            this.state.academicYears = response.results || response;

            const filterSelect = document.getElementById('academicYearFilter');
            const modalSelect = document.getElementById('academic_year');

            filterSelect.innerHTML = '<option value="">Academic Year</option>';
            modalSelect.innerHTML = '<option value="">-- Select Academic Year --</option>';

            if (!this.state.academicYears || this.state.academicYears.length === 0) {
                return;
            }

            this.state.academicYears.forEach(sem => {
                const option1 = document.createElement('option');
                option1.value = sem.id;
                option1.textContent = Utils.escapeHtml(sem.year);
                filterSelect.appendChild(option1);

                const option2 = document.createElement('option');
                option2.value = sem.id;
                option2.textContent = Utils.escapeHtml(sem.year);
                modalSelect.appendChild(option2);
            });

        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },



    async loadPrograms(academicYearId, targetId) {

        try {

            // Validate academicYearId
            if (!academicYearId || academicYearId === 'year' || isNaN(parseInt(academicYearId))) {
                console.error('Invalid academicYearId:', academicYearId);
                const select = document.getElementById(targetId);
                if (select) {
                    select.innerHTML = '<option value="">-- Select Academic Year First --</option>';
                }
                return;
            }

            console.log('Loading programs for academic_year:', academicYearId);
            const response = await Api.get(`/academic/programs/?academic_year=${academicYearId}`);

            this.state.programs = response.results || response;



            const select = document.getElementById(targetId);

            const isFilter = targetId.includes('Filter');



            select.innerHTML = isFilter ? '<option value="">Program</option>' : '<option value="">-- Select Program --</option>';



            const user = Api.getUser();

            const userDept = user?.employee_profile?.department;



            let programsToShow = this.state.programs;



            // If HOD, filter by their department

            if (Auth.hasRole('hod') && userDept) {

                programsToShow = this.state.programs.filter(p => p.department === userDept);

            }



            if (programsToShow.length === 0) {
                const option = document.createElement('option');
                option.value = '';
                option.disabled = true;
                option.textContent = 'No programs found for this academic year';
                select.appendChild(option);
            } else {
                programsToShow.forEach(prog => {
                    const option = document.createElement('option');
                    option.value = prog.id;
                    option.textContent = Utils.escapeHtml(prog.short_name || prog.name);
                    select.appendChild(option);
                });
            }

        } catch (error) {

            console.error('Failed to load programs:', error);

            const select = document.getElementById(targetId);

            if (select) {

                select.innerHTML = '<option value="">-- Error Loading --</option>';

            }

        }

    },



    async loadyears(programId, targetId, academicYearId = null) {

        try {

            const selectedAcademicYearId = academicYearId || this.state.academicYearFilter || document.getElementById('academic_year')?.value || '';
            let url = `/academic/course-years/?program=${programId}`;
            if (selectedAcademicYearId) {
                url += `&academic_year=${selectedAcademicYearId}`;
            }

            const response = await Api.get(url);

            this.state.years = response.results || response;



            const select = document.getElementById(targetId);

            const isFilter = targetId.includes('Filter');



            select.innerHTML = isFilter ? '<option value="">Year</option>' : '<option value="">-- Select Year --</option>';



            this.state.years.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = `Year ${(sem.year_number || sem.year_number)} - ${Utils.escapeHtml(sem.name || '')}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadSections(yearId, targetId) {

        try {

            const response = await Api.get(`/academic/sections/?course_year=${yearId}`);

            this.state.sections = response.results || response;



            const select = document.getElementById(targetId);

            const isFilter = targetId.includes('Filter');



            select.innerHTML = isFilter ? '<option value="">Section</option>' : '<option value="">-- Select Section --</option>';



            this.state.sections.forEach(sec => {

                const option = document.createElement('option');

                option.value = sec.id;

                option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load sections:', error);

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
            console.log('Faculty allocations loaded:', this.state.facultyAllocations.length, '(section:', sectionId + ')');

            const select = document.getElementById('subject_faculty_allocation');

            select.innerHTML = '<option value="">-- Select Subject & Faculty --</option>';

            if (this.state.facultyAllocations.length === 0) {
                const option = document.createElement('option');
                option.value = '';
                option.disabled = true;
                option.textContent = sectionId
                    ? 'No faculty allocations for this section'
                    : 'No faculty allocations found for this year';
                option.style.color = '#94A3B8';
                select.appendChild(option);
                return;
            }

            this.state.facultyAllocations.forEach(alloc => {

                const option = document.createElement('option');
                option.value = alloc.id;

                // Use correct field names from API: course_subject_code, course_subject_name, faculty_name
                const subjectCode = alloc.course_subject_code || '';
                const subjectName = alloc.course_subject_name || '';

                // Handle faculty name - try multiple possible field names
                let facultyName = 'No Faculty';
                if (alloc.faculty_name && alloc.faculty_name.trim()) {
                    facultyName = alloc.faculty_name.trim();
                } else if (alloc.faculty_first_name || alloc.faculty_last_name) {
                    const parts = [(alloc.faculty_first_name || ''), (alloc.faculty_last_name || '')];
                    facultyName = parts.join(' ').trim();
                }

                // When no section is selected yet, allocations across
                // sections are listed - suffix the section name so the
                // same faculty+subject is clearly distinguishable
                const base = `${Utils.escapeHtml(subjectCode)} - ${Utils.escapeHtml(subjectName)} (${Utils.escapeHtml(facultyName)})`;
                option.textContent = sectionId
                    ? base
                    : `${base} - ${Utils.escapeHtml(alloc.section_name || 'Section ' + alloc.section)}`;

                select.appendChild(option);
            });

        } catch (error) {

            console.error('Failed to load faculty allocations:', error);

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

                option.textContent = `${Utils.escapeHtml(lab.name || lab.lab_code)} - ${Utils.escapeHtml(lab.building || '')} (Cap: ${lab.capacity || '-'})`;

                labSelect.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load rooms/labs:', error);

        }

    },



    formatTime(timeStr) {

        // Format "HH:MM:SS" to "HH:MM"

        if (!timeStr) return '';

        return timeStr.substring(0, 5);

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;

            if (this.state.programFilter) params.program = this.state.programFilter;

            if (this.state.yearFilter) params.course_year = this.state.yearFilter;

            if (this.state.sectionFilter) params.section = this.state.sectionFilter;

            if (this.state.dayFilter) params.day = this.state.dayFilter;

            if (this.state.statusFilter !== '') params.is_published = this.state.statusFilter === 'published' ? 'true' : 'false';



            const response = await Api.get('/timetable/timetable-entries/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'TimetableList.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load timetable entries. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No timetable entries found</td></tr>';

            return;

        }



        const canEdit = Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal');



        const dayLabels = {

            monday: 'Mon',

            tuesday: 'Tue',

            wednesday: 'Wed',

            thursday: 'Thu',

            friday: 'Fri',

            saturday: 'Sat'

        };



        tbody.innerHTML = data.map(item => {
            const roomName = item.classroom_info?.room_number || item.laboratory_info?.lab_code || '-';
            const timeSlot = item.time_slot_info ? `${this.formatTime(item.time_slot_info.start_time)} - ${this.formatTime(item.time_slot_info.end_time)}` : '-';

            return `
            <tr>

                <td>${dayLabels[item.day] || Utils.escapeHtml(item.day)}</td>

                <td>${timeSlot}</td>

                <td>

                    <span class="badge badge-info">${Utils.escapeHtml(item.subject_code || '-')}</span>

                    <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(item.subject_name || '-')}</div>

                </td>

                <td>${Utils.escapeHtml(item.faculty_name || '-')}</td>

                <td>Section ${Utils.escapeHtml(item.section_name || '-')}</td>

                <td>${roomName}</td>

                <td>${Utils.getStatusBadge(item.is_published ? 'published' : 'draft')}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="TimetableList.openModal('${item.id}')" ${!canEdit ? 'disabled' : ''}>

                        <i class="fas fa-edit"></i>

                    </button>

                    <button class="btn btn-sm btn-danger" onclick="TimetableList.handleDelete('${item.id}')" ${!canEdit ? 'disabled' : ''}>

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>
            `;
        }).join('');

    },



    formatTimeSlot(startTime, endTime) {

        if (!startTime || !endTime) return '-';

        return `${this.formatTime(startTime)} - ${this.formatTime(endTime)}`;

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    resetFilters() {

        document.getElementById('academicYearFilter').value = '';

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

        document.getElementById('sectionFilter').innerHTML = '<option value="">Section</option>';

        document.getElementById('dayFilter').value = '';

        document.getElementById('statusFilter').value = '';



        this.state.academicYearFilter = '';

        this.state.programFilter = '';

        this.state.yearFilter = '';

        this.state.sectionFilter = '';

        this.state.dayFilter = '';

        this.state.statusFilter = '';

        this.state.page = 1;



        this.loadData();

    },



    async openModal(id = null) {

        if (!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const title = document.getElementById('modal-title');



        // Reset all dynamic selects

        this.resetModalyear();

        this.resetModalSection();

        this.resetModalSubjectFaculty();



        if (id) {

            try {

                const data = await Api.get(`/timetable/timetable-entries/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Timetable Entry';



                // Load dependent data for edit

                await this.loadDependentDataForEdit(data);



                // Populate form fields

                document.getElementById('academic_year').value = data.academic_year || '';

                document.getElementById('program').value = data.program || '';

                document.getElementById('year').value = data.course_year || '';

                document.getElementById('section').value = data.section || '';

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

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Timetable Entry';

            document.getElementById('modalForm').reset();

            document.getElementById('classroomGroup').style.display = 'block';

            document.getElementById('laboratoryGroup').style.display = 'none';

            // Populate initial dropdowns for new entry
            await this.populateInitialModalDropdowns();

        }



        modal.classList.add('active');

    },



    async loadDependentDataForEdit(data) {

        // Load programs for academic year

        if (data.academic_year) {

            try {

                await this.loadPrograms(data.academic_year, 'program');

            } catch (error) {

                console.error('Failed to load programs:', error);

            }

        }



        // Load years for program

        if (data.program) {

            try {

                await this.loadyears(data.program, 'year');

            } catch (error) {

                console.error('Failed to load years:', error);

            }

        }



        // Load sections and faculty allocations for year

        if (data.course_year) {

            try {

                await this.loadSections(data.course_year, 'section');

                // Scope the allocations to the entry's section so the
                // dropdown shows only that section's faculty/subjects
                await this.loadFacultyAllocations(data.course_year, data.section || null);

            } catch (error) {

                console.error('Failed to load sections/allocations:', error);

            }

        }

    },



    closeModal() {

        document.getElementById('modal').classList.remove('active');

        document.getElementById('modalForm').reset();

        this.state.editingId = null;

        this.clearErrors();

    },



    async populateInitialModalDropdowns() {

        try {

            // Populate Academic Years

            const academicYearSelect = document.getElementById('academic_year');

            academicYearSelect.innerHTML = '<option value="">-- Select Academic Year --</option>';

            this.state.academicYears.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = Utils.escapeHtml(sem.year);

                academicYearSelect.appendChild(option);

            });



            // Populate Time Slots

            const timeSlotSelect = document.getElementById('time_slot');

            timeSlotSelect.innerHTML = '<option value="">-- Select Time Slot --</option>';

            this.state.timeSlots.forEach(slot => {

                const option = document.createElement('option');

                option.value = slot.id;

                const startTime = this.formatTime(slot.start_time);

                const endTime = this.formatTime(slot.end_time);

                option.textContent = `${startTime} - ${endTime}`;

                timeSlotSelect.appendChild(option);

            });



            // Populate Classrooms

            const classroomSelect = document.getElementById('classroom');

            classroomSelect.innerHTML = '<option value="">-- Select Classroom --</option>';

            this.state.classrooms.forEach(room => {

                const option = document.createElement('option');

                option.value = room.id;

                option.textContent = `${Utils.escapeHtml(room.room_number)} - ${Utils.escapeHtml(room.building || '')} (Cap: ${room.capacity || '-'})`;

                classroomSelect.appendChild(option);

            });



            // Populate Laboratories

            const labSelect = document.getElementById('laboratory');

            labSelect.innerHTML = '<option value="">-- Select Laboratory --</option>';

            this.state.laboratories.forEach(lab => {

                const option = document.createElement('option');

                option.value = lab.id;

                option.textContent = `${Utils.escapeHtml(lab.lab_name)} - ${Utils.escapeHtml(lab.building || '')} (Cap: ${lab.capacity || '-'})`;

                labSelect.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to populate initial dropdowns:', error);

        }

    },



    clearErrors() {

        document.querySelectorAll('.form-group').forEach(group => group.classList.remove('has-error'));

        document.querySelectorAll('.error-text').forEach(span => span.textContent = '');

        document.getElementById('modalAlert').style.display = 'none';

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

        const alertBox = document.getElementById('modalAlert');

        if (alertBox && errors) {

            alertBox.innerHTML = errors.join('<br>');

            alertBox.style.display = 'block';

        }

    },



    async handleSubmit(e) {

        e.preventDefault();



        this.clearErrors();



        const roomType = document.getElementById('room_type').value;

        const classroom = roomType === 'lecture' ? document.getElementById('classroom').value : null;

        const laboratory = roomType === 'lab' ? document.getElementById('laboratory').value : null;

        const formData = {
            // Note: faculty_subject_allocation will be converted to faculty and course_subject by the serializer
            faculty_subject_allocation: document.getElementById('subject_faculty_allocation').value ? parseInt(document.getElementById('subject_faculty_allocation').value) : null,
            academic_year: document.getElementById('academic_year').value ? parseInt(document.getElementById('academic_year').value) : null,
            course_year: document.getElementById('year').value ? parseInt(document.getElementById('year').value) : null,
            section: document.getElementById('section').value ? parseInt(document.getElementById('section').value) : null,
            day: document.getElementById('day').value || null,
            time_slot: document.getElementById('time_slot').value ? parseInt(document.getElementById('time_slot').value) : null,
            classroom: classroom ? parseInt(classroom) : null,
            laboratory: laboratory ? parseInt(laboratory) : null,
            is_published: document.getElementById('is_published').checked
        };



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

            const btn = document.getElementById('saveBtn');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/timetable/timetable-entries/${this.state.editingId}/`, formData);

                Utils.showToast('Timetable entry updated successfully', 'success');

            } else {

                await Api.post('/timetable/timetable-entries/', formData);

                Utils.showToast('Timetable entry created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {
            console.error('Failed to save timetable entry:', error);
            console.error('Error response data:', error.data);
            console.error('Error status:', error.status);
            console.error('Full error object:', JSON.stringify(error, null, 2));

            // Show the actual error message
            let errorMsg = 'Failed to save timetable entry';
            let errorDetails = [];

            if (error.data) {
                // Collect all error messages
                Object.keys(error.data).forEach(field => {
                    if (field === 'non_field_errors' || field === 'detail' || field === '__all__') {
                        const errors = Array.isArray(error.data[field]) ? error.data[field] : [error.data[field]];
                        errors.forEach(err => {
                            // Handle nested error objects that might be stringified
                            if (typeof err === 'string' && err.startsWith('{')) {
                                try {
                                    const parsedErr = JSON.parse(err.replace(/'/g, '"'));
                                    if (parsedErr['__all__']) {
                                        errorDetails.push(...parsedErr['__all__']);
                                    } else {
                                        errorDetails.push(err);
                                    }
                                } catch {
                                    errorDetails.push(err);
                                }
                            } else {
                                errorDetails.push(err);
                            }
                        });
                    } else if (Array.isArray(error.data[field])) {
                        errorDetails.push(`${field}: ${error.data[field][0]}`);
                        this.showError(field, error.data[field][0]);
                    } else {
                        errorDetails.push(`${field}: ${error.data[field]}`);
                    }
                });

                if (errorDetails.length > 0) {
                    errorMsg = errorDetails.join('; ');
                }
            } else if (error.message) {
                errorMsg = error.message;
            }

            console.error('Final error message:', errorMsg);
            Utils.showToast(errorMsg, 'danger');

            // Show non-field errors in modal
            const allErrors = error.data?.non_field_errors || error.data?.['__all__'] || error.data?.detail;
            if (allErrors) {
                this.showNonFieldErrors(Array.isArray(allErrors) ? allErrors : [allErrors]);
            }
        } finally {

            const btn = document.getElementById('saveBtn');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = false;

            btnText.textContent = 'Save';

        }

    },



    async handleDelete(id) {

        if (!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }



        const confirmed = await Utils.confirm('Are you sure you want to delete this timetable entry?');

        if (!confirmed) return;



        try {

            await Api.delete(`/timetable/timetable-entries/${id}/`);

            Utils.showToast('Timetable entry deleted successfully', 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast('Failed to delete entry. ' + (error.data?.detail || ''), 'danger');

        }

    },



    async publishAllForSection() {

        if (!this.state.sectionFilter) {

            Utils.showToast('Please select a section first', 'warning');

            return;

        }



        const confirmed = await Utils.confirm('Publish all draft timetable entries for this section?');

        if (!confirmed) return;



        try {

            // Fetch all draft entries for the current section

            const params = {

                section: this.state.sectionFilter,

                is_published: 'false'

            };



            const response = await Api.get('/timetable/timetable-entries/', params);

            const draftEntries = response.results || [];



            if (draftEntries.length === 0) {

                Utils.showToast('No draft entries found for this section', 'info');

                return;

            }



            // Collect IDs

            const ids = draftEntries.map(entry => entry.id);



            // Publish them

            await Api.post('/timetable/timetable-entries/publish/', { ids });



            Utils.showToast(`Published ${ids.length} timetable entries successfully`, 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast('Failed to publish entries. ' + (error.data?.detail || ''), 'danger');

        }

    },



    async sendTimetableWhatsApp() {

        if (!this.state.sectionFilter) {

            Utils.showToast('Please select a section first', 'warning');

            return;

        }

        const btn = document.getElementById('sendTimetableWhatsAppBtn');
        const original = btn ? btn.innerHTML : '';
        if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...'; }

        try {

            const res = await Api.post('/timetable/timetable/notify-section/', {
                section_id: parseInt(this.state.sectionFilter)
            });

            const sent = res?.whatsapp?.sent || 0;
            const students = res?.students || 0;
            let msg = `Timetable WhatsApp sent to ${sent} of ${students} student(s).`;
            if (res?.attachment) msg += ' Source image/PDF attached.';
            Utils.showToast(msg, sent ? 'success' : 'warning');

        } catch (error) {

            Utils.showToast('Failed to send timetable WhatsApp. ' + (error.data?.error || error.data?.detail || ''), 'danger');

        } finally {

            if (btn) { btn.disabled = false; btn.innerHTML = original; }

        }

    },



    showAddTimeSlotModal() {
        console.log('showAddTimeSlotModal called');
        const modal = document.getElementById('timeSlotModal');
        console.log('Modal element:', modal);
        if (modal) {
            modal.classList.add('active');
            const form = document.getElementById('timeSlotForm');
            if (form) {
                form.reset();
            }
        } else {
            console.error('timeSlotModal element not found');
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

