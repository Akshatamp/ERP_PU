const Admissions = {

    state: {
        page: 1,
        search: '',
        statusFilter: '',
        fromDate: '',
        toDate: '',
        admissions: [],
        departments: [],
        programs: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Show Add button for admins and staff
        if (Auth.hasAnyRole('super_admin', 'admin_staff')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
            // Show admin-only buttons
            document.querySelectorAll('.js-admin-only').forEach(btn => {
                btn.style.display = 'inline-flex';
            });
        } else {
            // Hide admin-only buttons
            document.querySelectorAll('.js-admin-only').forEach(btn => {
                btn.style.display = 'none';
            });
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

        document.getElementById('fromDate').addEventListener('change', (e) => {
            this.state.fromDate = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('toDate').addEventListener('change', (e) => {
            this.state.toDate = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('resetFilters').addEventListener('click', () => {
            this.state = { page: 1, search: '', statusFilter: '', fromDate: '', toDate: '' };
            document.getElementById('searchInput').value = '';
            document.getElementById('statusFilter').value = '';
            document.getElementById('fromDate').value = '';
            document.getElementById('toDate').value = '';
            this.loadData();
        });

        document.getElementById('saveBtn').addEventListener('click', () => this.handleSave());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
    },

    async loadFilters() {
        try {
            const [deptResp, progResp] = await Promise.all([
                Api.get('/academic/departments/'),
                Api.get('/academic/programs/')
            ]);

            this.state.departments = deptResp.results || deptResp;
            this.state.programs = progResp.results || progResp;
        } catch (error) {
            console.error('Failed to load filters:', error);
        }
    },

    async loadData() {
        Utils.showLoading('table-body');

        try {
            const params = {
                page: this.state.page,
                search: this.state.search,
                status: this.state.statusFilter,
                admission_date__gte: this.state.fromDate,
                admission_date__lte: this.state.toDate
            };

            const response = await Api.get('/student/students/', params);
            this.state.admissions = response.results || response;
            this.renderTable();
            document.getElementById('total-count').textContent = response.count || 0;

        } catch (error) {
            console.error('Failed to load admissions:', error);
            Utils.showError('table-body', 'Failed to load admissions. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());
        }
    },

    renderTable() {
        const tbody = document.getElementById('table-body');

        if (!this.state.admissions || this.state.admissions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9" class="text-center">No admissions found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.admissions.map(item => `
            <tr>
                <td>${Utils.escapeHtml(item.student_id || 'N/A')}</td>
                <td>${Utils.escapeHtml(item.user?.full_name || 'N/A')}</td>
                <td>${Utils.escapeHtml(item.user?.email || 'N/A')}</td>
                <td>${Utils.escapeHtml(item.program_short_name || 'N/A')}</td>
                <td>${Utils.escapeHtml(item.department_name || 'N/A')}</td>
                <td>${Utils.formatDate(item.admission_date)}</td>
                <td>${Utils.capitalize(item.admission_type || 'N/A')}</td>
                <td>${Utils.getStatusBadge(item.status)}</td>
                <td>
                    ${Auth.hasAnyRole('super_admin', 'admin_staff') ? `
                        <button class="btn btn-sm btn-primary" onclick="Admissions.openModal(${item.id})">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="Admissions.handleDelete(${item.id})">
                            <i class="fas fa-trash"></i>
                        </button>
                    ` : ''}
                </td>
            </tr>
        `).join('');
    },

    async openModal(id = null) {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        this.state.editingId = id;
        const modal = document.getElementById('admissionModal');
        const form = document.getElementById('admissionForm');

        // Populate dropdowns
        await this.populateModalDropdowns();

        if (id) {
            // Load student data for editing
            try {
                const student = await Api.get(`/student/students/${id}/`);
                document.getElementById('student_id').value = student.student_id || '';
                document.getElementById('department').value = student.department || '';
                document.getElementById('program').value = student.program || '';
                document.getElementById('admission_date').value = student.admission_date || '';
                document.getElementById('admission_type').value = student.admission_type || '';
                document.getElementById('status').value = student.status || '';
            } catch (error) {
                console.error('Failed to load student:', error);
                Utils.showToast('Failed to load admission data', 'danger');
                return;
            }
        } else {
            form.reset();
        }

        modal.style.display = 'block';
    },

    async populateModalDropdowns() {
        try {
            const departments = this.state.departments;
            const programs = this.state.programs;

            // Department dropdown
            const deptSelect = document.getElementById('department');
            deptSelect.innerHTML = '<option value="">Select Department</option>';
            departments.forEach(dept => {
                deptSelect.innerHTML += `<option value="${dept.id}">${dept.name}</option>`;
            });

            // Program dropdown
            const progSelect = document.getElementById('program');
            progSelect.innerHTML = '<option value="">Select Program</option>';
            programs.forEach(prog => {
                progSelect.innerHTML += `<option value="${prog.id}">${prog.short_name}</option>`;
            });
        } catch (error) {
            console.error('Failed to load dropdown data:', error);
        }
    },

    closeModal() {
        document.getElementById('admissionModal').style.display = 'none';
        this.state.editingId = null;
    },

    async handleSave() {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        const formData = {
            student_id: document.getElementById('student_id').value,
            department: document.getElementById('department').value,
            program: document.getElementById('program').value,
            admission_date: document.getElementById('admission_date').value,
            admission_type: document.getElementById('admission_type').value,
            status: document.getElementById('status').value
        };

        try {
            if (this.state.editingId) {
                await Api.put(`/student/students/${this.state.editingId}/`, formData);
                Utils.showToast('Admission updated successfully', 'success');
            } else {
                await Api.post('/student/students/', formData);
                Utils.showToast('Admission created successfully', 'success');
            }

            this.closeModal();
            this.loadData();
        } catch (error) {
            console.error('Failed to save admission:', error);
            Utils.showToast('Failed to save admission. Please check the form.', 'danger');
        }
    },

    async handleDelete(id) {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        if (!confirm('Are you sure you want to delete this admission?')) {
            return;
        }

        try {
            await Api.delete(`/student/students/${id}/`);
            Utils.showToast('Admission deleted successfully', 'success');
            this.loadData();
        } catch (error) {
            console.error('Failed to delete admission:', error);
            Utils.showToast('Failed to delete admission', 'danger');
        }
    }
};

document.addEventListener('DOMContentLoaded', () => Admissions.init());

