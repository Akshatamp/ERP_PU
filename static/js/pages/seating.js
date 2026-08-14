const SeatingArrangement = {
    state: {
        page: 1,
        academicYearFilter: '',
        examTypeFilter: '',
        programFilter: '',
        yearFilter: '',
        examScheduleFilter: '',
        languageFilter: '',
        editingId: null,
        academicYears: [],
        examTypes: [],
        programs: [],
        years: [],
        examSchedules: [],
        classrooms: [],
        arrangements: [],
        hallTickets: [],
        currentStudents: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Show Create button for authorized roles
        const createBtn = document.getElementById('createBtn');
        if (createBtn && Auth.hasAnyRole('super_admin', 'hod', 'admin_staff')) {
            createBtn.style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadDependencies().catch(error => {
            console.error('Failed to load dependencies:', error);
            const tbody = document.getElementById('tableBody');
            if (tbody) {
                tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load initial data. Please refresh the page.</td></tr>';
            }
        });
    },

    bindEvents() {
        const createBtn = document.getElementById('createBtn');
        if (createBtn) {
            createBtn.addEventListener('click', () => this.openModal());
        }
        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());
        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
        document.getElementById('modal').addEventListener('click', (e) => {
            if (e.target.id === 'modal') this.closeModal();
        });
        document.getElementById('saveBtn').addEventListener('click', (e) => this.handleSubmit(e));
        document.getElementById('autoArrangeBtn').addEventListener('click', () => this.autoArrange());

        // Filter events
        document.getElementById('academicYearFilter').addEventListener('change', (e) => {
            this.state.academicYearFilter = e.target.value;
            this.state.programFilter = '';
            this.state.yearFilter = '';
            this.state.examScheduleFilter = '';
            this.page = 1;
            this.resetProgramFilter();
            this.resetyearFilter();
            this.resetExamScheduleFilter();
            if (e.target.value) {
                this.loadPrograms(e.target.value, 'programFilter');
            }
            this.loadData();
        });

        document.getElementById('examTypeFilter').addEventListener('change', (e) => {
            this.state.examTypeFilter = e.target.value;
            this.page = 1;
            this.loadData();
        });

        document.getElementById('programFilter').addEventListener('change', (e) => {
            this.state.programFilter = e.target.value;
            this.state.yearFilter = '';
            this.state.examScheduleFilter = '';
            this.page = 1;
            this.resetyearFilter();
            this.resetExamScheduleFilter();
            if (e.target.value) {
                this.loadyears(e.target.value, 'yearFilter');
            }
            this.loadData();
        });

        document.getElementById('yearFilter').addEventListener('change', (e) => {
            this.state.yearFilter = e.target.value;
            this.state.examScheduleFilter = '';
            this.page = 1;
            this.resetExamScheduleFilter();
            if (e.target.value) {
                this.loadExamSchedules(e.target.value, 'examScheduleFilter');
            }
            this.loadData();
        });

        document.getElementById('examScheduleFilter').addEventListener('change', (e) => {
            this.state.examScheduleFilter = e.target.value;
            this.page = 1;
            this.loadData();
        });

        document.getElementById('languageFilter').addEventListener('change', (e) => {
            this.state.languageFilter = e.target.value;
            this.page = 1;
            this.loadData();
        });

        // Modal dropdown events
        this.setupModalDropdowns();
    },

    setupModalDropdowns() {
        document.getElementById('academic_year').addEventListener('change', (e) => {
            const yearId = e.target.value;
            const programSelect = document.getElementById('program');
            programSelect.innerHTML = '<option value="">-- Select --</option>';
            programSelect.disabled = !yearId;
            this.resetModalyear();
            this.resetModalExamSchedule();
            if (yearId) {
                this.loadPrograms(yearId, 'program');
            }
        });

        document.getElementById('program').addEventListener('change', (e) => {
            const programId = e.target.value;
            this.resetModalyear();
            this.resetModalExamSchedule();
            if (programId) {
                this.loadyears(programId, 'year');
            }
        });

        document.getElementById('year').addEventListener('change', (e) => {
            const yearId = e.target.value;
            this.resetModalExamSchedule();
            if (yearId) {
                this.loadExamSchedules(yearId, 'exam_schedule');
            }
        });

        document.getElementById('exam_schedule').addEventListener('change', (e) => {
            const scheduleId = e.target.value;
            this.showExamInfo(scheduleId);
            this.loadStudentsForExam(scheduleId);
        });
    },

    resetProgramFilter() {
        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';
    },

    resetyearFilter() {
        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';
    },

    resetExamScheduleFilter() {
        document.getElementById('examScheduleFilter').innerHTML = '<option value="">Select Exam</option>';
    },

    resetModalyear() {
        document.getElementById('year').innerHTML = '<option value="">-- Select Program First --</option>';
        document.getElementById('year').disabled = true;
    },

    resetModalExamSchedule() {
        document.getElementById('exam_schedule').innerHTML = '<option value="">-- Select Year First --</option>';
        document.getElementById('exam_schedule').disabled = true;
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

            // Populate filters
            const yearSelect = document.getElementById('academicYearFilter');
            yearSelect.innerHTML = '<option value="">Academic Year</option>';
            this.state.academicYears.forEach(sem => {
                const option = document.createElement('option');
                option.value = year.id;
                option.textContent = Utils.escapeHtml(year.year);
                yearSelect.appendChild(option);
            });

            const typeSelect = document.getElementById('examTypeFilter');
            typeSelect.innerHTML = '<option value="">All Exam Types</option>';
            this.state.examTypes.forEach(type => {
                const option = document.createElement('option');
                option.value = type.id;
                option.textContent = Utils.escapeHtml(type.name);
                typeSelect.appendChild(option);
            });

            // Populate modal dropdowns
            const modalYearSelect = document.getElementById('academic_year');
            modalYearSelect.innerHTML = '<option value="">-- Select --</option>';
            this.state.academicYears.forEach(sem => {
                const option = document.createElement('option');
                option.value = year.id;
                option.textContent = Utils.escapeHtml(year.year);
                modalYearSelect.appendChild(option);
            });

            const modalTypeSelect = document.getElementById('exam_type');
            modalTypeSelect.innerHTML = '<option value="">-- Select --</option>';
            this.state.examTypes.forEach(type => {
                const option = document.createElement('option');
                option.value = type.id;
                option.textContent = Utils.escapeHtml(type.name);
                modalTypeSelect.appendChild(option);
            });

            const roomSelect = document.getElementById('classroom');
            roomSelect.innerHTML = '<option value="">-- Select --</option>';
            this.state.classrooms.forEach(room => {
                const option = document.createElement('option');
                option.value = room.id;
                option.textContent = `${Utils.escapeHtml(room.room_number)} - ${Utils.escapeHtml(room.building || '')} (Capacity: ${room.capacity || 0})`;
                roomSelect.appendChild(option);
            });

            // Auto-select current academic year
            const currentYear = this.state.academicYears.find(y => y.is_current);
            if (currentYear) {
                document.getElementById('academicYearFilter').value = currentYear.id;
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
            const response = await Api.get(`/academic/programs/?academic_year=${academicYearId}`);
            const programs = response.results || response;

            const select = document.getElementById(targetId);
            const isFilter = targetId.includes('Filter');
            select.innerHTML = isFilter ? '<option value="">Program</option>' : '<option value="">-- Select --</option>';
            select.disabled = false;

            const user = Api.getUser();
            const userDept = user?.employee_profile?.department;

            let programsToShow = programs;
            if (Auth.hasRole('hod') && userDept) {
                programsToShow = programs.filter(p => p.department === userDept);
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

    async loadyears(programId, targetId) {
        try {
            const response = await Api.get(`/academic/course-years/?program=${programId}`);
            const years = response.results || response;

            const select = document.getElementById(targetId);
            const isFilter = targetId.includes('Filter');
            select.innerHTML = isFilter ? '<option value="">Year</option>' : '<option value="">-- Select --</option>';
            select.disabled = false;

            years.forEach(sem => {
                const option = document.createElement('option');
                option.value = sem.id;
                option.textContent = `Year ${(sem.year_number || sem.year_number)} - ${Utils.escapeHtml(sem.name || '')}`;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load years:', error);
        }
    },

    async loadExamSchedules(yearId, targetId) {
        try {
            // Remove status filter to get all exam schedules
            const params = { course_year: yearId };
            const response = await Api.get('/examination/exam-schedules/', params);
            const schedules = response.results || response;

            const select = document.getElementById(targetId);
            select.innerHTML = '<option value="">Select Exam</option>';
            select.disabled = false;

            schedules.forEach(sch => {
                const option = document.createElement('option');
                option.value = sch.id;
                const dateStr = sch.exam_date ? Utils.formatDate(sch.exam_date) : 'No Date';
                const statusBadge = sch.status ? `(${Utils.getStatusBadge(sch.status)})` : '';
                option.textContent = `${Utils.escapeHtml(sch.subject_name || 'Subject')} - ${dateStr} ${statusBadge}`;
                select.appendChild(option);
            });

            // Store for later use
            this.state.examSchedules = schedules;
        } catch (error) {
            console.error('Failed to load exam schedules:', error);
            // Show user-friendly error
            const select = document.getElementById(targetId);
            select.innerHTML = '<option value="">No exams available</option>';
            select.disabled = true;
        }
    },

    showExamInfo(scheduleId) {
        const examInfoDiv = document.getElementById('examInfo');
        const examInfoContent = document.getElementById('examInfoContent');

        if (!scheduleId) {
            examInfoDiv.style.display = 'none';
            return;
        }

        const schedule = this.state.examSchedules.find(s => s.id === scheduleId);
        if (schedule) {
            examInfoContent.innerHTML = `
                Subject: ${Utils.escapeHtml(schedule.subject_name || '-')}<br>
                Date: ${Utils.formatDate(schedule.exam_date)}<br>
                Time: ${schedule.start_time} - ${schedule.end_time}<br>
                Section: ${Utils.escapeHtml(schedule.section_name || '-')}
            `;
            examInfoDiv.style.display = 'block';
        }
    },

    resetStudentArrangement() {
        document.getElementById('studentArrangementSection').style.display = 'none';
        document.getElementById('autoArrangeBtn').style.display = 'none';
        document.getElementById('noHallTicketsMsg').style.display = 'none';
        document.getElementById('studentArrangementBody').innerHTML = '<tr><td colspan="4" class="text-center text-secondary">Select an exam schedule</td></tr>';
        document.getElementById('arrangementCount').textContent = '0 students';
        this.state.currentStudents = [];
    },

    async loadStudentsForExam(scheduleId) {
        const section = document.getElementById('studentArrangementSection');
        const body = document.getElementById('studentArrangementBody');
        const countEl = document.getElementById('arrangementCount');
        const noTicketsMsg = document.getElementById('noHallTicketsMsg');
        const autoBtn = document.getElementById('autoArrangeBtn');

        if (!scheduleId) {
            this.resetStudentArrangement();
            return;
        }

        try {
            body.innerHTML = '<tr><td colspan="4" class="text-center text-secondary">Loading hall tickets...</td></tr>';
            section.style.display = 'block';

            const response = await Api.get('/examination/hall-tickets/', { exam_schedule: scheduleId });
            const tickets = response.results || response;

            if (tickets.length === 0) {
                body.innerHTML = '';
                noTicketsMsg.style.display = 'block';
                autoBtn.style.display = 'none';
                countEl.textContent = '0 students';
                this.state.currentStudents = [];
                return;
            }

            noTicketsMsg.style.display = 'none';
            this.state.hallTickets = tickets;
            this.state.currentStudents = tickets.map((t, i) => ({
                student_id: t.student_id,
                student_name: t.student_name || (t.student_first_name + ' ' + t.student_last_name).trim(),
                seat_number: t.seat_number || `Seat-${String(i + 1).padStart(3, '0')}`,
                hall_ticket_id: t.id
            }));

            body.innerHTML = this.state.currentStudents.map((s, i) => `
                <tr>
                    <td>${i + 1}</td>
                    <td>${Utils.escapeHtml(s.student_id)}</td>
                    <td>${Utils.escapeHtml(s.student_name)}</td>
                    <td>
                        <input type="text" class="seat-input" data-index="${i}"
                               value="${Utils.escapeHtml(s.seat_number)}"
                               style="width: 100px; padding: 4px 8px; border: 1px solid var(--border-color); border-radius: 4px; text-align: center;">
                    </td>
                </tr>
            `).join('');

            countEl.textContent = `${tickets.length} students`;
            autoBtn.style.display = 'inline-flex';

            // Auto-generate seat numbers if none assigned
            const hasSeats = this.state.currentStudents.some(s => s.seat_number && s.seat_number !== '-');
            if (!hasSeats) {
                this.autoArrange();
            }
        } catch (error) {
            console.error('Failed to load hall tickets:', error);
            body.innerHTML = '<tr><td colspan="4" class="text-center text-danger">Failed to load hall tickets</td></tr>';
            this.state.currentStudents = [];
        }
    },

    autoArrange() {
        const students = this.state.currentStudents;
        if (students.length === 0) return;

        students.forEach((s, i) => {
            s.seat_number = `Seat-${String(i + 1).padStart(3, '0')}`;
        });

        // Update input fields
        document.querySelectorAll('.seat-input').forEach(input => {
            const idx = parseInt(input.dataset.index);
            if (!isNaN(idx) && students[idx]) {
                input.value = students[idx].seat_number;
            }
        });

        Utils.showToast(`Assigned sequential seats for ${students.length} students`, 'success');
    },

    async loadData() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading...</td></tr>';

        try {
            const params = { page: this.state.page };
            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;
            if (this.state.examTypeFilter) params.exam_type = this.state.examTypeFilter;
            if (this.state.programFilter) params.program = this.state.programFilter;
            if (this.state.yearFilter) params.course_year = this.state.yearFilter;
            if (this.state.examScheduleFilter) params.exam_schedule = this.state.examScheduleFilter;
            if (this.state.languageFilter) params.language = this.state.languageFilter;

            const response = await Api.get('/examination/seating-arrangements/', params);
            this.state.arrangements = response.results || [];
            this.renderTable();

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'SeatingArrangement.goTo');
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load seating arrangements</td></tr>';
            console.error('Failed to load data:', error);
        }
    },

    renderTable() {
        const tbody = document.getElementById('tableBody');

        if (this.state.arrangements.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No seating arrangements found. Create one to get started.</td></tr>';
            return;
        }

        const canEdit = Auth.hasAnyRole('super_admin', 'hod', 'admin_staff');

        // Group arrangements by exam_schedule to show as rows
        const grouped = {};
        this.state.arrangements.forEach(item => {
            if (!grouped[item.exam_schedule]) {
                grouped[item.exam_schedule] = [];
            }
            grouped[item.exam_schedule].push(item);
        });

        tbody.innerHTML = Object.values(grouped).map(arrangements => {
            const first = arrangements[0];
            const studentsCount = arrangements.length;

            // Format date and time
            const dateStr = first.exam_date ? Utils.formatDate(first.exam_date) : '-';
            const timeStr = (first.start_time && first.end_time) ?
                `${Utils.formatTime(first.start_time)} - ${Utils.formatTime(first.end_time)}` : '-';
            const dateTimeStr = `${dateStr} ${timeStr}`.trim();

            return `
                <tr>
                    <td>
                        <span class="badge badge-info">${Utils.escapeHtml(first.exam_type_name || 'Exam')}</span>
                    </td>
                    <td>${Utils.escapeHtml(first.subject_name || '-')}</td>
                    <td>${Utils.escapeHtml(first.section_name || '-')}</td>
                    <td>${dateTimeStr}</td>
                    <td>${Utils.escapeHtml(first.room_number || '-')}</td>
                    <td>${first.capacity || '-'}</td>
                    <td>${studentsCount}</td>
                    <td>
                        <button class="btn btn-sm btn-info" onclick="SeatingArrangement.viewArrangementByExam('${first.exam_schedule}')">
                            <i class="fas fa-eye"></i> View
                        </button>
                        ${canEdit ? `
                            <button class="btn btn-sm btn-danger" onclick="SeatingArrangement.deleteArrangementsByExam('${first.exam_schedule}')">
                                <i class="fas fa-trash"></i>
                            </button>
                        ` : ''}
                    </td>
                </tr>
            `;
        }).join('');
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
        document.getElementById('examScheduleFilter').innerHTML = '<option value="">Select Exam</option>';
        document.getElementById('languageFilter').value = '';

        this.state.academicYearFilter = '';
        this.state.examTypeFilter = '';
        this.state.programFilter = '';
        this.state.yearFilter = '';
        this.state.examScheduleFilter = '';
        this.state.languageFilter = '';
        this.state.page = 1;

        this.loadData();
    },

    openModal() {
        this.clearErrors();
        const modal = document.getElementById('modal');
        document.getElementById('modalTitle').textContent = 'Create Seating Arrangement';
        document.getElementById('modalForm').reset();
        document.getElementById('examInfo').style.display = 'none';
        document.getElementById('seatingPreview').style.display = 'none';
        this.resetModalyear();
        this.resetModalExamSchedule();
        this.resetStudentArrangement();
        modal.classList.add('active');
    },

    closeModal() {
        document.getElementById('modal').classList.remove('active');
        document.getElementById('modalForm').reset();
        this.state.editingId = null;
        this.state.hallTickets = [];
        this.state.currentStudents = [];
        this.clearErrors();
        this.resetStudentArrangement();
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

        const examScheduleId = document.getElementById('exam_schedule').value;
        const classroomId = document.getElementById('classroom').value;

        if (!examScheduleId) {
            Utils.showToast('Please select an exam schedule', 'warning');
            return;
        }
        if (!classroomId) {
            Utils.showToast('Please select a classroom', 'warning');
            return;
        }

        if (this.state.currentStudents.length === 0) {
            Utils.showToast('No students loaded. Please generate hall tickets first.', 'warning');
            return;
        }

        // Read current seat numbers from input fields
        const inputs = document.querySelectorAll('.seat-input');
        inputs.forEach(input => {
            const idx = parseInt(input.dataset.index);
            if (!isNaN(idx) && this.state.currentStudents[idx]) {
                this.state.currentStudents[idx].seat_number = input.value.trim() || `Seat-${String(idx + 1).padStart(3, '0')}`;
            }
        });

        // Check capacity
        const classroom = this.state.classrooms.find(c => c.id == classroomId);
        const capacity = classroom ? classroom.capacity : this.state.currentStudents.length;
        if (this.state.currentStudents.length > capacity) {
            Utils.showToast(`Only ${capacity} seats available but ${this.state.currentStudents.length} students found`, 'warning');
            return;
        }

        // Check for duplicate seat numbers
        const seatNumbers = this.state.currentStudents.map(s => s.seat_number);
        const duplicates = seatNumbers.filter((s, i) => seatNumbers.indexOf(s) !== i);
        if (duplicates.length > 0) {
            Utils.showToast(`Duplicate seat numbers found: ${[...new Set(duplicates)].join(', ')}`, 'warning');
            return;
        }

        try {
            const btn = document.getElementById('saveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = true;
            btnText.textContent = 'Saving...';

            const arrangements = this.state.currentStudents.map(s => ({
                student_id: s.student_id,
                classroom_id: parseInt(classroomId),
                seat_number: s.seat_number
            }));

            await Api.post('/examination/seating-arrangements/create/', {
                exam_schedule: examScheduleId,
                arrangements: arrangements
            });

            Utils.showToast(`Seating arrangement saved for ${arrangements.length} students`, 'success');
            this.closeModal();
            this.loadData();
        } catch (error) {
            const errorMsg = error.data?.detail || error.data?.error || 'Failed to create seating arrangement';
            Utils.showToast(errorMsg, 'danger');
            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    if (Array.isArray(error.data[field])) {
                        this.showError(field, error.data[field][0]);
                    }
                });
            }
        } finally {
            const btn = document.getElementById('saveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = false;
            btnText.textContent = 'Save Arrangement';
        }
    },


    async viewArrangement(id) {
        try {
            const arrangement = this.state.arrangements.find(a => a.id === id);
            if (!arrangement) {
                Utils.showToast('Arrangement not found', 'danger');
                return;
            }

            // Get all arrangements for the same exam
            const examArrangements = this.state.arrangements.filter(a => a.exam_schedule === arrangement.exam_schedule);

            const content = `
                <div style="padding: 20px;">
                    <h3>Seating Arrangement Details</h3>
                    <div style="margin-bottom: 20px; padding: 15px; background: #F1F5F9; border-radius: 8px;">
                        <div><strong>Room:</strong> ${Utils.escapeHtml(arrangement.room_number || '-')}</div>
                        <div><strong>Total Students Seated:</strong> ${examArrangements.length}</div>
                    </div>

                    <h3>Student Seating List</h3>
                    <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; margin-top: 15px;">
                        ${examArrangements.sort((a, b) => parseInt(a.seat_number) - parseInt(b.seat_number)).map(student => `
                            <div style="border: 1px solid #E2E8F0; padding: 12px; border-radius: 6px; text-align: center; background: #F8FAFC;">
                                <div style="font-weight: bold; font-size: 16px; color: var(--primary);">Seat ${student.seat_number || '-'}</div>
                                <div style="font-size: 13px; margin-top: 8px; font-weight: 500;">${Utils.escapeHtml(student.student_name || 'Empty')}</div>
                                <div style="font-size: 11px; color: #64748B; margin-top: 4px;">${Utils.escapeHtml(student.student_id || '')}</div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;

            const viewModal = document.getElementById('viewModal');
            const viewModalBody = document.getElementById('viewModalBody');
            if (viewModal && viewModalBody) {
                viewModalBody.innerHTML = content;
                viewModal.classList.add('active');
            }
        } catch (error) {
            console.error('Failed to load arrangement:', error);
            Utils.showToast('Failed to load seating arrangement', 'danger');
        }
    },

    async viewArrangementByExam(examScheduleId) {
        try {
            const examArrangements = this.state.arrangements.filter(a => a.exam_schedule == examScheduleId);

            if (examArrangements.length === 0) {
                Utils.showToast('No arrangements found for this exam', 'danger');
                return;
            }

            const first = examArrangements[0];

            const content = `
                <div style="padding: 20px;">
                    <h3>Seating Arrangement Details</h3>
                    <div style="margin-bottom: 20px; padding: 15px; background: #F1F5F9; border-radius: 8px;">
                        <div><strong>Room:</strong> ${Utils.escapeHtml(first.room_number || '-')}</div>
                        <div><strong>Total Students Seated:</strong> ${examArrangements.length}</div>
                    </div>

                    <h3>Student Seating List</h3>
                    <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; margin-top: 15px; max-height: 400px; overflow-y: auto;">
                        ${examArrangements.sort((a, b) => parseInt(a.seat_number || 0) - parseInt(b.seat_number || 0)).map(student => `
                            <div style="border: 1px solid #E2E8F0; padding: 12px; border-radius: 6px; text-align: center; background: #F8FAFC;">
                                <div style="font-weight: bold; font-size: 16px; color: var(--primary);">Seat ${student.seat_number || '-'}</div>
                                <div style="font-size: 13px; margin-top: 8px; font-weight: 500;">${Utils.escapeHtml(student.student_name || 'Empty')}</div>
                                <div style="font-size: 11px; color: #64748B; margin-top: 4px;">${Utils.escapeHtml(student.student_id || '')}</div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;

            const viewModal = document.getElementById('viewModal');
            const viewModalBody = document.getElementById('viewModalBody');

            if (viewModal && viewModalBody) {
                viewModalBody.innerHTML = content;
                viewModal.classList.add('active');
                console.log('Modal displayed successfully');
            } else {
                console.error('Modal elements not found:', { viewModal: !!viewModal, viewModalBody: !!viewModalBody });
                Utils.showToast('Modal element not found', 'danger');
            }
        } catch (error) {
            console.error('Failed to load arrangement:', error);
            Utils.showToast('Failed to load seating arrangement: ' + error.message, 'danger');
        }
    },

    closeViewModal() {
        const viewModal = document.getElementById('viewModal');
        if (viewModal) {
            viewModal.classList.remove('active');
        }
    },

    async deleteArrangement(id) {
        const confirmed = await Utils.confirm('Are you sure you want to delete this seating arrangement?');
        if (!confirmed) return;

        try {
            await Api.delete(`/examination/seating-arrangements/${id}/`);
            Utils.showToast('Seating arrangement deleted', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to delete arrangement', 'danger');
        }
    },

    async deleteArrangementsByExam(examScheduleId) {
        const confirmed = await Utils.confirm('Are you sure you want to delete ALL seating arrangements for this exam?');
        if (!confirmed) return;

        try {
            // Get all arrangements for this exam
            const examArrangements = this.state.arrangements.filter(a => a.exam_schedule == examScheduleId);

            // Delete each one
            for (const arrangement of examArrangements) {
                await Api.delete(`/examination/seating-arrangements/${arrangement.id}/`);
            }

            Utils.showToast(`Deleted ${examArrangements.length} seating arrangements`, 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to delete arrangements', 'danger');
        }
    }
};

// Global function for closing view modal (called from HTML onclick)
function closeViewModal() {
    SeatingArrangement.closeViewModal();
}
