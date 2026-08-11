const MarkAttendance = {

    state: {

        academicYears: [],

        sections: [],

        students: [],

        records: {}, // student_id -> status

        editingId: null

    },



    init() {

        console.log('MarkAttendance init called');

        if (!Auth.requireAuth()) return;



        // Only faculty and super admin can mark attendance

        const userRole = Auth.getRole();

        console.log('User role:', userRole);

        if (!Auth.hasRole('faculty') && !Auth.hasRole('super_admin')) {

            console.error('User is not faculty or super admin, cannot mark attendance');

            Utils.showToast('Only faculty and super admin can mark attendance', 'danger');

            return;

        }

        console.log('User is faculty or super admin, loading data...');

        this.bindEvents();

        this.loadAcademicYears();

        this.setDefaultDate();

    },



    bindEvents() {

        // Academic Year change -> Load Sections

        document.getElementById('academicYear').addEventListener('change', (e) => {

            const yearId = e.target.value;

            const sectionSelect = document.getElementById('section');



            sectionSelect.innerHTML = '<option value="">-- Select --</option>';

            sectionSelect.disabled = !yearId;



            if (yearId) {

                this.loadSections(yearId);

            }

        });



        // Load Students button

        document.getElementById('loadStudentsBtn').addEventListener('click', () => this.loadStudents());



        // Submit buttons

        document.getElementById('submitBtn').addEventListener('click', (e) => this.handleSubmit(e, false));

        document.getElementById('submitAndNextBtn').addEventListener('click', (e) => this.handleSubmit(e, true));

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

    },



    setDefaultDate() {

        const today = new Date().toISOString().split('T')[0];

        console.log('Setting default date to:', today);

        document.getElementById('attDate').value = today;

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

            const currentYear = this.state.academicYears.find(y => y.is_current);

            if (currentYear) {

                select.value = currentYear.id;

                console.log('Auto-selected current academic year:', currentYear.year);

                // Trigger load

                select.dispatchEvent(new Event('change'));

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



    async loadSections(academicYearId) {

        const select = document.getElementById('section');

        if (!academicYearId) {

            select.innerHTML = '<option value="">-- Invalid Year --</option>';

            return;

        }

        try {

            // Load only sections allocated to the faculty (or all sections for admins)
            const response = await Api.get(`/academic/faculty-allocated-sections/?academic_year=${academicYearId}`);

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

                // Display with program, year and section info

                const program = sec.course_year_program || sec.program_name || '';

                const year = sec.course_year_name || sec.year_name || '';

                const section = sec.name || '';

                option.textContent = `${program} - ${year} - Section ${Utils.escapeHtml(section)}`;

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

        // Validate filters

        const academicYear = document.getElementById('academicYear').value;

        const section = document.getElementById('section').value;

        const attDate = document.getElementById('attDate').value;



        if (!academicYear || !section || !attDate) {

            this.showAlert('Please select all filters (Academic Year, Section, Date) before loading students', 'danger');

            return;

        }



        this.hideAlert();

        this.showLoading();



        try {

            // Load students

            const studentsResponse = await Api.get(`/student/students/?current_section=${section}&is_active=true`);

            this.state.students = studentsResponse.results || studentsResponse;



            // Check if attendance already exists for this section and date

            const attResponse = await Api.get(`/attendance/?section=${section}&date=${attDate}`);

            const existingAttendance = attResponse.results ? attResponse.results[0] : null;



            if (existingAttendance) {

                this.state.editingId = existingAttendance.id;

                // Fetch detail endpoint to get records

                const detailResponse = await Api.get(`/attendance/${existingAttendance.id}/`);

                if (detailResponse.records) {

                    detailResponse.records.forEach(record => {

                        this.state.records[record.student] = record.status;

                    });

                }

            } else {

                this.state.editingId = null;

                // Default all to present

                this.state.students.forEach(student => {

                    this.state.records[student.id] = 'present';

                });

            }



            this.renderGrid();

        } catch (error) {

            this.showAlert('Failed to load students. ' + (error.data?.detail || 'Please try again.'), 'danger');

        }

    },



    renderGrid() {

        document.getElementById('loadingState').style.display = 'none';

        document.getElementById('attTable').style.display = 'table';

        document.getElementById('submitBtn').style.display = 'inline-flex';

        document.getElementById('submitAndNextBtn').style.display = 'inline-flex';

        document.getElementById('resetBtn').style.display = 'inline-flex';



        const tbody = document.getElementById('studentGrid');



        if (this.state.students.length === 0) {

            tbody.innerHTML = '<tr><td colspan="3" class="text-center text-secondary">No students found in this section</td></tr>';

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

                    <td>

                        <div class="status-btn-group" data-student-id="${student.id}">

                            <button class="status-btn ${status === 'present' ? 'active-present' : ''}" data-status="present">P</button>

                            <button class="status-btn ${status === 'absent' ? 'active-absent' : ''}" data-status="absent">A</button>

                            <button class="status-btn ${status === 'late' ? 'active-late' : ''}" data-status="late">L</button>

                            <button class="status-btn ${status === 'leave' ? 'active-leave' : ''}" data-status="leave">LV</button>

                            <button class="status-btn ${status === 'medical_leave' ? 'active-medical_leave' : ''}" data-status="medical_leave">ML</button>

                        </div>

                    </td>

                </tr>

            `;

        }).join('');



        // Update select all checkboxes

        this.updateSelectAllCheckboxes();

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



        // Update select all checkboxes

        this.updateSelectAllCheckboxes();

    },



    markAllPresent() {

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

    },



    markAllAbsent() {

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

    },



    updateSelectAllCheckboxes() {

        const records = Object.values(this.state.records);

        const hasRecords = records.length > 0;

        const allPresent = hasRecords && records.every(s => s === 'present');

        const allAbsent = hasRecords && records.every(s => s === 'absent');

        document.getElementById('selectAllPresent').checked = allPresent;

        document.getElementById('selectAllAbsent').checked = allAbsent;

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

        this.state.editingId = null;

        document.getElementById('attTable').style.display = 'none';

        document.getElementById('loadingState').style.display = 'block';

        document.getElementById('submitBtn').style.display = 'none';

        document.getElementById('submitAndNextBtn').style.display = 'none';

        document.getElementById('resetBtn').style.display = 'none';

        document.getElementById('selectAllPresent').checked = false;

        document.getElementById('selectAllAbsent').checked = false;

    },



    async handleSubmit(e, saveAndNext) {

        e.preventDefault();



        const academicYear = document.getElementById('academicYear').value;

        const section = document.getElementById('section').value;

        const attDate = document.getElementById('attDate').value;



        // Validate all required fields before saving

        if (!academicYear || !section || !attDate) {

            this.showAlert('Please ensure all fields are selected (Academic Year, Section, Date)', 'danger');

            return;

        }



        // Build records array

        const records = Object.keys(this.state.records).map(studentId => ({

            student: studentId,

            status: this.state.records[studentId]

        }));



        if (records.length === 0) {

            this.showAlert('No attendance records to save', 'danger');

            return;

        }



        const payload = {

            section: section,

            date: attDate,

            academic_year: academicYear,

            records: records

        };



        try {

            const submitBtn = saveAndNext ? document.getElementById('submitAndNextBtn') : document.getElementById('submitBtn');

            const btnText = submitBtn.querySelector('span');

            submitBtn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/attendance/${this.state.editingId}/`, { records: payload.records });

            } else {

                await Api.post('/attendance/', payload);

            }



            this.showSuccessAlert(`Attendance saved successfully! (${records.length} students)`);



            if (saveAndNext) {

                // Move to next working day

                this.moveToNextDay();

            } else {

                // Reload to show it was saved

                setTimeout(() => this.loadStudents(), 1000);

            }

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

            const submitBtn = saveAndNext ? document.getElementById('submitAndNextBtn') : document.getElementById('submitBtn');

            const btnText = submitBtn.querySelector('span');

            submitBtn.disabled = false;

            btnText.textContent = saveAndNext ? 'Save & Next Day' : 'Save Attendance';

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
