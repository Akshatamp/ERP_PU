const Designations = {
    state: {
        designations: [],
        departments: [],
        editingId: null
    },

    init() {
        if (!Auth.requireAuth()) return;
        this.bindEvents();
        this.loadDepartments();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('addDesignationBtn').addEventListener('click', () => this.openModal());
        document.getElementById('designationSubmitBtn').addEventListener('click', (e) => {
            e.preventDefault();
            this.handleSubmit();
        });

        // Filters
        document.getElementById('deptFilter').addEventListener('change', () => this.loadData());
        document.getElementById('statusFilter').addEventListener('change', () => this.loadData());
    },

    async loadDepartments() {
        try {
            const response = await Api.get('/academic/departments/');
            this.state.departments = response.results || response;

            // Populate department selects
            const populateSelect = (selectId) => {
                const select = document.getElementById(selectId);
                if (!select) return;
                select.innerHTML = '<option value="">General (All Departments)</option>';
                this.state.departments.forEach(dept => {
                    const option = document.createElement('option');
                    option.value = dept.id;
                    option.textContent = dept.name;
                    select.appendChild(option);
                });
            };

            populateSelect('designationDept');
            populateSelect('deptFilter');
        } catch (error) {
            console.error('Failed to load departments:', error);
        }
    },

    async loadData() {
        try {
            const params = {};
            const deptFilter = document.getElementById('deptFilter').value;
            const statusFilter = document.getElementById('statusFilter').value;

            if (deptFilter) params.department = deptFilter;
            if (statusFilter !== '') params.is_active = statusFilter === 'true';

            const response = await Api.get('/hr/designations/', params);
            this.state.designations = response.results || response;
            this.renderTable();
        } catch (error) {
            console.error('Failed to load designations:', error);
            Utils.showError('designationsTableBody', 'Failed to load designations');
        }
    },

    renderTable() {
        const tbody = document.getElementById('designationsTableBody');
        if (!this.state.designations.length) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No designations found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.designations.map(d => `
            <tr>
                <td><span class="badge badge-info">${Utils.escapeHtml(d.code)}</span></td>
                <td><strong>${Utils.escapeHtml(d.title)}</strong></td>
                <td>${d.department ? Utils.escapeHtml(d.department.name) : '<span class="text-secondary">General</span>'}</td>
                <td>₹${(d.min_salary || 0).toLocaleString()} - ₹${(d.max_salary || 0).toLocaleString()}</td>
                <td>${Utils.getStatusBadge(d.is_active ? 'active' : 'inactive')}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="Designations.edit(${d.id})" ${!Auth.hasAnyRole('super_admin', 'admin_staff', 'hr_manager') ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>
                </td>
            </tr>
        `).join('');
    },

    openModal(id = null) {
        this.state.editingId = id;
        const modal = document.getElementById('designationModal');
        const title = document.getElementById('designationModalTitle');

        title.textContent = id ? 'Edit Designation' : 'Add Designation';

        if (id) {
            const designation = this.state.designations.find(d => d.id === id);
            if (designation) {
                document.getElementById('designationId').value = designation.id;
                document.getElementById('designationCode').value = designation.code;
                document.getElementById('designationTitle').value = designation.title;
                document.getElementById('designationDept').value = designation.department?.id || '';
                document.getElementById('designationStatus').value = designation.is_active ? 'true' : 'false';
                document.getElementById('designationMinSalary').value = designation.min_salary || '';
                document.getElementById('designationMaxSalary').value = designation.max_salary || '';
                document.getElementById('designationDescription').value = designation.description || '';
            }
        } else {
            document.getElementById('designationForm').reset();
            document.getElementById('designationId').value = '';
            document.getElementById('designationStatus').value = 'true';
        }

        this.clearErrors();
        modal.classList.add('active');
    },

    edit(id) {
        this.openModal(id);
    },

    async handleSubmit() {
        this.clearErrors();

        const formData = {
            code: document.getElementById('designationCode').value.trim(),
            title: document.getElementById('designationTitle').value.trim(),
            department: document.getElementById('designationDept').value || null,
            is_active: document.getElementById('designationStatus').value === 'true',
            min_salary: parseFloat(document.getElementById('designationMinSalary').value) || 0,
            max_salary: parseFloat(document.getElementById('designationMaxSalary').value) || 0,
            description: document.getElementById('designationDescription').value.trim()
        };

        // Validation
        if (!formData.code) {
            this.showError('designationCode', 'Code is required');
            return;
        }
        if (!formData.title) {
            this.showError('designationTitle', 'Title is required');
            return;
        }
        if (formData.min_salary < 0) {
            this.showError('designationMinSalary', 'Minimum salary cannot be negative');
            return;
        }
        if (formData.max_salary < formData.min_salary) {
            this.showError('designationMaxSalary', 'Maximum salary cannot be less than minimum');
            return;
        }

        try {
            const btn = document.getElementById('designationSubmitBtn');
            btn.disabled = true;
            btn.textContent = 'Saving...';

            if (this.state.editingId) {
                await Api.patch(`/hr/designations/${this.state.editingId}/`, formData);
                Utils.showToast('Designation updated successfully', 'success');
            } else {
                await Api.post('/hr/designations/', formData);
                Utils.showToast('Designation created successfully', 'success');
            }

            closeDesignationModal();
            this.loadData();
        } catch (error) {
            console.error('Failed to save designation:', error);
            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    const errorMsg = typeof error.data[field] === 'string'
                        ? error.data[field]
                        : error.data[field]?.[0] || 'Invalid value';
                    this.showError('designation' + field.charAt(0).toUpperCase() + field.slice(1), errorMsg);
                });
            } else {
                Utils.showToast('Failed to save designation', 'danger');
            }
        } finally {
            const btn = document.getElementById('designationSubmitBtn');
            btn.disabled = false;
            btn.textContent = 'Save';
        }
    },

    showError(field, message) {
        const errorEl = document.getElementById(field + '-error');
        if (errorEl) {
            errorEl.textContent = message;
            errorEl.style.display = 'block';
        }
    },

    clearErrors() {
        document.querySelectorAll('[id$="-error"]').forEach(el => {
            el.textContent = '';
            el.style.display = 'none';
        });
    }
};
