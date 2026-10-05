const MarksEntryPage = {

    state: {
        scheduleId: null,
        examSchedule: null,
        students: [],
        existingMarks: {},
        maxMarks: 100
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Allow Super Admin, Admin Staff, Principal, HOD, and Faculty to enter marks
        if (!Auth.hasAnyRole('super_admin', 'admin_staff', 'principal', 'hod', 'faculty')) {
            Utils.showToast('Only Super Admin, Admin Staff, Principal, HOD, and Faculty can enter marks', 'danger');
            return;
        }

        this.state.scheduleId = this.getScheduleIdFromUrl();
        if (!this.state.scheduleId) {
            window.location.href = '/exams/';
            return;
        }

        this.bindEvents();
        this.loadData();
    },

    getScheduleIdFromUrl() {
        const match = window.location.pathname.match(/\/exams\/marks\/(\d+)\//);
        return match ? parseInt(match[1]) : null;
    },

    bindEvents() {
        document.getElementById('saveBtn').addEventListener('click', () => this.handleSubmit());
        document.getElementById('studentGrid').addEventListener('change', (e) => {
            if (e.target.classList.contains('absent-check')) {
                this.handleAbsentToggle(e.target);
            }
        });
        document.getElementById('studentGrid').addEventListener('input', (e) => {
            if (e.target.classList.contains('marks-input')) {
                this.validateMarksInput(e.target);
            }
        });
    },

    async loadData() {
        try {
            // Use detail endpoint to get specific schedule by ID
            const [schedResponse, marksResponse] = await Promise.all([
                Api.get(`/examination/exam-schedules/${this.state.scheduleId}/`),
                Api.get('/examination/marks-entries/', {exam_schedule: this.state.scheduleId})
            ]);

            const schedule = schedResponse;  // Detail endpoint returns single object, not array
            if (!schedule) {
                this.showAlert('Exam schedule not found.', 'danger');
                return;
            }
            this.state.examSchedule = schedule;

            const marksList = marksResponse.results || marksResponse || [];
            marksList.forEach(m => {
                this.state.existingMarks[m.student_id] = {
                    marks_obtained: m.marks_obtained,
                    is_absent: m.is_absent,
                    remarks: m.remarks
                };
            });

            // Detail endpoint includes exam_type_details, so use it directly
            const maxMarks = schedule.exam_type_details?.max_marks || 100;
            this.state.maxMarks = maxMarks;

            // Elective-aware cohort: only students registered for this exam's
            // subject (electives) or the whole section/course year (core)
            const studentsResponse = await Api.get(`/examination/exam-schedules/${this.state.scheduleId}/students/`);
            this.state.students = studentsResponse.results || studentsResponse || [];

            if (!this.state.students.length) {
                this.showAlert('No eligible students found for this exam schedule. For elective subjects, only students enrolled in the elective appear here.', 'warning');
            }

            this.renderExamInfo();
            this.renderTable();

        } catch (error) {
            console.error('Failed to load marks data:', error);
            this.showAlert('Failed to load marks entry data. ' + (error.data?.detail || 'Please try again.'), 'danger');
            document.getElementById('loadingState').innerHTML = `
                <i class="fas fa-exclamation-triangle" style="font-size: 48px; margin-bottom: 16px; opacity: 0.3;"></i>
                <p>Failed to load data. <a href="javascript:void(0)" onclick="MarksEntryPage.loadData()">Try again</a></p>
            `;
        }
    },

    renderExamInfo() {
        const s = this.state.examSchedule;
        // Handle both list and detail endpoint structures
        const subjectCode = s.subject_code || '';
        const subjectName = s.subject_name || '';
        const examTypeName = s.exam_type_details?.name || s.exam_type_name || '';
        const sectionName = s.section_name || '';

        document.getElementById('infoSubject').textContent = `${subjectCode} - ${subjectName}`;
        document.getElementById('infoExamType').textContent = examTypeName;
        document.getElementById('infoMaxMarks').textContent = this.state.maxMarks;
        document.getElementById('infoDate').textContent = Utils.formatDate(s.exam_date) || s.exam_date;
        document.getElementById('infoSection').textContent = sectionName ? 'Section ' + sectionName : '';
        document.getElementById('examInfo').style.display = 'block';
    },

    renderTable() {
        document.getElementById('loadingState').style.display = 'none';

        if (this.state.students.length === 0) {
            document.getElementById('marksTableContainer').innerHTML = `
                <div style="text-align: center; padding: 40px; color: var(--text-secondary);">
                    <i class="fas fa-users" style="font-size: 48px; margin-bottom: 16px; opacity: 0.3;"></i>
                    <p>No students found in this section.</p>
                </div>
            `;
            document.getElementById('marksTableContainer').style.display = 'block';
            return;
        }

        document.getElementById('marksLimitHint').textContent = `(max ${this.state.maxMarks})`;

        const sortedStudents = [...this.state.students].sort((a, b) => {
            if (a.roll_number && b.roll_number) {
                return a.roll_number.localeCompare(b.roll_number, undefined, {numeric: true});
            }
            return 0;
        });

        const tbody = document.getElementById('studentGrid');
        tbody.innerHTML = sortedStudents.map(student => {
            const existing = this.state.existingMarks[student.student_id];
            const marks = existing ? existing.marks_obtained : '';
            const isAbsent = existing ? existing.is_absent : false;
            const remarks = existing ? (existing.remarks || '') : '';

            return `
                <tr data-student-id="${Utils.escapeHtml(student.student_id)}">
                    <td><span class="badge badge-info">${Utils.escapeHtml(student.roll_number || '-')}</span></td>
                    <td>
                        <div style="display: flex; align-items: center; gap: 10px;">
                            <div class="user-avatar-sm">${Utils.escapeHtml((student.first_name?.[0] || '') + (student.last_name?.[0] || ''))}</div>
                            <div>
                                <div class="font-weight-bold">${Utils.escapeHtml(student.first_name + ' ' + student.last_name)}</div>
                                <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(student.student_id || '')}</div>
                            </div>
                        </div>
                    </td>
                    <td>
                        <input type="number" class="marks-input form-control" min="0" max="${this.state.maxMarks}" step="0.5"
                               value="${marks}" placeholder="0-${this.state.maxMarks}"
                               ${isAbsent ? 'disabled' : ''}
                               style="width: 120px;">
                    </td>
                    <td style="text-align: center;">
                        <input type="checkbox" class="absent-check" ${isAbsent ? 'checked' : ''}>
                    </td>
                    <td>
                        <input type="text" class="remarks-input form-control" value="${Utils.escapeHtml(remarks)}" placeholder="Optional" style="width: 100%;">
                    </td>
                </tr>
            `;
        }).join('');

        document.getElementById('marksTableContainer').style.display = 'block';
        document.getElementById('saveBtn').style.display = 'inline-flex';
    },

    handleAbsentToggle(checkbox) {
        const row = checkbox.closest('tr');
        const marksInput = row.querySelector('.marks-input');
        if (checkbox.checked) {
            marksInput.disabled = true;
            marksInput.value = '0';
        } else {
            marksInput.disabled = false;
            marksInput.value = '';
        }
    },

    validateMarksInput(input) {
        const val = parseFloat(input.value);
        if (val > this.state.maxMarks) {
            input.value = this.state.maxMarks;
        }
        if (val < 0) {
            input.value = 0;
        }
    },

    async handleSubmit() {
        const rows = document.querySelectorAll('#studentGrid tr');
        const marksList = [];

        rows.forEach(row => {
            const studentId = row.dataset.studentId;
            const marksInput = row.querySelector('.marks-input');
            const absentCheck = row.querySelector('.absent-check');
            const remarksInput = row.querySelector('.remarks-input');

            const isAbsent = absentCheck.checked || marksInput.value.trim() === '' || isNaN(parseFloat(marksInput.value));
            const marksObtained = isAbsent ? 0 : parseFloat(marksInput.value);

            // Reflect the auto-absent state on the checkbox
            if (isAbsent) {
                absentCheck.checked = true;
                marksInput.disabled = true;
                marksInput.value = '0';
            }

            marksList.push({
                student_id_val: studentId,
                marks_obtained: isNaN(marksObtained) ? 0 : marksObtained,
                is_absent: isAbsent,
                remarks: remarksInput.value || ''
            });
        });

        const saveBtn = document.getElementById('saveBtn');
        const btnText = saveBtn.querySelector('span');
        saveBtn.disabled = true;
        btnText.textContent = 'Saving...';

        try {
            const response = await Api.post('/examination/marks-entries/bulk-create/', {
                exam_schedule_id: this.state.scheduleId,
                marks_list: marksList
            });
            this.showSuccessAlert(response.message || 'Marks saved successfully!');

            // Redirect to the read-only scores view (pre-filtered to this exam)
            setTimeout(() => {
                window.location.href = `/exams/view-marks/?schedule=${this.state.scheduleId}`;
            }, 1500);
        } catch (error) {
            const msg = error.data?.detail || (error.data ? JSON.stringify(error.data) : 'Please try again.');
            this.showAlert('Failed to save marks. ' + msg, 'danger');
        } finally {
            saveBtn.disabled = false;
            btnText.textContent = 'Save Marks';
        }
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