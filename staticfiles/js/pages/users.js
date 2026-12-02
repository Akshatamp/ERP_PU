const Users = {

    state: {

        page: 1,

        search: '',

        roleFilter: '',

        isActiveFilter: 'true',

        institutionFilter: '',

        editingId: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Show Add button only for Super Admin and Platform Admin

        if (Auth.hasAnyRole('super_admin', 'platform_admin')) {

            document.getElementById('addBtn').style.display = 'inline-flex';

        }



        this.bindEvents();

        this.loadRoles();

        if (Auth.hasAnyRole('platform_admin', 'super_admin')) {
            this.loadInstitutions();
        }

        this.loadData();

    },






    bindEvents() {

        // Add button

        document.getElementById('addBtn').addEventListener('click', () => this.openModal());



        // Table action buttons (event delegation)
        const tableBody = document.getElementById('table-body');
        if (tableBody) {
            tableBody.addEventListener('click', (e) => {
                console.log('[Users] Table body clicked, target:', e.target);
                const editBtn = e.target.closest('.btn-edit-user');
                const toggleBtn = e.target.closest('.btn-toggle-status');
                const permDeleteBtn = e.target.closest('.btn-permanent-delete-user');
                
                console.log('[Users] editBtn:', editBtn, 'toggleBtn:', toggleBtn, 'permDeleteBtn:', permDeleteBtn);
                
                if (permDeleteBtn) {
                    const userId = permDeleteBtn.dataset.userId;
                    const userEmail = permDeleteBtn.dataset.userEmail;
                    console.log('[Users] Permanent delete button clicked, userId:', userId);
                    this.permanentDelete(userId, userEmail);
                } else if (editBtn) {
                    const userId = editBtn.dataset.userId;
                    console.log('[Users] Edit button clicked, userId:', userId);
                    this.openModal(userId);
                } else if (toggleBtn) {
                    const userId = toggleBtn.dataset.userId;
                    const activate = toggleBtn.dataset.activate === 'true';
                    console.log('[Users] Toggle button clicked, userId:', userId, 'activate:', activate);
                    this.toggleStatus(userId, activate);
                }
            });
        } else {
            console.log('[Users] table-body not found during bindEvents');
        }



        // Search with debounce

        const searchInput = document.getElementById('searchInput');

        if (searchInput) {

            searchInput.addEventListener('input', Utils.debounce((e) => {

                this.state.search = e.target.value.trim();

                this.state.page = 1;

                this.loadData();

            }, 300));

        }



        // Role filter

        const roleFilter = document.getElementById('roleFilter');

        if (roleFilter) {

            roleFilter.addEventListener('change', (e) => {

                this.state.roleFilter = e.target.value;

                this.state.page = 1;

                this.loadData();

            });

        }



        // Institution filter
        const institutionFilter = document.getElementById('institutionFilter');
        if (institutionFilter) {
            institutionFilter.addEventListener('change', (e) => {
                this.state.institutionFilter = e.target.value;
                this.state.page = 1;
                this.loadData();
            });
        }

        // Active filter

        const activeFilter = document.getElementById('activeFilter');

        if (activeFilter) {

            activeFilter.addEventListener('change', (e) => {

                this.state.isActiveFilter = e.target.value;

                this.state.page = 1;

                this.loadData();

            });

        }



        // Reset filters

        const resetFilters = document.getElementById('resetFilters');

        if (resetFilters) {

            resetFilters.addEventListener('click', () => {

                if (searchInput) searchInput.value = '';

                if (roleFilter) roleFilter.value = '';

                if (activeFilter) activeFilter.value = 'true';

                if (institutionFilter) institutionFilter.value = '';

                this.state.search = '';

                this.state.roleFilter = '';

                this.state.isActiveFilter = 'true';

                this.state.institutionFilter = '';

                this.state.page = 1;

                this.loadData();

            });

        }



        // Modal events

        const modalClose = document.getElementById('modalClose');

        const cancelBtn = document.getElementById('cancelBtn');

        const modal = document.getElementById('modal');



        if (modalClose) modalClose.addEventListener('click', () => this.closeModal());

        if (cancelBtn) cancelBtn.addEventListener('click', () => this.closeModal());

        if (modal) {

            modal.addEventListener('click', (e) => {

                if (e.target === modal) this.closeModal();

            });

        }



        // Form submit

        const modalForm = document.getElementById('modalForm');

        if (modalForm) {

            modalForm.addEventListener('submit', (e) => this.handleSubmit(e));

        }

        // Phone input validation - allow only digits and max 10
        const phoneInput = document.getElementById('phone');
        if (phoneInput) {
            phoneInput.addEventListener('input', (e) => {
                // Remove any non-digit characters
                let value = e.target.value.replace(/\D/g, '');
                // Limit to 10 digits
                if (value.length > 10) {
                    value = value.substring(0, 10);
                }
                e.target.value = value;
            });
        }

    },



    async loadRoles() {

        const roleSelect = document.getElementById('role');

        if (!roleSelect) return;



        try {

            const response = await Api.get('/auth/roles/');

            const roles = response.results || response;



            roleSelect.innerHTML = '<option value="">-- Select Role --</option>';

            roles.forEach(role => {

                const option = document.createElement('option');

                option.value = role.id;

                option.textContent = Utils.escapeHtml(role.display_name || role.name);

                roleSelect.appendChild(option);

            });



            // Also populate filter dropdown

            const roleFilter = document.getElementById('roleFilter');

            if (roleFilter) {

                roleFilter.innerHTML = '<option value="">All Roles</option>';

                roles.forEach(role => {

                    const option = document.createElement('option');

                    option.value = role.name;  // Use role name instead of ID for backend filtering

                    option.textContent = Utils.escapeHtml(role.display_name || role.name);

                    roleFilter.appendChild(option);

                });

            }

        } catch (error) {

            console.error('Failed to load roles:', error);

        }

    },

    async loadInstitutions() {
        const select = document.getElementById('institutionFilter');
        if (!select) return;
        try {
            const response = await Api.get('/institutions/');
            const list = response.results || response;
            select.innerHTML = '<option value="">All Institutions</option>';
            list.forEach(inst => {
                const option = document.createElement('option');
                option.value = inst.short_name;
                option.textContent = Utils.escapeHtml(inst.short_name);
                select.appendChild(option);
            });
            select.style.display = 'inline-block';
        } catch (error) {
            console.error('Failed to load institutions:', error);
        }
    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = {

                page: this.state.page

            };



            if (this.state.search) params.search = this.state.search;

            if (this.state.roleFilter) params.role = this.state.roleFilter;

            if (this.state.institutionFilter) params.institution = this.state.institutionFilter;

            if (this.state.isActiveFilter !== '') params.is_active = this.state.isActiveFilter === 'true';



            const response = await Api.get('/auth/users/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Users.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load users. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');

        if (!tbody) return;



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No users found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr>

                <td>

                    <div class="d-flex align-center gap-2">

                        <div class="user-avatar-sm">${Utils.escapeHtml((item.first_name?.[0] || '') + (item.last_name?.[0] || ''))}</div>

                        <div>

                            <div class="font-weight-bold">${Utils.escapeHtml(item.first_name + ' ' + item.last_name)}</div>

                            <div class="text-secondary" style="font-size: 12px;">@${Utils.escapeHtml(item.username)}</div>

                        </div>

                    </div>

                </td>

                <td>${Utils.escapeHtml(item.email)}</td>

                <td><span class="badge badge-info">${Utils.escapeHtml(item.role_display_name || item.role_name || '-')}</span></td>

                <td>${item.institution_name ? Utils.escapeHtml(item.institution_name) : '-'}</td>

                <td>${item.phone ? Utils.escapeHtml(item.phone) : '-'}</td>

                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>

                <td>

                    <button class="btn btn-sm btn-secondary btn-edit-user" data-user-id="${item.id}" ${!Auth.hasAnyRole('super_admin', 'platform_admin') ? 'disabled' : ''}>

                        <i class="fas fa-edit"></i> Edit

                    </button>

                    <button class="btn btn-sm ${item.is_active ? 'btn-warning' : 'btn-success'} btn-toggle-status" data-user-id="${item.id}" data-activate="${!item.is_active}" ${!Auth.hasAnyRole('super_admin', 'platform_admin') ? 'disabled' : ''}>

                        <i class="fas fa-${item.is_active ? 'user-slash' : 'user-check'}"></i> ${item.is_active ? 'Deactivate' : 'Activate'}

                    </button>

                    ${Auth.hasRole('super_admin') ? `
                    <button class="btn btn-sm btn-danger btn-permanent-delete-user" data-user-id="${item.id}" data-user-email="${Utils.escapeHtml(item.email)}" title="Permanently delete this user">

                        <i class="fas fa-trash-alt"></i> Delete Permanently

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



    async openModal(id = null) {

        if (!Auth.hasAnyRole('super_admin', 'platform_admin')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');

        const passwordGroup = document.getElementById('passwordGroup');



        if (!modal || !form) return;



        if (id) {

            // Edit mode - fetch existing data

            try {

                const data = await Api.get(`/auth/users/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit User';



                document.getElementById('first_name').value = data.first_name || '';

                document.getElementById('last_name').value = data.last_name || '';

                document.getElementById('email').value = data.email || '';

                document.getElementById('username').value = data.username || '';

                document.getElementById('phone').value = data.phone || '';

                document.getElementById('role').value = data.role_id || '';



                // Hide password fields in edit mode

                if (passwordGroup) passwordGroup.style.display = 'none';

                const passwordConfirmGroup = document.getElementById('passwordConfirmGroup');

                if (passwordConfirmGroup) passwordConfirmGroup.style.display = 'none';

            } catch (error) {

                Utils.showToast('Failed to load user details', 'danger');

                return;

            }

        } else {

            // Add mode

            this.state.editingId = null;

            title.textContent = 'Add User';

            form.reset();



            // Show password fields in add mode

            if (passwordGroup) passwordGroup.style.display = 'flex';

            const passwordConfirmGroup = document.getElementById('passwordConfirmGroup');

            if (passwordConfirmGroup) passwordConfirmGroup.style.display = 'flex';

        }



        modal.classList.add('active');

    },



    closeModal() {

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');



        if (modal) modal.classList.remove('active');

        if (form) form.reset();

        this.state.editingId = null;

        this.clearErrors();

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



        const formData = {

            first_name: document.getElementById('first_name').value.trim(),

            last_name: document.getElementById('last_name').value.trim(),

            email: document.getElementById('email').value.trim(),

            username: document.getElementById('username').value.trim(),

            phone: document.getElementById('phone').value.trim(),

            role_id: document.getElementById('role').value,

            password_confirm: document.getElementById('password_confirm')?.value.trim() || ''

        };



        // Only include password in add mode or if explicitly provided

        const passwordField = document.getElementById('password');

        if (!this.state.editingId && passwordField) {

            formData.password = passwordField.value;

        } else if (passwordField && passwordField.value) {

            formData.password = passwordField.value;

        }



        // Validation

        if (!formData.first_name) {

            this.showError('first_name', 'First name is required');

            return;

        }

        if (!formData.last_name) {

            this.showError('last_name', 'Last name is required');

            return;

        }

        if (!formData.email) {

            this.showError('email', 'Email is required');

            return;

        }

        if (!/\S+@\S+\.\S+/.test(formData.email)) {

            this.showError('email', 'Invalid email format');

            return;

        }

        if (!formData.username) {

            this.showError('username', 'Username is required');

            return;

        }

        if (!this.state.editingId && !formData.password) {

            this.showError('password', 'Password is required');

            return;

        }



        if (!this.state.editingId && formData.password && !formData.password_confirm) {

            this.showError('password_confirm', 'Confirm password is required');

            return;

        }



        if (!formData.role_id) {

            this.showError('role', 'Role is required');

            return;

        }

        // Phone validation - exactly 10 digits
        if (formData.phone && !/^[0-9]{10}$/.test(formData.phone.replace(/\D/g, ''))) {
            this.showError('phone', 'Phone number must be exactly 10 digits');
            return;
        }



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/auth/users/${this.state.editingId}/`, formData);

                Utils.showToast('User updated successfully', 'success');

            } else {

                await Api.post('/auth/users/', formData);

                Utils.showToast('User created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            const errorMsg = error.data?.detail || 'Failed to save user';

            Utils.showToast(errorMsg, 'danger');



            if (error.data) {

                Object.keys(error.data).forEach(field => {

                    if (Array.isArray(error.data[field])) {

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



    async permanentDelete(id, email) {

        if (!Auth.hasRole('super_admin')) {

            Utils.showToast('Only Super Admin can permanently delete users', 'danger');

            return;

        }


        const confirmed = await new Promise((resolve) => {

            const existing = document.getElementById('permanentDeleteUserModal');
            if (existing) existing.remove();

            const overlay = document.createElement('div');
            overlay.id = 'permanentDeleteUserModal';
            overlay.className = 'confirm-overlay';
            overlay.innerHTML = `
                <div class="confirm-box" style="max-width: 520px;">
                    <h3 style="margin-bottom: 16px; color: var(--danger, #dc3545);">Permanent Delete User</h3>
                    <p style="margin-bottom: 12px;">This will permanently delete <strong>${Utils.escapeHtml(email)}</strong> and all linked records. This action cannot be undone.</p>
                    <p style="margin-bottom: 12px; color: var(--text-secondary);">Type the user's email below to confirm:</p>
                    <input type="text" class="form-control" id="permDeleteConfirmInput" autocomplete="off" />
                    <div class="confirm-actions" style="margin-top: 16px;">
                        <button class="btn btn-secondary perm-delete-cancel">Cancel</button>
                        <button class="btn btn-danger perm-delete-confirm" disabled>
                            <i class="fas fa-trash-alt"></i> Delete Permanently
                        </button>
                    </div>
                </div>
            `;
            document.body.appendChild(overlay);

            const input = overlay.querySelector('#permDeleteConfirmInput');
            const confirmBtn = overlay.querySelector('.perm-delete-confirm');
            const close = (answer) => {
                overlay.remove();
                resolve(answer);
            };

            overlay.querySelector('.perm-delete-cancel').onclick = () => close(false);
            confirmBtn.onclick = () => {
                if (input.value.trim() === email) close(true);
            };
            input.addEventListener('input', () => {
                confirmBtn.disabled = input.value.trim() !== email;
            });
            input.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && input.value.trim() === email) close(true);
                if (e.key === 'Escape') close(false);
            });
            overlay.onclick = (e) => {
                if (e.target === overlay) close(false);
            };
            input.focus();
        });

        if (!confirmed) return;

        try {

            const res = await Api.post(`/auth/users/${id}/permanent-delete/`);

            const cleaned = res?.deleted_related || {};
            const details = Object.entries(cleaned)
                .map(([label, count]) => `${label}: ${count}`)
                .join(', ');

            Utils.showToast(
                'User permanently deleted.' + (details ? ` Cleared ${details}.` : ''),
                'success'
            );

            this.loadData();

        } catch (error) {

            Utils.showToast(
                'Failed to permanently delete user. ' + (error.data?.error || error.data?.detail || ''),
                'danger'
            );

        }

    },


    async toggleStatus(id, activate) {

        if (!Auth.hasAnyRole('super_admin', 'platform_admin')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }



        const action = activate ? 'activate' : 'deactivate';

        const confirmed = await Utils.confirm(`Are you sure you want to ${action} this user?`);

        if (!confirmed) return;



        try {

            await Api.patch(`/auth/users/${id}/`, { is_active: activate });

            Utils.showToast(`User ${action}d successfully`, 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast(`Failed to ${action} user. ` + (error.data?.detail || ''), 'danger');

        }

    }

};

