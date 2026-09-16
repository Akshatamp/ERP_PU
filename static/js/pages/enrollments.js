/**
 * Student Enrollment Management
 * Handles enrollment sessions and student enrollment operations
 */

const Enrollment = {
    sessionsUrl: '/enrollment/sessions/',
    enrollmentsUrl: '/enrollment/enrollments/',
    studentsUrl: '/student/students/',
    pendingStudents: [],
    enrolledStudents: [],
    sessions: [],
    selectedPendingIds: [],
    currentTab: 'pending',
    scienceDepartmentId: null,
    languageFilter: '',
    enrolledLanguageFilter: '',
    freshNotificationIds: [],

    init() {
        this.setupEventListeners();
        this.loadDepartments();
        this.loadAcademicYears();
        this.loadSessions();
        this.loadData();
        this.checkPermissions();
    },

    checkPermissions() {
        const role = localStorage.getItem('userRole');
        if (role === 'super_admin' || role === 'admin_staff' || role === 'principal') {
            document.getElementById('addSessionBtn').style.display = 'block-flex';
        }
    },

    setupEventListeners() {
        // Tab navigation
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const tab = e.target.dataset.tab;
                this.switchTab(tab);
            });
        });

        // Pending students filters
        document.getElementById('pendingSearchInput').addEventListener('input', (e) => {
            this.filterPendingStudents(e.target.value);
        });

        document.getElementById('departmentFilter').addEventListener('change', (e) => {
            this.filterPendingStudentsByDepartment(e.target.value);
        });

        document.getElementById('programFilter').addEventListener('change', (e) => {
            this.filterPendingStudentsByProgram(e.target.value);
        });

        document.getElementById('languageFilter').addEventListener('change', (e) => {
            this.languageFilter = e.target.value;
            this.loadPendingStudents();
        });

        document.getElementById('enrolledLanguageFilter').addEventListener('change', (e) => {
            this.enrolledLanguageFilter = e.target.value;
            this.loadEnrolledStudents();
        });

        // Select all pending
        document.getElementById('selectAllPending').addEventListener('change', (e) => {
            this.selectedPendingIds = e.target.checked ?
                this.pendingStudents.map(s => s.id) : [];
            this.updatePendingBulkActions();
            this.renderPendingStudents();
        });

        // Enroll selected button
        document.getElementById('enrollSelectedBtn').addEventListener('click', () => {
            this.openEnrollModal();
        });

        // Fresh-enrollment WhatsApp send button
        document.getElementById('enrollmentWhatsAppBtn').addEventListener('click', () => {
            this.sendFreshWhatsApp();
        });

        // Confirm enrollment button
        document.getElementById('confirmEnrollBtn').addEventListener('click', () => {
            this.enrollStudents();
        });

        // Add session button
        document.getElementById('addSessionBtn').addEventListener('click', () => {
            this.openSessionModal();
        });

        // Save session button
        document.getElementById('saveSessionBtn').addEventListener('click', () => {
            this.saveSession();
        });

        // Session form program change
        document.getElementById('session_program').addEventListener('change', (e) => {
            this.loadSemestersForProgram(e.target.value);
        });
    },

    switchTab(tab) {
        this.currentTab = tab;

        // Update tab buttons
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.tab === tab);
        });

        // Update tab content
        document.querySelectorAll('.tab-content').forEach(content => {
            content.classList.remove('active');
        });
        document.getElementById(`${tab}-tab`).classList.add('active');
    },

    async loadDepartments() {
        try {
            const data = await Api.get('/academic/departments/');
            const departments = data.results || data;

            // Find Science department
            const scienceDept = departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.scienceDepartmentId = scienceDept.id;
            }

            const select = document.getElementById('departmentFilter');
            const formSelect = document.getElementById('session_department');

            select.innerHTML = '<option value="">All Departments</option>';
            departments.forEach(dept => {
                select.innerHTML += `<option value="${dept.id}">${dept.name}</option>`;
            });

            // Set Science as default
            if (scienceDept) {
                select.value = scienceDept.id;
            }
        } catch (error) {
            console.error('Failed to load departments:', error);
        }
    },

    async loadAcademicYears() {
        try {
            const data = await Api.get('/academic/academic-years/');

            const select = document.getElementById('session_academic_year');
            select.innerHTML = '<option value="">Select Academic Year</option>';

            (data.results || data).forEach(sem => {
                select.innerHTML += `<option value="${year.id}">${year.year}</option>`;
            });
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },

    async loadSessions() {
        try {
            const data = await Api.get(this.sessionsUrl);

            this.sessions = data.results || data || [];

            // Populate session dropdowns
            const enrolledFilter = document.getElementById('enrolledSessionFilter');
            const enrollSessionSelect = document.getElementById('enrollSessionSelect');

            enrolledFilter.innerHTML = '<option value="">All Sessions</option>';
            enrollSessionSelect.innerHTML = '<option value="">Select Session</option>';

            this.sessions.filter(s => s.status === 'active').forEach(session => {
                const option = `<option value="${session.id}">${session.program_short_name} - ${session.semester_name}</option>`;
                enrollSessionSelect.innerHTML += option;
            });

            this.sessions.forEach(session => {
                enrolledFilter.innerHTML += `<option value="${session.id}">${session.program_short_name} - ${session.semester_name}</option>`;
            });

            this.renderSessions();
        } catch (error) {
            console.error('Failed to load sessions:', error);
        }
    },

    async loadPrograms(departmentId = null) {
        try {
            let url = '/academic/programs/';
            if (departmentId) {
                url += `?department=${departmentId}`;
            }

            const data = await Api.get(url);

            const select = document.getElementById('programFilter');
            const sessionSelect = document.getElementById('session_program');

            select.innerHTML = '<option value="">All Programs</option>';
            sessionSelect.innerHTML = '<option value="">Select Program</option>';

            (data.results || data).forEach(program => {
                const option = `<option value="${program.id}">${program.short_name} - ${program.name}</option>`;
                select.innerHTML += option;
                sessionSelect.innerHTML += option;
            });
        } catch (error) {
            console.error('Failed to load programs:', error);
        }
    },

    async loadSemestersForProgram(programId) {
        try {
            const data = await Api.get(`/academic/semesters/?program=${programId}`);

            const select = document.getElementById('session_course_semester');
            select.innerHTML = '<option value="">Select Year</option>';

            (data.results || data).forEach(sem => {
                select.innerHTML += `<option value="${semester.id}">${semester.name}</option>`;
            });
        } catch (error) {
            console.error('Failed to load years:', error);
        }
    },

    async loadData() {
        // Load pending students (status = 'admitted')
        this.loadPendingStudents();
        // Load enrolled students
        this.loadEnrolledStudents();
    },

    async loadPendingStudents() {
        try {
            const params = {
                status: 'admitted',
                is_active: true
            };
            if (this.languageFilter) params.language = this.languageFilter;

            const data = await Api.get(`${this.studentsUrl}`, params);

            this.pendingStudents = data.results || data || [];
            this.renderPendingStudents();
        } catch (error) {
            console.error('Failed to load pending students:', error);
            document.getElementById('pending-table-body').innerHTML =
                '<tr><td colspan="7" class="text-center text-danger">Failed to load data</td></tr>';
        }
    },

    async loadEnrolledStudents() {
        try {
            const params = {};
            if (this.enrolledLanguageFilter) params.language = this.enrolledLanguageFilter;

            const data = await Api.get(this.enrollmentsUrl, params);

            this.enrolledStudents = data.results || data || [];
            this.renderEnrolledStudents();
        } catch (error) {
            console.error('Failed to load enrolled students:', error);
            document.getElementById('enrolled-table-body').innerHTML =
                '<tr><td colspan="8" class="text-center text-danger">Failed to load data</td></tr>';
        }
    },

    renderPendingStudents() {
        const tbody = document.getElementById('pending-table-body');

        if (this.pendingStudents.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center">No pending students found</td></tr>';
            return;
        }

        tbody.innerHTML = this.pendingStudents.map(student => {
            const isSelected = this.selectedPendingIds.includes(student.id);

            return `
                <tr>
                    <td>
                        <input type="checkbox" class="pending-checkbox"
                               data-id="${student.id}" ${isSelected ? 'checked' : ''}
                               onchange="Enrollment.togglePendingSelection(${student.id}, this.checked)">
                    </td>
                    <td><strong>${this.escapeHtml(student.student_id)}</strong></td>
                    <td>${this.escapeHtml(student.full_name || `${student.first_name || ''} ${student.last_name || ''}`)}</td>
                    <td>${this.escapeHtml(student.department_name || '-')}</td>
                    <td>${this.escapeHtml(student.program_short_name || '-')}</td>
                    <td><span class="badge badge-info">${student.status || 'Admitted'}</span></td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="Enrollment.enrollSingleStudent(${student.id})">
                            <i class="fas fa-user-plus"></i> Enroll
                        </button>
                    </td>
                </tr>
            `;
        }).join('');

        this.updatePendingBulkActions();
    },

    renderEnrolledStudents() {
        const tbody = document.getElementById('enrolled-table-body');

        if (this.enrolledStudents.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center">No enrolled students found</td></tr>';
            return;
        }

        tbody.innerHTML = this.enrolledStudents.map(enrollment => {
            const statusClass = this.getStatusClass(enrollment.status);

            return `
                <tr>
                    <td><strong>${this.escapeHtml(enrollment.student_id)}</strong></td>
                    <td>${this.escapeHtml(enrollment.student_name)}</td>
                    <td>${this.escapeHtml(enrollment.session_name || '-')}</td>
                    <td>${this.escapeHtml(enrollment.program_name || '-')}</td>
                    <td>${this.escapeHtml(enrollment.semester_name || '-')}</td>
                    <td><span class="badge ${statusClass}">${enrollment.status_display || enrollment.status}</span></td>
                    <td>${this.formatDate(enrollment.enrolled_at)}</td>
                    <td>
                        <button class="btn btn-sm btn-info" onclick="Enrollment.viewEnrollmentDetails(${enrollment.id})">
                            <i class="fas fa-eye"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    renderSessions() {
        const tbody = document.getElementById('sessions-table-body');

        if (this.sessions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center">No enrollment sessions found</td></tr>';
            return;
        }

        tbody.innerHTML = this.sessions.map(session => {
            const statusClass = this.getStatusClass(session.status);

            return `
                <tr>
                    <td>${this.escapeHtml(session.program_short_name)} - ${this.escapeHtml(session.semester_name)}</td>
                    <td>${this.escapeHtml(session.program_short_name)}</td>
                    <td>${this.escapeHtml(session.semester_name)}</td>
                    <td>${this.escapeHtml(session.academic_year_name || '-')}</td>
                    <td>
                        <div class="text-sm">${this.formatDate(session.start_date)}</div>
                        <div class="text-sm text-secondary">to ${this.formatDate(session.end_date)}</div>
                    </td>
                    <td><strong>${session.enrolled_count || 0}</strong></td>
                    <td><span class="badge ${statusClass}">${session.status_display || session.status}</span></td>
                    <td>
                        <button class="btn btn-sm btn-primary js-admin-only" onclick="Enrollment.editSession(${session.id})" style="display: none;">
                            <i class="fas fa-edit"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join('');

        // Show admin-only buttons
        const role = localStorage.getItem('userRole');
        if (role === 'super_admin' || role === 'admin_staff' || role === 'principal') {
            document.querySelectorAll('.js-admin-only').forEach(btn => btn.style.display = 'inline-flex');
        }
    },

    togglePendingSelection(id, checked) {
        if (checked) {
            if (!this.selectedPendingIds.includes(id)) {
                this.selectedPendingIds.push(id);
            }
        } else {
            this.selectedPendingIds = this.selectedPendingIds.filter(sid => sid !== id);
        }
        this.updatePendingBulkActions();
    },

    updatePendingBulkActions() {
        const bulkBar = document.getElementById('pendingBulkActions');
        const countSpan = document.getElementById('pendingSelectedCount');
        const selectAllCheckbox = document.getElementById('selectAllPending');

        countSpan.textContent = this.selectedPendingIds.length;

        if (this.selectedPendingIds.length > 0) {
            bulkBar.style.display = 'flex';
        } else {
            bulkBar.style.display = 'none';
        }

        selectAllCheckbox.checked = this.selectedPendingIds.length === this.pendingStudents.length;
    },

    openSessionModal(id = null) {
        const modal = document.getElementById('sessionModal');
        const title = document.getElementById('sessionModalTitle');
        const form = document.getElementById('sessionForm');

        form.reset();
        document.getElementById('sessionForm').dataset.id = '';

        if (id) {
            title.textContent = 'Edit Enrollment Session';
            this.loadSessionData(id);
        } else {
            title.textContent = 'New Enrollment Session';
        }

        modal.style.display = 'flex';
    },

    closeSessionModal() {
        document.getElementById('sessionModal').style.display = 'none';
    },

    async loadSessionData(id) {
        try {
            const session = await Api.get(`${this.sessionsUrl}${id}/`);

            document.getElementById('sessionForm').dataset.id = id;
            document.getElementById('session_academic_year').value = session.academic_year || '';
            document.getElementById('session_program').value = session.program || '';
            await this.loadSemestersForProgram(session.program);
            document.getElementById('session_course_semester').value = session.course_semester || '';
            document.getElementById('session_start_date').value = session.start_date || '';
            document.getElementById('session_end_date').value = session.end_date || '';
            document.getElementById('session_status').value = session.status || 'upcoming';
        } catch (error) {
            console.error('Failed to load session:', error);
        }
    },

    async saveSession() {
        const form = document.getElementById('sessionForm');
        const id = form.dataset.id;
        const isEdit = !!id;

        const data = {
            academic_year: parseInt(document.getElementById('session_academic_year').value),
            program: parseInt(document.getElementById('session_program').value),
            course_semester: parseInt(document.getElementById('session_course_semester').value),
            start_date: document.getElementById('session_start_date').value,
            end_date: document.getElementById('session_end_date').value,
            status: document.getElementById('session_status').value
        };

        if (!data.academic_year || !data.program || !data.course_semester ||
            !data.start_date || !data.end_date) {
            alert('Please fill all required fields');
            return;
        }

        try {
            const url = isEdit ? `${this.sessionsUrl}${id}/` : this.sessionsUrl;
            if (isEdit) {
                await Api.put(url, data);
            } else {
                await Api.post(url, data);
            }
            this.closeSessionModal();
            this.loadSessions();
            this.showAlert(isEdit ? 'Session updated successfully' : 'Session created successfully');
        } catch (error) {
            console.error('Failed to save session:', error);
            alert('Failed to save session');
        }
    },

    editSession(id) {
        this.openSessionModal(id);
    },

    openEnrollModal() {
        const count = this.selectedPendingIds.length;
        document.getElementById('enrollCount').textContent = count;
        document.getElementById('enrollModal').style.display = 'flex';
    },

    closeEnrollModal() {
        document.getElementById('enrollModal').style.display = 'none';
    },

    async enrollStudents() {
        const sessionId = document.getElementById('enrollSessionSelect').value;
        const remarks = document.getElementById('enrollRemarks').value;

        if (!sessionId) {
            alert('Please select an enrollment session');
            return;
        }

        try {
            const data = await Api.post('/enrollment/enroll-student/', {
                session_id: parseInt(sessionId),
                student_ids: this.selectedPendingIds,
                remarks: remarks
            });

            this.closeEnrollModal();
            this.selectedPendingIds = [];
            this.loadData();
            this.loadSessions();
            this.setFreshNotificationIds(data.notification_ids || []);
            this.showAlert(`Successfully enrolled ${data.enrolled_count} students`);
        } catch (error) {
            console.error('Failed to enroll:', error);
            alert('Failed to enroll students');
        }
    },

    async enrollSingleStudent(studentId) {
        // Find active session for this student's program
        const student = this.pendingStudents.find(s => s.id === studentId);
        if (!student) return;

        const activeSession = this.sessions.find(s =>
            s.status === 'active' && s.program === student.program
        );

        if (!activeSession) {
            alert('No active enrollment session found for this student\'s program');
            return;
        }

        try {
            const data = await Api.post('/enrollment/enroll-student/', {
                session_id: activeSession.id,
                student_ids: [studentId],
                remarks: ''
            });

            this.loadData();
            this.loadSessions();
            this.setFreshNotificationIds(data.notification_ids || []);
            this.showAlert('Student enrolled successfully');
        } catch (error) {
            console.error('Failed to enroll:', error);
            alert('Failed to enroll student');
        }
    },

    setFreshNotificationIds(ids) {
        this.freshNotificationIds = Array.isArray(ids) ? ids.filter(Boolean) : [];
        const bar = document.getElementById('enrollmentWhatsAppBar');
        if (!bar) return;
        const count = this.freshNotificationIds.length;
        document.getElementById('enrollmentWhatsAppCount').textContent = count;
        bar.style.display = count > 0 ? 'flex' : 'none';
    },

    async sendFreshWhatsApp() {
        const ids = this.freshNotificationIds.slice();
        if (ids.length === 0) {
            this.setFreshNotificationIds([]);
            return;
        }

        let sent = 0;
        let failed = 0;
        const errors = [];
        for (const id of ids) {
            try {
                const res = await Api.post(`/notifications/${id}/send-whatsapp/`);
                if (res && (res.sent || res.message)) {
                    sent += res.sent || 1;
                } else {
                    failed += 1;
                }
            } catch (error) {
                failed += 1;
                errors.push(error?.data?.error || error?.detail || 'send failed');
            }
        }

        this.setFreshNotificationIds([]);
        if (failed === 0) {
            alert(`Enrollment WhatsApp sent to ${sent} recipient(s).`);
        } else {
            alert(`${sent} sent, ${failed} failed. ${errors.join('; ')}`);
        }
    },

    viewEnrollmentDetails(enrollmentId) {
        console.log('View enrollment details:', enrollmentId);
        alert(`Enrollment ID: ${enrollmentId}`);
    },

    filterPendingStudents(searchTerm) {
        if (!searchTerm) {
            this.renderPendingStudents();
            return;
        }

        const filtered = this.pendingStudents.filter(student =>
            student.student_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
            (student.full_name && student.full_name.toLowerCase().includes(searchTerm.toLowerCase())) ||
            (student.first_name && student.first_name.toLowerCase().includes(searchTerm.toLowerCase())) ||
            (student.last_name && student.last_name.toLowerCase().includes(searchTerm.toLowerCase()))
        );

        this.renderFilteredPendingStudents(filtered);
    },

    filterPendingStudentsByDepartment(departmentId) {
        if (!departmentId) {
            this.renderPendingStudents();
            return;
        }

        const filtered = this.pendingStudents.filter(student => student.department == departmentId);
        this.renderFilteredPendingStudents(filtered);
    },

    filterPendingStudentsByProgram(programId) {
        if (!programId) {
            this.renderPendingStudents();
            return;
        }

        const filtered = this.pendingStudents.filter(student => student.program == programId);
        this.renderFilteredPendingStudents(filtered);
    },

    renderFilteredPendingStudents(students) {
        const tbody = document.getElementById('pending-table-body');

        if (students.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center">No students found matching the filters</td></tr>';
            return;
        }

        // Use the same rendering logic as renderPendingStudents
        tbody.innerHTML = students.map(student => {
            const isSelected = this.selectedPendingIds.includes(student.id);

            return `
                <tr>
                    <td>
                        <input type="checkbox" class="pending-checkbox"
                               data-id="${student.id}" ${isSelected ? 'checked' : ''}
                               onchange="Enrollment.togglePendingSelection(${student.id}, this.checked)">
                    </td>
                    <td><strong>${this.escapeHtml(student.student_id)}</strong></td>
                    <td>${this.escapeHtml(student.full_name || `${student.first_name || ''} ${student.last_name || ''}`)}</td>
                    <td>${this.escapeHtml(student.department_name || '-')}</td>
                    <td>${this.escapeHtml(student.program_short_name || '-')}</td>
                    <td><span class="badge badge-info">${student.status || 'Admitted'}</span></td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="Enrollment.enrollSingleStudent(${student.id})">
                            <i class="fas fa-user-plus"></i> Enroll
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    getStatusClass(status) {
        const classes = {
            'upcoming': 'badge-info',
            'active': 'badge-success',
            'closed': 'badge-secondary',
            'enrolled': 'badge-success',
            'dropped': 'badge-warning',
            'completed': 'badge-primary'
        };
        return classes[status] || 'badge-secondary';
    },

    formatDate(dateStr) {
        if (!dateStr) return '-';
        const date = new Date(dateStr);
        return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },

    showAlert(message) {
        console.log(message);
    }
};
