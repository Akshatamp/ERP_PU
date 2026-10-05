const Departments = {

    state: {

        page: 1,

        search: '',

        isActive: '',

        editingId: null

    },



    init() {

        if (!Auth.requireAuth()) return;

        // Show Add button for Super Admin, Admin Staff, and Principal (for HOD management)
        if (Auth.hasAnyRole('super_admin', 'admin_staff', 'principal')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadData();

    },



    bindEvents() {

        // Add button

        document.getElementById('addBtn').addEventListener('click', () => this.openModal());



        // Search with debounce

        const searchInput = document.getElementById('searchInput');

        searchInput.addEventListener('input', Utils.debounce((e) => {

            this.state.search = e.target.value.trim();

            this.state.page = 1;

            this.loadData();

        }, 300));



        // Active filter

        document.getElementById('activeFilter').addEventListener('change', (e) => {

            this.state.isActive = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        // Reset filters

        document.getElementById('resetFilters').addEventListener('click', () => {

            document.getElementById('searchInput').value = '';

            document.getElementById('activeFilter').value = '';

            this.state.search = '';

            this.state.isActive = '';

            this.state.page = 1;

            this.loadData();

        });



        // Modal events

        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('modal').addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });



        // Form submit

        document.getElementById('modalForm').addEventListener('submit', (e) => this.handleSubmit(e));

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = {

                page: this.state.page,

                search: this.state.search

            };



            if (this.state.isActive !== '') {

                params.is_active = this.state.isActive === 'true';

            }



            const response = await Api.get('/academic/departments/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Departments.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load departments. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No departments found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr>

                <td><span class="badge badge-info">${Utils.escapeHtml(item.code)}</span></td>

                <td>${Utils.escapeHtml(item.name)}</td>

                <td>${Utils.escapeHtml(item.short_name)}</td>

                <td>${item.hod_name ? Utils.escapeHtml(item.hod_name) : '<span class="text-secondary">Not Assigned</span>'}</td>

                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>

                <td>
                    <button class="btn btn-sm btn-info" onclick="Departments.viewDepartment(${item.id})">
                        <i class="fas fa-eye"></i>
                    </button>
                    ${Auth.hasAnyRole('super_admin', 'admin_staff') ? `
                    <button class="btn btn-sm btn-primary" onclick="Departments.openModal(${item.id})">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="Departments.handleDelete(${item.id})">
                        <i class="fas fa-trash"></i>
                    </button>
                    ` : ''}
                    ${Auth.hasRole('principal') ? `
                    <button class="btn btn-sm btn-warning" onclick="Departments.openModal(${item.id}, true)" title="Assign HOD">
                        <i class="fas fa-user-tie"></i>
                    </button>
                    ` : ''}
                </td>

            </tr>

        `).join('');

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    async loadHODOptions() {

        const hodSelect = document.getElementById('hod');

        hodSelect.innerHTML = '<option value="">-- Select HOD (Optional) --</option><option value="" disabled>Loading...</option>';



        try {

            const response = await Api.get('/auth/users/?role=hod&is_active=true');

            const users = response.results || response;



            hodSelect.innerHTML = '<option value="">-- Select HOD (Optional) --</option>';



            if (users && users.length > 0) {

                users.forEach(user => {

                    const option = document.createElement('option');

                    option.value = user.id;

                    option.textContent = `${Utils.escapeHtml(user.first_name)} ${Utils.escapeHtml(user.last_name)} (${Utils.escapeHtml(user.email)})`;

                    hodSelect.appendChild(option);

                });

            } else {

                const option = document.createElement('option');

                option.value = '';

                option.disabled = true;

                option.textContent = 'No HODs available';

                hodSelect.appendChild(option);

            }

        } catch (error) {

            console.error('Failed to load HOD options:', error);

            hodSelect.innerHTML = '<option value="">-- Select HOD (Optional) --</option><option value="" disabled>Failed to load HODs</option>';

        }

    },



    async openModal(id = null, hodOnly = false) {
        // Check permissions
        const isPrincipal = Auth.hasRole('principal');
        const isFullEdit = Auth.hasAnyRole('super_admin', 'admin_staff');

        if (!isPrincipal && !isFullEdit) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        this.clearErrors();
        const modal = document.getElementById('modal');
        const form = document.getElementById('modalForm');
        const title = document.getElementById('modal-title');

        // Load HOD options
        await this.loadHODOptions();

        // For principals, hide all fields except HOD and remove required
        if (isPrincipal) {
            document.querySelectorAll('#modalForm .form-group').forEach(group => {
                const hodInput = group.querySelector('#hod');
                if (!hodInput) {
                    group.style.display = 'none';
                    // Remove required from hidden inputs to avoid validation errors
                    const inputs = group.querySelectorAll('input[required], textarea[required], select[required]');
                    inputs.forEach(input => input.removeAttribute('required'));
                }
            });
            // Show title and subtitle to clarify
            title.textContent = id ? 'Assign HOD to Department' : 'Assign HOD to Department';
        } else {
            // Show all fields for full edit and restore required
            document.querySelectorAll('#modalForm .form-group').forEach(group => {
                group.style.display = '';
                // Restore required attributes
                const codeInput = group.querySelector('#code');
                const nameInput = group.querySelector('#name');
                const shortNameInput = group.querySelector('#short_name');
                if (codeInput) codeInput.setAttribute('required', '');
                if (nameInput) nameInput.setAttribute('required', '');
                if (shortNameInput) shortNameInput.setAttribute('required', '');
            });
            title.textContent = id ? 'Edit Department' : 'Add Department';
        }

        if (id) {
            try {
                const data = await Api.get(`/academic/departments/${id}/`);
                this.state.editingId = id;

                // Populate form
                document.getElementById('hod').value = data.hod || '';
                if (isFullEdit) {
                    document.getElementById('code').value = data.code || '';
                    document.getElementById('name').value = data.name || '';
                    document.getElementById('short_name').value = data.short_name || '';
                    document.getElementById('description').value = data.description || '';
                    document.getElementById('is_active').checked = data.is_active !== false;
                }
            } catch (error) {
                Utils.showToast('Failed to load department details', 'danger');
                return;
            }
        } else {
            this.state.editingId = null;
            form.reset();
            document.getElementById('is_active').checked = true;
        }

        modal.classList.add('active');
    },



    closeModal() {

        document.getElementById('modal').classList.remove('active');

        document.getElementById('modalForm').reset();

        this.state.editingId = null;

        this.clearErrors();

        // Restore all form groups and required attributes
        document.querySelectorAll('#modalForm .form-group').forEach(group => {
            group.style.display = '';
            // Restore required attributes
            const codeInput = group.querySelector('#code');
            const nameInput = group.querySelector('#name');
            const shortNameInput = group.querySelector('#short_name');
            if (codeInput) codeInput.setAttribute('required', '');
            if (nameInput) nameInput.setAttribute('required', '');
            if (shortNameInput) shortNameInput.setAttribute('required', '');
        });

    },



    clearErrors() {

        document.querySelectorAll('.form-group').forEach(group => {

            group.classList.remove('has-error');

        });

        document.querySelectorAll('.error-text').forEach(span => {

            span.textContent = '';

        });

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

        const isPrincipal = Auth.hasRole('principal');
        const isFullEdit = Auth.hasAnyRole('super_admin', 'admin_staff');



        // For principals, only submit HOD field
        const hodValue = document.getElementById('hod').value;
        const formData = {
            hod: hodValue && hodValue !== '' ? hodValue : null
        };

        console.log('Submitting HOD assignment:', {
            hodValue,
            formData,
            editingId: this.state.editingId
        });

        // For full edit (super_admin, admin_staff), include all fields
        if (isFullEdit) {
            formData.code = document.getElementById('code').value.trim();
            formData.name = document.getElementById('name').value.trim();
            formData.short_name = document.getElementById('short_name').value.trim();
            formData.description = document.getElementById('description').value.trim();
            formData.is_active = document.getElementById('is_active').checked;

            // Validation for full edit
            if (!formData.code) {
                this.showError('code', 'Code is required');
                return;
            }
            if (!formData.name) {
                this.showError('name', 'Name is required');
                return;
            }
            if (!formData.short_name) {
                this.showError('short_name', 'Short name is required');
                return;
            }
        }

        try {
            const btn = e.target.querySelector('button[type="submit"]');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = true;
            btnText.textContent = 'Saving...';

            if (this.state.editingId) {
                await Api.patch(`/academic/departments/${this.state.editingId}/`, formData);
                Utils.showToast(isPrincipal ? 'HOD assigned successfully' : 'Department updated successfully', 'success');
            } else {
                // Principals shouldn't reach here for create, but just in case
                if (isPrincipal) {
                    Utils.showToast('You cannot create new departments', 'danger');
                    return;
                }
                await Api.post('/academic/departments/', formData);
                Utils.showToast('Department created successfully', 'success');
            }

            this.closeModal();
            this.loadData();

        } catch (error) {
            console.error('Save department error:', error);
            console.error('Error data:', error.data);

            // Show detailed error information
            let errorMsg = 'Failed to save department';
            if (error.data) {
                if (error.data.detail) {
                    errorMsg = error.data.detail;
                } else if (error.data.hod) {
                    errorMsg = `HOD Error: ${Array.isArray(error.data.hod) ? error.data.hod[0] : error.data.hod}`;
                } else if (typeof error.data === 'string') {
                    errorMsg = error.data;
                } else {
                    // Show all validation errors
                    const errors = Object.entries(error.data)
                        .map(([field, messages]) => `${field}: ${Array.isArray(messages) ? messages.join(', ') : messages}`)
                        .join('; ');
                    if (errors) errorMsg = errors;
                }
            } else if (error.message) {
                errorMsg = error.message;
            }

            Utils.showToast(errorMsg, 'danger');

            // Show field-specific errors
            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    if (Array.isArray(error.data[field])) {
                        this.showError(field, error.data[field][0]);
                    } else if (typeof error.data[field] === 'string') {
                        this.showError(field, error.data[field]);
                    }
                });
            }
        } finally {
            const btn = e.target.querySelector('button[type="submit"]');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = false;
            btnText.textContent = 'Save';
        }

    },



    async handleDelete(id) {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        try {
            // Get department info for the modal
            const deptData = await Api.get(`/academic/departments/${id}/`);
            const deptName = deptData.code || 'this department';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(deptName, 'Department');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/departments/${id}/`;
                successMessage = 'Department temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete department.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/departments/${id}/permanent-delete/`;
                successMessage = 'Department permanently deleted from database.';
                errorMessage = 'Failed to permanently delete department.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();

        } catch (error) {
            let errorMsg = 'Failed to delete department. ';
            if (error.data) {
                if (error.data.error) {
                    errorMsg = error.data.error;
                } else if (error.data.detail) {
                    errorMsg += error.data.detail;
                } else if (typeof error.data === 'string') {
                    errorMsg = error.data;
                }
            } else if (error.message) {
                errorMsg = error.message;
            }
            Utils.showToast(errorMsg, 'danger');
        }
    },

    async viewDepartment(id) {
        try {
            const data = await Api.get(`/academic/departments/${id}/`);

            const content = `
                <div style="padding: 20px;">
                    <h3>Department Details</h3>
                    <div style="margin-top: 20px; display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px;">
                        <div><strong>Code:</strong> ${Utils.escapeHtml(data.code || '-')}</div>
                        <div><strong>Name:</strong> ${Utils.escapeHtml(data.name || '-')}</div>
                        <div><strong>Short Name:</strong> ${Utils.escapeHtml(data.short_name || '-')}</div>
                        <div><strong>HOD:</strong> ${Utils.escapeHtml(data.hod_name || '-')}</div>
                        <div style="grid-column: 1 / -1;"><strong>Status:</strong> ${Utils.getStatusBadge(data.is_active ? 'active' : 'inactive')}</div>
                        <div style="grid-column: 1 / -1;"><strong>Description:</strong> ${Utils.escapeHtml(data.description || '-')}</div>
                    </div>
                </div>
            `;

            // Show in a simple alert or create a modal
            const modal = document.createElement('div');
            modal.className = 'modal active';
            modal.innerHTML = `
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>Department Details</h3>
                        <button class="modal-close" onclick="this.closest('.modal').remove()">&times;</button>
                    </div>
                    <div class="modal-body">
                        ${content}
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="this.closest('.modal').remove()">Close</button>
                    </div>
                </div>
            `;
            document.body.appendChild(modal);
            modal.addEventListener('click', (e) => {
                if (e.target === modal) modal.remove();
            });

        } catch (error) {
            Utils.showToast('Failed to load department details', 'danger');
        }

    }

};

