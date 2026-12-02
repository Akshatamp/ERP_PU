const Programs = {

    state: {

        page: 1,

        search: '',

        departmentFilter: '',

        editingId: null,

        departments: [],

        scienceDepartmentId: null

    },



    async init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for Super Admin and Admin Staff
        if (Auth.hasAnyRole('super_admin', 'admin_staff')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }



        this.bindEvents();

        this.state.dependenciesReady = this.loadDependencies();
        await this.state.dependenciesReady;

        this.loadData();

    },



    bindEvents() {

        document.getElementById('addBtn').addEventListener('click', () => this.openModal());



        const searchInput = document.getElementById('searchInput');

        searchInput.addEventListener('input', Utils.debounce((e) => {

            this.state.search = e.target.value.trim();

            this.state.page = 1;

            this.loadData();

        }, 300));



        document.getElementById('departmentFilter').addEventListener('change', (e) => {
            this.state.departmentFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('resetFilters').addEventListener('click', () => {
            document.getElementById('searchInput').value = '';
            document.getElementById('departmentFilter').value = '';
            this.state.search = '';
            this.state.departmentFilter = '';
            this.state.page = 1;
            this.loadData();
        });



        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('modal').addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });



        document.getElementById('modalForm').addEventListener('submit', (e) => this.handleSubmit(e));

    },



    async loadDependencies() {

        try {

            const deptResp = await Api.get('/academic/departments/');

            this.state.departments = deptResp.results || deptResp;

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
                this.state.departmentFilter = scienceDept.id;
            }

            this.populateDepartmentSelect(document.getElementById('department'));

            this.populateDepartmentSelect(document.getElementById('departmentFilter'));

            // Set Science as default in filter
            if (scienceDept) {
                const filterSelect = document.getElementById('departmentFilter');
                if (filterSelect) {
                    filterSelect.value = scienceDept.id;
                }
            }

        } catch (error) {

            console.error('Failed to load dependencies:', error);

        }

    },



    populateDepartmentSelect(select) {

        if (!select) return;

        const currentValue = select.value;

        select.innerHTML = '<option value="">-- Select Department --</option>';

        this.state.departments.forEach(dept => {

            const option = document.createElement('option');

            option.value = dept.id;

            option.textContent = Utils.escapeHtml(dept.name);

            select.appendChild(option);

        });

        if (currentValue) select.value = currentValue;

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.departmentFilter) params.department = this.state.departmentFilter;



            const response = await Api.get('/academic/programs/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Programs.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load programs. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },


    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-secondary">No programs found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr>

                <td><span class="badge badge-info">${Utils.escapeHtml(item.code || '-')}</span></td>

                <td>${Utils.escapeHtml(item.name || '-')}</td>

                <td>${Utils.escapeHtml(item.department_name || '-')}</td>

                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="Programs.openModal('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>

                    <button class="btn btn-sm btn-danger" onclick="Programs.handleDelete('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>

        `).join('');

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    async openModal(id = null) {

        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }



        this.clearErrors();

        // Ensure department options are loaded before setting values (avoids race on edit).
        if (this.state.dependenciesReady) {
            try { await this.state.dependenciesReady; } catch (e) { /* handled in loader */ }
        } else {
            await this.loadDependencies();
        }

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        if (id) {

            try {

                const data = await Api.get(`/academic/programs/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Program';



                // Detail serializer may return nested department; normalize to id.
                const departmentId = (data.department && typeof data.department === 'object')
                    ? data.department.id
                    : data.department;
                document.getElementById('department').value = departmentId || '';

                document.getElementById('code').value = data.code || '';

                document.getElementById('name').value = data.name || '';

                document.getElementById('short_name').value = data.short_name || '';

                document.getElementById('is_active').checked = data.is_active !== false;

            } catch (error) {

                Utils.showToast('Failed to load program details', 'danger');

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Program';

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

    },



    clearErrors() {

        document.querySelectorAll('.form-group').forEach(group => group.classList.remove('has-error'));

        document.querySelectorAll('.error-text').forEach(span => span.textContent = '');

        const alertBox = document.getElementById('modalAlert');

        if (alertBox) alertBox.style.display = 'none';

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



        const formData = {

            department: document.getElementById('department').value || null,

            code: document.getElementById('code').value.trim(),

            name: document.getElementById('name').value.trim(),

            short_name: document.getElementById('short_name').value.trim(),

            is_active: document.getElementById('is_active').checked

        };



        if (!formData.department) {

            this.showError('department', 'Department is required');

            return;

        }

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



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/academic/programs/${this.state.editingId}/`, formData);

                Utils.showToast('Program updated successfully', 'success');

            } else {

                await Api.post('/academic/programs/', formData);

                Utils.showToast('Program created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            const errorMsg = error.data?.detail || 'Failed to save program';

            Utils.showToast(errorMsg, 'danger');



            if (error.data) {

                Object.keys(error.data).forEach(field => {

                    if (field === 'non_field_errors') {

                        this.showNonFieldErrors(Array.isArray(error.data[field]) ? error.data[field] : [error.data[field]]);

                    } else if (Array.isArray(error.data[field])) {

                        this.showError(field, error.data[field][0]);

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
            // Get program info for the modal
            const programData = await Api.get(`/academic/programs/${id}/`);
            const programName = programData.code || 'this program';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(programName, 'Program');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/programs/${id}/`;
                successMessage = 'Program temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete program.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/programs/${id}/permanent-delete/`;
                successMessage = 'Program permanently deleted from database.';
                errorMessage = 'Failed to permanently delete program.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();

        } catch (error) {
            let errorMsg = 'Failed to delete program. ';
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

    }

};

