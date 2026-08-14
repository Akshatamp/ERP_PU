const Enrollment = {
    state: {
        page: 1,
        search: '',
        statusFilter: '',
        departmentFilter: '',
        academicYearFilter: '',
        languageFilter: '',
        students: [],
        departments: [],
        academicYears: [],
        scienceDepartmentId: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Set max date for DOB and other past dates
        Utils.setMaxDateForPastDates();

        // Show Add button for admins and staff
        if (Auth.hasAnyRole('super_admin', 'admin_staff')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadData();
        this.loadFilters();
    },

    bindEvents() {
        document.getElementById('searchInput').addEventListener('input', (e) => {
            this.state.search = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.statusFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('departmentFilter').addEventListener('change', (e) => {
            this.state.departmentFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {
            this.state.academicYearFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('languageFilter').addEventListener('change', (e) => {
            this.state.languageFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('saveBtn').addEventListener('click', () => this.handleSave());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
    },

    async loadFilters() {
        try {
            const [deptResp, yearResp] = await Promise.all([
                Api.get('/academic/departments/'),
                Api.get('/academic/academic-years/')
            ]);

            this.state.departments = deptResp.results || deptResp;
            this.state.academicYears = yearResp.results || yearResp;

            this.populateFilters();
        } catch (error) {
            console.error('Failed to load filters:', error);
        }
    },

    populateFilters() {
        const deptSelect = document.getElementById('departmentFilter');
        const yearSelect = document.getElementById('academicYearFilter');

        // Find Science department
        const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
        if (scienceDept) {
            this.state.scienceDepartmentId = scienceDept.id;
            this.state.departmentFilter = scienceDept.id;
        }

        deptSelect.innerHTML = '<option value="">All Departments</option>';
        this.state.departments.forEach(dept => {
            deptSelect.innerHTML += `<option value="${dept.id}">${dept.name}</option>`;
        });

        // Set Science as default
        if (scienceDept) {
            deptSelect.value = scienceDept.id;
        }

        yearSelect.innerHTML = '<option value="">All Academic Years</option>';
        this.state.academicYears.forEach(sem => {
            yearSelect.innerHTML += `<option value="${year.id}">${year.year}</option>`;
        });
    },

    async loadData() {
        try {
            Utils.showLoading('studentsTable');

            const params = {
                page: this.state.page,
                search: this.state.search,
                status: this.state.statusFilter,
                department: this.state.departmentFilter,
                academic_year: this.state.academicYearFilter,
                language: this.state.languageFilter
            };

            const response = await Api.get('/student/students/', params);
            this.state.students = response.results || response;
            this.renderTable();
        } catch (error) {
            console.error('Failed to load students:', error);
            Utils.showError('studentsTable', 'Failed to load students. Please try again.');
        }
    },

    renderTable() {
        const tbody = document.getElementById('studentsTableBody');
        if (!tbody) return;

        if (!this.state.students || this.state.students.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center">No students found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.students.map(student => `
            <tr>
                <td>${Utils.escapeHtml(student.student_id)}</td>
                <td>${Utils.escapeHtml(student.full_name || student.first_name + ' ' + student.last_name || '-')}</td>
                <td>${Utils.escapeHtml(student.department_name || '-')}</td>
                <td>${Utils.escapeHtml(student.program_short_name || student.program_name || '-')}</td>
                <td>${Utils.escapeHtml(student.academic_year_year || '-')}</td>
                <td><span class="badge badge-${student.status}">${Utils.escapeHtml(student.status || '-')}</span></td>
                <td>${Utils.formatDate(student.admission_date)}</td>
                <td>${Utils.escapeHtml(student.admission_type || '-')}</td>
                
            </tr>
        `).join('');
    },

    async openModal(id = null) {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        this.state.editingId = id;
        const modal = document.getElementById('studentModal');
        const form = document.getElementById('studentForm');

        // Populate dropdowns
        await this.populateModalDropdowns();

        if (id) {
            // Load student data for editing
            try {
                const student = await Api.get(`/student/students/${id}/`);
                document.getElementById('student_id').value = student.student_id || '';
                document.getElementById('roll_number').value = student.roll_number || '';
                document.getElementById('department').value = student.department || '';
                document.getElementById('program').value = student.program || '';
                document.getElementById('current_semester').value = student.current_Year || '';
                document.getElementById('current_section').value = student.current_section || '';
                document.getElementById('admission_date').value = student.admission_date || '';
                document.getElementById('admission_type').value = student.admission_type || '';
                document.getElementById('date_of_birth').value = student.date_of_birth || '';
                document.getElementById('gender').value = student.gender || '';
                document.getElementById('status').value = student.status || '';
                document.getElementById('is_active').checked = student.is_active;
            } catch (error) {
                console.error('Failed to load student:', error);
                Utils.showToast('Failed to load student data', 'danger');
                return;
            }
        } else {
            form.reset();
        }

        modal.style.display = 'block';
    },

    async populateModalDropdowns() {
        const results = await Promise.allSettled([
            Api.get('/academic/departments/'),
            Api.get('/academic/programs/'),
            Api.get('/academic/course-years/'),
            Api.get('/academic/sections/')
        ]);

        const [deptResult, progResult, semResult, secResult] = results;

        // Department dropdown
        if (deptResult.status === 'fulfilled') {
            const departments = deptResult.value.results || deptResult.value;
            const deptSelect = document.getElementById('department');
            deptSelect.innerHTML = '<option value="">Select Department</option>';
            departments.forEach(dept => {
                deptSelect.innerHTML += `<option value="${dept.id}">${dept.name}</option>`;
            });
        } else {
            console.error('Failed to load departments:', deptResult.reason);
        }

        // Program dropdown
        if (progResult.status === 'fulfilled') {
            const programs = progResult.value.results || progResult.value;
            const progSelect = document.getElementById('program');
            progSelect.innerHTML = '<option value="">Select Program</option>';
            programs.forEach(prog => {
                progSelect.innerHTML += `<option value="${prog.id}">${prog.short_name}</option>`;
            });
        } else {
            console.error('Failed to load programs:', progResult.reason);
        }

        // Year dropdown
        if (semResult.status === 'fulfilled') {
            const semesters = semResult.value.results || semResult.value;
            const semSelect = document.getElementById('current_semester');
            semSelect.innerHTML = '<option value="">Select Year</option>';
            semesters.forEach(sem => {
                semSelect.innerHTML += `<option value="${sem.id}">${sem.name}</option>`;
            });
        } else {
            console.error('Failed to load years:', semResult.reason);
        }

        // Section dropdown
        if (secResult.status === 'fulfilled') {
            const sections = secResult.value.results || secResult.value;
            const secSelect = document.getElementById('current_section');
            secSelect.innerHTML = '<option value="">Select Section</option>';
            sections.forEach(sec => {
                secSelect.innerHTML += `<option value="${sec.id}">${sec.name}</option>`;
            });
        } else {
            console.error('Failed to load sections:', secResult.reason);
        }
    },

    closeModal() {
        document.getElementById('studentModal').style.display = 'none';
        this.state.editingId = null;
    },

    async handleSave() {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        const formData = {
            student_id: document.getElementById('student_id').value,
            roll_number: document.getElementById('roll_number').value,
            department: document.getElementById('department').value,
            program: document.getElementById('program').value,
            current_semester: document.getElementById('current_semester').value,
            current_section: document.getElementById('current_section').value,
            admission_date: document.getElementById('admission_date').value,
            admission_type: document.getElementById('admission_type').value,
            date_of_birth: document.getElementById('date_of_birth').value,
            gender: document.getElementById('gender').value,
            status: document.getElementById('status').value,
            is_active: document.getElementById('is_active').checked
        };

        try {
            if (this.state.editingId) {
                await Api.put(`/student/students/${this.state.editingId}/`, formData);
                Utils.showToast('Student updated successfully', 'success');
            } else {
                await Api.post('/student/students/', formData);
                Utils.showToast('Student created successfully', 'success');
            }

            this.closeModal();
            this.loadData();
        } catch (error) {
            console.error('Failed to save student:', error);
            Utils.showToast('Failed to save student. Please check the form.', 'danger');
        }
    },

    async handleDelete(id) {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        if (!confirm('Are you sure you want to delete this student?')) {
            return;
        }

        try {
            await Api.delete(`/student/students/${id}/`);
            Utils.showToast('Student deleted successfully', 'success');
            this.loadData();
        } catch (error) {
            console.error('Failed to delete student:', error);
            Utils.showToast('Failed to delete student', 'danger');
        }
    }
};
