const ExamSchedule = {

    state: {

        page: 1,

        academicYearFilter: '',

        examTypeFilter: '',

        programFilter: '',

        yearFilter: '',

        subjectFilter: '',

        statusFilter: '',

        editingId: null,

        academicYears: [],

        examTypes: [],

        programs: [],

        years: [],

        subjects: [],

        sections: [],

        classrooms: [],

        courseYears: [],

        currentScheduleId: null,

        currentStatus: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Show Create button for Super Admin, HOD, Admin Staff
        const createBtn = document.getElementById('createBtn');
        if (Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal') && createBtn) {
            createBtn.style.display = 'inline-flex';
        }



        // Show New Exam Type button for Super Admin and Principal
        const createExamTypeBtn = document.getElementById('createExamTypeBtn');
        if (Auth.hasAnyRole('super_admin', 'principal') && createExamTypeBtn) {
            createExamTypeBtn.style.display = 'inline-flex';
        }



        // Trim filters to what each role actually needs:
        // faculty/student lists are already scoped server-side, so the
        // AY/Program/Year/Subject cascade is unnecessary for them
        if (Auth.hasRole('faculty')) {
            ['academicYearFilter', 'programFilter', 'yearFilter', 'subjectFilter'].forEach(id => {
                const el = document.getElementById(id);
                if (el) el.style.display = 'none';
            });
        } else if (Auth.hasRole('student')) {
            ['academicYearFilter', 'examTypeFilter', 'programFilter', 'yearFilter', 'subjectFilter'].forEach(id => {
                const el = document.getElementById(id);
                if (el) el.style.display = 'none';
            });
        }



        this.bindEvents();

        this.loadDependencies();

    },



    bindEvents() {

        document.getElementById('createBtn').addEventListener('click', () => this.openModal());



        // Filter events

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {

            this.state.academicYearFilter = e.target.value;

            this.state.programFilter = '';

            this.state.yearFilter = '';

            this.state.subjectFilter = '';

            this.state.page = 1;



            this.resetProgramFilter();

            this.resetYearFilter();

            this.resetSubjectFilter();



            if (e.target.value) {

                this.loadPrograms(e.target.value, 'programFilter');

            }



            this.loadData();

        });



        document.getElementById('examTypeFilter').addEventListener('change', (e) => {

            this.state.examTypeFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.programFilter = e.target.value;

            this.state.yearFilter = '';

            this.state.subjectFilter = '';

            this.state.page = 1;



            this.resetYearFilter();

            this.resetSubjectFilter();



            if (e.target.value) {

                this.loadYears(e.target.value, 'yearFilter');

            }



            this.loadData();

        });



        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.yearFilter = e.target.value;

            this.state.subjectFilter = '';

            this.state.page = 1;



            this.resetSubjectFilter();



            if (e.target.value) {

                this.loadSubjects(e.target.value, 'subjectFilter');

            }



            this.loadData();

        });



        document.getElementById('subjectFilter').addEventListener('change', (e) => {

            this.state.subjectFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('statusFilter').addEventListener('change', (e) => {

            this.state.statusFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());



        // Modal events

        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('modal').addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });

        document.getElementById('saveBtn').addEventListener('click', (e) => this.handleSubmit(e));



        // View Modal events
        document.getElementById('viewModalClose').addEventListener('click', () => this.closeViewModal());
        document.getElementById('viewModalCancel').addEventListener('click', () => this.closeViewModal());
        document.getElementById('viewModal').addEventListener('click', (e) => {
            if (e.target.id === 'viewModal') this.closeViewModal();
        });

        // Status change events
        const updateStatusBtn = document.getElementById('updateStatusBtn');
        console.log('[bindEvents] updateStatusBtn element:', updateStatusBtn);
        if (updateStatusBtn) {
            updateStatusBtn.addEventListener('click', () => this.updateStatus());
            console.log('[bindEvents] Added click event listener to updateStatusBtn');
        }

        const resendWhatsAppBtn = document.getElementById('resendWhatsAppBtn');
        if (resendWhatsAppBtn) {
            resendWhatsAppBtn.addEventListener('click', () => this.resendExamWhatsApp());
        }

        // Pre-fill status dropdown when changed
        const statusChangeSelect = document.getElementById('statusChangeSelect');
        console.log('[bindEvents] statusChangeSelect element:', statusChangeSelect);
        if (statusChangeSelect) {
            statusChangeSelect.addEventListener('change', (e) => {
                const updateStatusBtn = document.getElementById('updateStatusBtn');
                if (updateStatusBtn) {
                    updateStatusBtn.disabled = !e.target.value;
                }
            });
            console.log('[bindEvents] Added change event listener to statusChangeSelect');
        }


        // Exam Type Modal events
        const createExamTypeBtn = document.getElementById('createExamTypeBtn');
        if (createExamTypeBtn) {
            createExamTypeBtn.addEventListener('click', () => this.openExamTypeModal());
        }
        const examTypeModalClose = document.getElementById('examTypeModalClose');
        if (examTypeModalClose) {
            examTypeModalClose.addEventListener('click', () => this.closeExamTypeModal());
        }
        const examTypeCancelBtn = document.getElementById('examTypeCancelBtn');
        if (examTypeCancelBtn) {
            examTypeCancelBtn.addEventListener('click', () => this.closeExamTypeModal());
        }
        const examTypeModal = document.getElementById('examTypeModal');
        if (examTypeModal) {
            examTypeModal.addEventListener('click', (e) => {
                if (e.target.id === 'examTypeModal') this.closeExamTypeModal();
            });
        }
        const examTypeSaveBtn = document.getElementById('examTypeSaveBtn');
        if (examTypeSaveBtn) {
            examTypeSaveBtn.addEventListener('click', (e) => this.handleExamTypeSubmit(e));
        }


        // Modal dropdown events

        this.setupModalDropdowns();

    },



    setupModalDropdowns() {

        // Academic Year change

        document.getElementById('academic_year').addEventListener('change', (e) => {

            const yearId = e.target.value;

            const programSelect = document.getElementById('program');



            programSelect.innerHTML = '<option value="">-- Select --</option>';

            programSelect.disabled = !yearId;

            this.resetYearFilter();

            this.resetModalSubject();

            this.resetModalSection();



            if (yearId) {

                this.loadPrograms(yearId, 'program');

            }

        });



        // Program change

        document.getElementById('program').addEventListener('change', (e) => {

            const programId = e.target.value;

            this.resetModalYear();

            this.resetModalSubject();

            this.resetModalSection();



            if (programId) {

                this.loadYears(programId, 'year');

            }

        });



        // Year change

        document.getElementById('year').addEventListener('change', async (e) => {

            const yearId = e.target.value;

            this.resetModalSubject();

            this.resetModalSection();



            if (yearId) {

                await Promise.all([

                    this.loadSubjects(yearId, 'course_subject'),

                    this.loadSections(yearId)

                ]);

            }

        });

        // Exam duration change - auto-calculate end time
        document.getElementById('exam_duration_minutes').addEventListener('input', (e) => {
            const duration = parseInt(e.target.value);
            this.state.selectedExamDuration = Number.isFinite(duration) && duration > 0 ? duration : null;
            const durationHint = document.getElementById('durationHint');
            if (durationHint) {
                durationHint.innerHTML = this.state.selectedExamDuration
                    ? `Duration: <strong>${this.state.selectedExamDuration} minutes</strong>`
                    : '';
            }
            const startTimeInput = document.getElementById('start_time');
            if (startTimeInput.value && this.state.selectedExamDuration) {
                this.calculateEndTime(startTimeInput.value);
            }
        });

        // Start Time change - auto-calculate end time

        document.getElementById('start_time').addEventListener('change', (e) => {

            const startTime = e.target.value;

            if (startTime && this.state.selectedExamDuration) {

                this.calculateEndTime(startTime);

            }

        });

    },



    calculateEndTime(startTime) {

        if (!startTime || !this.state.selectedExamDuration) return;



        const [hours, minutes] = startTime.split(':').map(Number);

        const startDate = new Date();

        startDate.setHours(hours, minutes, 0, 0);



        // Add duration in minutes

        startDate.setMinutes(startDate.getMinutes() + this.state.selectedExamDuration);



        const endHours = String(startDate.getHours()).padStart(2, '0');

        const endMinutes = String(startDate.getMinutes()).padStart(2, '0');

        const endTime = `${endHours}:${endMinutes}`;



        const endTimeInput = document.getElementById('end_time');

        if (endTimeInput) {

            endTimeInput.value = endTime;

        }

    },
    
    resetProgramFilter() {

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

    },



    resetYearFilter() {

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

    },



    resetSubjectFilter() {

        document.getElementById('subjectFilter').innerHTML = '<option value="">All Subjects</option>';

    },



    resetModalYear() {

        document.getElementById('year').innerHTML = '<option value="">-- Select Program First --</option>';

        document.getElementById('year').disabled = true;

    },



    resetModalSubject() {

        document.getElementById('course_subject').innerHTML = '<option value="">-- Select Year First --</option>';

        document.getElementById('course_subject').disabled = true;

    },



    resetModalSection() {

        document.getElementById('section').innerHTML = '<option value="">-- Select Year First --</option>';

        document.getElementById('section').disabled = true;

    },



    async loadDependencies() {

        try {

            const [yearResp, typeResp, roomResp] = await Promise.all([

                Api.get('/academic/academic-years/'),

                Api.get('/examination/exam-types/'),

                Api.get('/timetable/classrooms/')

            ]);



            this.state.academicYears = yearResp.results || yearResp;

            this.state.examTypes = typeResp.results || typeResp;

            this.state.classrooms = roomResp.results || roomResp;



            // Populate filter academic years

            const filterSelect = document.getElementById('academicYearFilter');

            filterSelect.innerHTML = '<option value="">Academic Year</option>';

            this.state.academicYears.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = Utils.escapeHtml(sem.year);

                filterSelect.appendChild(option);

            });



            // Populate exam types

            const typeSelect = document.getElementById('examTypeFilter');

            typeSelect.innerHTML = '<option value="">All Exam Types</option>';

            this.state.examTypes.forEach(type => {

                const option = document.createElement('option');

                option.value = type.id;

                option.textContent = Utils.escapeHtml(type.name);

                typeSelect.appendChild(option);

            });



            // Populate modal academic years

            const modalYearSelect = document.getElementById('academic_year');

            modalYearSelect.innerHTML = '<option value="">-- Select --</option>';

            this.state.academicYears.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = Utils.escapeHtml(sem.year);

                modalYearSelect.appendChild(option);

            });



            // Populate modal exam types

            const modalTypeSelect = document.getElementById('exam_type');

            modalTypeSelect.innerHTML = '<option value="">-- Select --</option>';

            this.state.examTypes.forEach(type => {

                const option = document.createElement('option');

                option.value = type.id;

                option.textContent = Utils.escapeHtml(type.name);

                modalTypeSelect.appendChild(option);

            });



            // Populate classrooms

            const roomSelect = document.getElementById('classroom');

            roomSelect.innerHTML = '<option value="">-- Select --</option>';

            this.state.classrooms.forEach(room => {

                const option = document.createElement('option');

                option.value = room.id;

                option.textContent = `${Utils.escapeHtml(room.room_number)} - ${Utils.escapeHtml(room.building || '')}`;

                roomSelect.appendChild(option);

            });



            // Auto-select current academic year

            const currentYear = this.state.academicYears.find(y => y.is_current);

            if (currentYear) {

                filterSelect.value = currentYear.id;

                this.state.academicYearFilter = currentYear.id;

                this.loadPrograms(currentYear.id, 'programFilter');

            }

        } catch (error) {

            console.error('Failed to load dependencies:', error);

        }



        this.loadData();

    },



    async loadPrograms(academicYearId, targetId) {

        try {

            // Load all active programs (Program model doesn't have direct academic_year relationship)
            // Filter by department will happen client-side for HOD users
            const response = await Api.get('/academic/programs/?is_active=true');

            this.state.programs = response.results || response;



            const select = document.getElementById(targetId);

            const isFilter = targetId.includes('Filter');



            select.innerHTML = isFilter ? '<option value="">Program</option>' : '<option value="">-- Select --</option>';

            select.disabled = false;



            const user = Api.getUser();

            const userDept = user?.employee_profile?.department;



            let programsToShow = this.state.programs;



            if (Auth.hasRole('hod') && userDept) {

                programsToShow = this.state.programs.filter(p => p.department === userDept || p.department === userDept.id);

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



    async loadYears(programId, targetId) {

        try {

            const response = await Api.get(`/academic/course-years/?program=${programId}`);

            this.state.years = response.results || response;



            const select = document.getElementById(targetId);

            const isFilter = targetId.includes('Filter');



            select.innerHTML = isFilter ? '<option value="">Year</option>' : '<option value="">-- Select --</option>';

            select.disabled = false;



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



    async loadSubjects(semesterId, targetId) {

        try {

            const response = await                 Api.get(`/academic/course-subjects/?course_year=${semesterId}`);

            this.state.subjects = response.results || response;



            const select = document.getElementById(targetId);

            const isFilter = targetId.includes('Filter');



            select.innerHTML = isFilter ? '<option value="">All Subjects</option>' : '<option value="">-- Select --</option>';

            select.disabled = false;



            this.state.subjects.forEach(subj => {

                const option = document.createElement('option');

                option.value = subj.id;

                option.textContent = `${Utils.escapeHtml(subj.subject_code)} - ${Utils.escapeHtml(subj.subject_name)}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load subjects:', error);

        }

    },



    async loadSections(semesterId) {

        try {

            const response = await                 Api.get(`/academic/sections/?course_year=${semesterId}`);

            this.state.sections = response.results || response;



            const select = document.getElementById('section');

            select.innerHTML = '<option value="">-- Select --</option>';

            select.disabled = false;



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



    async loadData() {

        const tbody = document.getElementById('tableBody');

        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">Loading...</td></tr>';



        try {

            const params = { page: this.state.page };

            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;

            if (this.state.examTypeFilter) params.exam_type = this.state.examTypeFilter;

            if (this.state.programFilter) params.program = this.state.programFilter;

            if (this.state.yearFilter) params.course_year = this.state.yearFilter;

            if (this.state.subjectFilter) params.course_subject = this.state.subjectFilter;

            if (this.state.statusFilter) params.status = this.state.statusFilter;



            const response = await Api.get('/examination/exam-schedules/', params);

            this.renderTable(response.results || []);



            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'ExamSchedule.goTo');

        } catch (error) {

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load exam schedules</td></tr>';

            console.error('Failed to load data:', error);

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('tableBody');



        if (data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No exam schedules found</td></tr>';

            return;

        }



        const canEdit = Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal');
        const canDelete = Auth.hasAnyRole('super_admin');
        // Faculty can enter marks for subjects they're assigned to teach
        const canEnterMarksAny = Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal', 'faculty');



        tbody.innerHTML = data.map(item => {

            // Allow marks entry for scheduled, in_progress, and completed exams
            // Admins can enter marks for any exam; faculty only for their assigned subjects
            const canEnterMarks = (item.status === 'scheduled' || item.status === 'in_progress' || item.status === 'completed') && canEnterMarksAny;

            const canGenerateTickets = (item.status === 'scheduled' || item.status === 'in_progress') && canEdit;

            const canEditItem = canEdit && (item.status === 'scheduled' || item.status === 'in_progress');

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

                    <td>${Utils.escapeHtml(item.classroom_number || '-')}</td>

                    <td>${Utils.getStatusBadge(item.status || 'scheduled')}</td>

                    <td class="actions-cell">
                        <div class="action-buttons">
                            <button class="btn btn-sm btn-secondary" onclick="ExamSchedule.viewSchedule('${item.id}')" title="View">
                                <i class="fas fa-eye"></i>
                            </button>
                            <button class="btn btn-sm btn-warning" onclick="ExamSchedule.editSchedule('${item.id}')" ${!canEditItem ? 'disabled' : ''} title="Update">
                                <i class="fas fa-edit"></i>
                            </button>
                            <button class="btn btn-sm btn-danger" onclick="ExamSchedule.deleteSchedule('${item.id}')" ${!canDelete ? 'disabled' : ''} title="Delete">
                                <i class="fas fa-trash"></i>
                            </button>
                            <button class="btn btn-sm btn-info" onclick="ExamSchedule.enterMarks('${item.id}')" ${!canEnterMarks ? 'disabled' : ''} title="Enter Marks">
                                <i class="fas fa-edit"></i>
                            </button>
                            <button class="btn btn-sm btn-primary" onclick="ExamSchedule.generateHallTickets('${item.id}')" ${!canGenerateTickets ? 'disabled' : ''} title="Hall Tickets">
                                <i class="fas fa-ticket-alt"></i>
                            </button>
                        </div>
                    </td>

                </tr>

            `;

        }).join('');

    },



    getExamTypeBadge(name) {

        if (!name) return '-';

        const typeMap = {

            'internal': 'exam-type-internal',

            'external': 'exam-type-external',

            'practical': 'exam-type-practical',

            'viva': 'exam-type-viva',

            'assignment': 'exam-type-assignment'

        };

        const lowerName = name.toLowerCase();

        const cssClass = typeMap[lowerName] || '';

        return `<span class="badge ${cssClass}">${Utils.escapeHtml(name)}</span>`;

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    resetFilters() {

        document.getElementById('academicYearFilter').value = '';

        document.getElementById('examTypeFilter').value = '';

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

        document.getElementById('subjectFilter').innerHTML = '<option value="">All Subjects</option>';

        document.getElementById('statusFilter').value = '';



        this.state.academicYearFilter = '';

        this.state.examTypeFilter = '';

        this.state.programFilter = '';

        this.state.yearFilter = '';

        this.state.subjectFilter = '';

        this.state.statusFilter = '';

        this.state.page = 1;



        this.loadData();

    },



    openModal(id = null) {

        if (!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const title = document.getElementById('modalTitle');



        // Reset dropdowns

        this.resetYearFilter();

        this.resetModalSubject();

        this.resetModalSection();

        // Clear duration hint
        this.state.selectedExamDuration = null;
        const durationHint = document.getElementById('durationHint');
        if (durationHint) {
            durationHint.innerHTML = '';
        }
        this.state.selectedExamDuration = null;

        if (id) {

            // Edit mode - load existing data
            this.state.editingId = id;
            title.textContent = 'Edit Exam Schedule';
            this.loadScheduleData(id);
        } else {

            // Create mode

            this.state.editingId = null;

            if(title){title.textContent = 'Create Exam Schedule';}

            document.getElementById('modalForm').reset();
            this.state.selectedExamDuration = parseInt(document.getElementById('exam_duration_minutes').value) || 180;
            if (durationHint) {
                durationHint.innerHTML = `Duration: <strong>${this.state.selectedExamDuration} minutes</strong>`;
            }

            // Set exam date min to today
            const today = new Date().toISOString().split('T')[0];
            const examDateInput = document.getElementById('exam_date');
            if (examDateInput) {
                examDateInput.min = today;
            }

        }



        modal.classList.add('active');

    },



    closeModal() {

        document.getElementById('modal').classList.remove('active');

        document.getElementById('modalForm').reset();

        this.state.editingId = null;

        this.clearErrors();

    },



    openViewModal() {
        const modal = document.getElementById('viewModal');
        modal.classList.add('active');
    },



    closeViewModal() {
        document.getElementById('viewModal').classList.remove('active');
    },



    async viewSchedule(id) {
        console.log('viewSchedule called with id:', id);
        try {
            const response = await Api.get(`/examination/exam-schedules/${id}/`);
            const data = response;
            console.log('Schedule data received:', data);

            const content = document.getElementById('viewContent');

            content.innerHTML = `
                <div class="detail-view">
                    <div class="detail-row">
                        <span class="detail-label">Exam Type:</span>
                        <span class="detail-value">
                            <span class="badge badge-info">${Utils.escapeHtml(data.exam_type_details?.code || '-')}</span>
                            ${Utils.escapeHtml(data.exam_type_details?.name || '')}
                        </span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Academic Year:</span>
                        <span class="detail-value">${Utils.escapeHtml(data.academic_year_details?.year || '-')}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Program:</span>
                        <span class="detail-value">${Utils.escapeHtml(data.course_year_details?.program?.name || '-')}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Year:</span>
                        <span class="detail-value">Year ${data.course_year_details?.year_number || '-'}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Subject:</span>
                        <span class="detail-value">
                            <span class="badge badge-secondary">${Utils.escapeHtml(data.subject_code || '-')}</span>
                            ${Utils.escapeHtml(data.subject_name || '-')}
                        </span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Section:</span>
                        <span class="detail-value">Section ${Utils.escapeHtml(data.section_name || '-')}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Exam Date:</span>
                        <span class="detail-value">${data.exam_date ? Utils.formatDate(data.exam_date) : '-'}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Time:</span>
                        <span class="detail-value">${data.start_time || '-'} - ${data.end_time || '-'}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Classroom:</span>
                        <span class="detail-value">${Utils.escapeHtml(data.classroom_number || '-')}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Status:</span>
                        <span class="detail-value" id="currentStatusDisplay">${Utils.getStatusBadge(data.status || 'scheduled')}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Max Marks:</span>
                        <span class="detail-value">${data.max_marks ?? '-'}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Pass Marks:</span>
                        <span class="detail-value">${data.pass_marks ?? '-'}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Duration (minutes):</span>
                        <span class="detail-value">${data.exam_duration_minutes ?? '-'}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Created By:</span>
                        <span class="detail-value">${Utils.escapeHtml(data.created_by_details?.full_name || '-')}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Created At:</span>
                        <span class="detail-value">${data.created_at ? Utils.formatDateTime(data.created_at) : '-'}</span>
                    </div>
                </div>
            `;

            // Store current schedule ID and status for status update
            this.state.currentScheduleId = id;
            this.state.currentStatus = data.status || 'scheduled';
            this.state.currentSchedule = data;

            // Show status change section for Super Admin, Admin Staff, Principal and HOD
            const statusChangeSection = document.getElementById('statusChangeSection');
            const updateStatusBtn = document.getElementById('updateStatusBtn');
            const statusChangeSelect = document.getElementById('statusChangeSelect');

            console.log('[viewSchedule] Auth.hasRole("super_admin"):', Auth.hasRole('super_admin'));
            console.log('[viewSchedule] Auth.hasRole("admin_staff"):', Auth.hasRole('admin_staff'));
            console.log('[viewSchedule] Auth.hasRole("principal"):', Auth.hasRole('principal'));
            console.log('[viewSchedule] Auth.hasRole("hod"):', Auth.hasRole('hod'));
            console.log('[viewSchedule] statusChangeSection:', statusChangeSection);
            console.log('[viewSchedule] updateStatusBtn:', updateStatusBtn);
            console.log('[viewSchedule] statusChangeSelect:', statusChangeSelect);
            console.log('[viewSchedule] User role:', Auth.getRole());
            console.log('[viewSchedule] User object:', Api.getUser());

            // Allow Super Admin, Admin Staff, Principal, HOD and Faculty to change status
            // Also check using hasAnyRole for more flexible matching
            const userRole = Auth.getRole();
            console.log('[viewSchedule] Current user role:', userRole);
            console.log('[viewSchedule] User object:', Api.getUser());
            const canChangeStatus = Auth.hasAnyRole('super_admin', 'admin_staff', 'principal', 'hod', 'faculty');
            console.log('[viewSchedule] canChangeStatus (hasAnyRole):', canChangeStatus);

            if (canChangeStatus && statusChangeSection && updateStatusBtn && statusChangeSelect) {
                console.log('[viewSchedule] Showing status change section');
                statusChangeSection.style.display = 'block';
                updateStatusBtn.style.display = 'inline-flex';
                updateStatusBtn.disabled = true;
                statusChangeSelect.value = ''; // Reset selection
                const resendBtn = document.getElementById('resendWhatsAppBtn');
                if (resendBtn) resendBtn.style.display = 'inline-flex';
            } else if (statusChangeSection && updateStatusBtn) {
                console.log('[viewSchedule] Hiding status change section - canChangeStatus:', canChangeStatus);
                statusChangeSection.style.display = 'none';
                updateStatusBtn.style.display = 'none';
                const resendBtn = document.getElementById('resendWhatsAppBtn');
                if (resendBtn) resendBtn.style.display = 'none';
            }

            this.openViewModal();

        } catch (error) {
            console.error('Failed to load schedule details:', error);
            Utils.showToast('Failed to load schedule details', 'danger');
        }
    },



    async resendExamWhatsApp() {
        const id = this.state.currentScheduleId;
        if (!id) return;
        const btn = document.getElementById('resendWhatsAppBtn');
        const original = btn ? btn.innerHTML : '';
        if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...'; }
        try {
            const res = await Api.post(`/examination/exam-schedules/${id}/notify/`);
            const sent = res?.whatsapp?.sent || 0;
            const students = res?.students || 0;
            Utils.showToast(`Exam schedule WhatsApp sent to ${sent} of ${students} student(s).`, sent ? 'success' : 'warning');
        } catch (error) {
            Utils.showToast('Failed to send exam schedule WhatsApp. ' + (error.data?.error || error.data?.detail || ''), 'danger');
        } finally {
            if (btn) { btn.disabled = false; btn.innerHTML = original; }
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



    async handleSubmit(e) {

        e.preventDefault();



        this.clearErrors();



        const formData = {
            academic_year: document.getElementById('academic_year').value || null,
            exam_type: document.getElementById('exam_type').value || null,
            course_year: document.getElementById('year').value || null,
            course_subject: document.getElementById('course_subject').value || null,
            section: document.getElementById('section').value || null,
            exam_date: document.getElementById('exam_date').value || null,
            start_time: document.getElementById('start_time').value || null,
            end_time: document.getElementById('end_time').value || null,
            max_marks: parseInt(document.getElementById('max_marks').value),
            pass_marks: parseInt(document.getElementById('pass_marks').value),
            exam_duration_minutes: parseInt(document.getElementById('exam_duration_minutes').value),
            classroom: document.getElementById('classroom').value || null
        };



        // Validation

        if (!formData.academic_year) {

            this.showError('academic_year', 'Academic year is required');

            return;

        }

        if (!formData.exam_type) {
            this.showError('exam_type', 'Exam type is required');
            return;
        }

        if (!formData.course_year) {
            this.showError('year', 'Year is required');
            return;
        }

        if (!formData.course_subject) {
            this.showError('course_subject', 'Subject is required');
            return;
        }

        if (!formData.section) {

            this.showError('section', 'Section is required');

            return;

        }

        if (!formData.exam_date) {

            this.showError('exam_date', 'Exam date is required');

            return;

        }

        if (!formData.start_time) {

            this.showError('start_time', 'Start time is required');

            return;

        }

        if (!formData.end_time) {

            this.showError('end_time', 'End time is required');

            return;

        }

        if (!Number.isFinite(formData.max_marks) || formData.max_marks <= 0) {
            this.showError('max_marks', 'Max marks is required and must be greater than 0');
            return;
        }

        if (!Number.isFinite(formData.pass_marks) || formData.pass_marks < 0) {
            this.showError('pass_marks', 'Pass marks is required and must be 0 or greater');
            return;
        }

        if (formData.pass_marks > formData.max_marks) {
            this.showError('pass_marks', 'Pass marks cannot be greater than max marks');
            return;
        }

        if (!Number.isFinite(formData.exam_duration_minutes) || formData.exam_duration_minutes <= 0) {
            this.showError('exam_duration_minutes', 'Duration is required and must be greater than 0');
            return;
        }

        if (!formData.classroom) {

            this.showError('classroom', 'Classroom is required');

            return;

        }



        try {
            // Debug logging
            console.log('Submitting exam schedule data:', formData);

            const btn = document.getElementById('saveBtn');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.put(`/examination/exam-schedules/${this.state.editingId}/`, formData);

            } else {

                await Api.post('/examination/exam-schedules/', formData);

            }



            Utils.showToast(this.state.editingId ? 'Schedule updated successfully' : 'Schedule created successfully', 'success');

            this.closeModal();

            this.loadData();

        } catch (error) {

            // Debug logging
            console.error('Error saving schedule:', error);
            console.error('Error data:', error.data);

            // Format error message
            let errorMsg = 'Failed to save schedule';

            if (error.data) {
                // Check for non_field_errors (DRF validation errors)
                if (error.data.non_field_errors && error.data.non_field_errors.length > 0) {
                    errorMsg = error.data.non_field_errors[0];
                }
                // Check for detail (general errors)
                else if (error.data.detail) {
                    errorMsg = error.data.detail;
                }
                // Check for error (some endpoints return this format)
                else if (error.data.error) {
                    errorMsg = error.data.error;
                }
                // Format field errors
                else {
                    const fieldErrors = [];
                    Object.keys(error.data).forEach(field => {
                        if (Array.isArray(error.data[field])) {
                            const fieldError = error.data[field][0];
                            fieldErrors.push(`${field}: ${fieldError}`);
                            this.showError(field, fieldError);
                        }
                    });
                    if (fieldErrors.length > 0) {
                        errorMsg = fieldErrors.join(', ');
                    }
                }
            } else if (error.message) {
                errorMsg = error.message;
            }

            Utils.showToast(errorMsg, 'danger');

        } finally {

            const btn = document.getElementById('saveBtn');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = false;

            btnText.textContent = 'Save';

        }

    },



    enterMarks(id) {

        window.location.href = `/exams/marks/${id}/`;

    },



    async generateHallTickets(id) {
        console.log('generateHallTickets called with id:', id);
        const confirmed = await Utils.confirm('Generate hall tickets for this exam? This will create tickets for all students in the section.');

        if (!confirmed) return;



        try {
            console.log('Posting to /examination/hall-tickets/generate/ with exam_schedule:', id);
            const response = await Api.post('/examination/hall-tickets/generate/', { exam_schedule: id });
            console.log('Generate response:', response);

            // Show detailed success message
            let message = response.message || 'Hall tickets generated successfully';
            if (response.existing > 0) {
                message += ` (${response.existing} already existed)`;
            }
            if (response.errors > 0) {
                message += ` (${response.errors} errors)`;
            }
            Utils.showToast(message, response.errors > 0 ? 'warning' : 'success');

        } catch (error) {

            console.error('Failed to generate hall tickets:', error);

            // Show detailed error message
            let errorMsg = 'Failed to generate hall tickets';
            if (error.data?.error) {
                errorMsg = error.data.error;
            } else if (error.data?.detail) {
                errorMsg = error.data.detail;
            } else if (error.data?.message) {
                errorMsg = error.data.message;
            }
            Utils.showToast(errorMsg, 'danger');

        }

    },



    async loadScheduleData(id) {
        try {
            const response = await Api.get(`/examination/exam-schedules/${id}/`);
            const data = response;

            // Populate form fields with existing data
            document.getElementById('academic_year').value = data.academic_year || '';
            document.getElementById('exam_type').value = data.exam_type || '';
            document.getElementById('exam_date').value = data.exam_date || '';
            document.getElementById('start_time').value = data.start_time || '';
            document.getElementById('end_time').value = data.end_time || '';
            document.getElementById('max_marks').value = data.max_marks ?? 100;
            document.getElementById('pass_marks').value = data.pass_marks ?? 40;
            document.getElementById('exam_duration_minutes').value = data.exam_duration_minutes ?? 180;
            document.getElementById('classroom').value = data.classroom || '';
            document.getElementById('section').value = data.section || '';

            const duration = parseInt(data.exam_duration_minutes);
            this.state.selectedExamDuration = Number.isFinite(duration) && duration > 0 ? duration : null;
            const durationHint = document.getElementById('durationHint');
            if (durationHint) {
                durationHint.innerHTML = this.state.selectedExamDuration
                    ? `Duration: <strong>${this.state.selectedExamDuration} minutes</strong>`
                    : '';
            }

            // Load and populate program/year/subject
            if (data.course_year) {
                // Load programs for the academic year
                await this.loadPrograms(data.academic_year, 'program');
                document.getElementById('program').value = data.course_year_details?.program?.id || data.course_year_details?.program || '';

                // Load years for the program
                if (data.course_year_details?.program?.id || data.course_year_details?.program) {
                    await this.loadYears(data.course_year_details?.program?.id || data.course_year_details?.program, 'year');
                    document.getElementById('year').value = data.course_year || '';

                    // Load subjects for the year
                    if (data.course_year) {
                        await this.loadSubjects(data.course_year, 'course_subject');
                        document.getElementById('course_subject').value = data.course_subject || '';
                    }
                }

                // Load sections for the year
                if (data.course_year) {
                    await this.loadSections(data.course_year);
                    document.getElementById('section').value = data.section || '';
                }
            }

        } catch (error) {
            console.error('Failed to load schedule data:', error);
            Utils.showToast('Failed to load schedule data', 'danger');
            this.closeModal();
        }
    },



    editSchedule(id) {
        console.log('editSchedule called with id:', id);
        if (!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal')) {
            Utils.showToast('You do not have permission to edit exam schedules', 'danger');
            return;
        }
        this.openModal(id);
    },



    async deleteSchedule(id) {
        console.log('deleteSchedule called with id:', id);
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can delete exam schedules', 'danger');
            return;
        }

        const confirmed = await Utils.confirm(
            'Are you sure you want to delete this exam schedule? This action cannot be undone and will also delete all related data (hall tickets, seating arrangements, marks).'
        );

        if (!confirmed) return;

        try {
            await Api.delete(`/examination/exam-schedules/${id}/`);
            Utils.showToast('Exam schedule deleted successfully', 'success');
            this.loadData();
        } catch (error) {
            console.error('Failed to delete schedule:', error);
            const errorMsg = error.data?.detail || error.data?.error || 'Failed to delete schedule';
            Utils.showToast(errorMsg, 'danger');
        }
    },

    async updateStatus() {
        console.log('[updateStatus] Called');
        console.log('[updateStatus] Auth.hasRole("super_admin"):', Auth.hasRole('super_admin'));
        console.log('[updateStatus] Auth.hasRole("admin_staff"):', Auth.hasRole('admin_staff'));
        console.log('[updateStatus] Auth.hasRole("principal"):', Auth.hasRole('principal'));
        console.log('[updateStatus] Auth.hasRole("hod"):', Auth.hasRole('hod'));
        console.log('[updateStatus] Auth.hasRole("faculty"):', Auth.hasRole('faculty'));
        console.log('[updateStatus] User role:', Auth.getRole());
        console.log('[updateStatus] User object:', Api.getUser());

        // Allow Super Admin, Admin Staff, Principal and HOD to change status
        const canChangeStatus = Auth.hasAnyRole('super_admin', 'admin_staff', 'principal', 'hod', 'faculty');
        if (!canChangeStatus) {
            console.log('[updateStatus] User does not have permission to change status');
            Utils.showToast('Only Super Admin, Admin Staff, Principal and HOD can change exam schedule status', 'danger');
            return;
        }

        const statusChangeSelect = document.getElementById('statusChangeSelect');
        const newStatus = statusChangeSelect.value;

        console.log('[updateStatus] New status:', newStatus);
        console.log('[updateStatus] Current status:', this.state.currentStatus);
        console.log('[updateStatus] Schedule ID:', this.state.currentScheduleId);

        if (!newStatus) {
            Utils.showToast('Please select a new status', 'warning');
            return;
        }

        if (newStatus === this.state.currentStatus) {
            Utils.showToast('New status is the same as current status', 'warning');
            return;
        }

        // Time-aware guard (server re-validates): status cannot jump ahead
        // of the exam's actual schedule
        const schedule = this.state.currentSchedule;
        if (schedule && (newStatus === 'completed' || newStatus === 'in_progress')) {
            const examDateTime = (which) => {
                const t = which === 'start' ? schedule.start_time : schedule.end_time;
                if (!schedule.exam_date || !t) return null;
                const d = new Date(`${schedule.exam_date}T${String(t).slice(0, 8)}`);
                return isNaN(d.getTime()) ? null : d;
            };
            const examStart = examDateTime('start');
            const examEnd = examDateTime('end');
            const now = new Date();

            if (newStatus === 'completed' && examEnd && now < examEnd) {
                Utils.showToast(
                    `Cannot mark as Completed - the exam ends at ${examEnd.toLocaleString()}. Status can only be changed after the exam end time.`,
                    'danger'
                );
                return;
            }
            if (newStatus === 'in_progress' && examStart && now < examStart) {
                Utils.showToast(
                    `Cannot mark as In Progress - the exam starts at ${examStart.toLocaleString()}.`,
                    'danger'
                );
                return;
            }
        }

        const confirmed = await Utils.confirm(
            `Are you sure you want to change the status from "${this.state.currentStatus}" to "${newStatus}"?`
        );

        if (!confirmed) return;

        try {
            console.log('[updateStatus] Calling API to update status');
            await Api.patch(`/examination/exam-schedules/${this.state.currentScheduleId}/`, { status: newStatus });
            Utils.showToast('Status updated successfully', 'success');

            // Update the current status display
            this.state.currentStatus = newStatus;
            const currentStatusDisplay = document.getElementById('currentStatusDisplay');
            if (currentStatusDisplay) {
                currentStatusDisplay.innerHTML = Utils.getStatusBadge(newStatus);
            }

            // Reset the status dropdown
            statusChangeSelect.value = '';
            document.getElementById('updateStatusBtn').disabled = true;

            // Reload the table data to reflect the change
            this.loadData();

            // Close the modal after successful status update
            this.closeViewModal();

        } catch (error) {
            console.error('Failed to update status:', error);
            const errorMsg = error.data?.detail || error.data?.error || 'Failed to update status';
            Utils.showToast(errorMsg, 'danger');
        }
    },



    openExamTypeModal() {
        if (!Auth.hasAnyRole('super_admin', 'principal')) {
            Utils.showToast('You do not have permission to create exam types', 'danger');
            return;
        }

        this.clearExamTypeErrors();
        const modal = document.getElementById('examTypeModal');
        const title = document.getElementById('examTypeModalTitle');
        title.textContent = 'Create New Exam Type';
        document.getElementById('examTypeModalForm').reset();
        modal.classList.add('active');
    },



    closeExamTypeModal() {
        document.getElementById('examTypeModal').classList.remove('active');
        document.getElementById('examTypeModalForm').reset();
        this.clearExamTypeErrors();
    },



    clearExamTypeErrors() {
        document.querySelectorAll('#examTypeModalForm .form-group').forEach(group => group.classList.remove('has-error'));
        document.querySelectorAll('#examTypeModalForm .error-text').forEach(span => span.textContent = '');
        document.getElementById('examTypeModalAlert').style.display = 'none';
    },



    showExamTypeError(field, message) {
        const group = document.getElementById(field)?.closest('.form-group');
        const errorSpan = document.getElementById(`${field}-error`);
        if (group && errorSpan) {
            group.classList.add('has-error');
            errorSpan.textContent = message;
        }
    },



    async handleExamTypeSubmit(e) {
        e.preventDefault();

        this.clearExamTypeErrors();

        const formData = {
            name: document.getElementById('exam_type_name').value?.trim() || null,
            code: document.getElementById('exam_type_code').value?.trim().toUpperCase() || null,
            is_active: document.getElementById('exam_type_is_active').value === 'true',
            description: document.getElementById('exam_type_description').value?.trim() || ''
        };

        // Validation
        if (!formData.name) {
            this.showExamTypeError('exam_type_name', 'Exam type name is required');
            return;
        }
        if (!formData.code) {
            this.showExamTypeError('exam_type_code', 'Exam type code is required');
            return;
        }

        try {
            const btn = document.getElementById('examTypeSaveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = true;
            btnText.textContent = 'Saving...';

            await Api.post('/examination/exam-types/', formData);

            Utils.showToast('Exam type created successfully', 'success');
            this.closeExamTypeModal();

            // Reload the exam types dropdowns
            await this.loadDependencies();

        } catch (error) {
            console.error('Failed to create exam type:', error);
            console.error('Error data:', error.data);

            let errorMsg = 'Failed to create exam type';
            if (error.data) {
                if (error.data.non_field_errors && error.data.non_field_errors.length > 0) {
                    errorMsg = error.data.non_field_errors[0];
                } else if (error.data.detail) {
                    errorMsg = error.data.detail;
                } else if (error.data.error) {
                    errorMsg = error.data.error;
                } else {
                    // Format field errors
                    Object.keys(error.data).forEach(field => {
                        if (Array.isArray(error.data[field])) {
                            const fieldError = error.data[field][0];
                            this.showExamTypeError(field === 'code' ? 'exam_type_code' : field === 'name' ? 'exam_type_name' : field, fieldError);
                        }
                    });
                }
            } else if (error.message) {
                errorMsg = error.message;
            }

            Utils.showToast(errorMsg, 'danger');

        } finally {
            const btn = document.getElementById('examTypeSaveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = false;
            btnText.textContent = 'Save';
        }
    }

};

console.log('ExamSchedule module loaded', ExamSchedule);

