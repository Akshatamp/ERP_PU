const Roles = {

    state: {

        page: 1,

        editingId: null

    },



    init() {

        if (!Auth.requireAuth()) return;

        if (Auth.hasAnyRole('platform_admin', 'super_admin')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }

        this.bindEvents();

        this.loadData();

    },



    bindEvents() {

        document.getElementById('addBtn').addEventListener('click', () => this.openModal());

        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
        document.getElementById('modal').addEventListener('click', (e) => {
            if (e.target.id === 'modal') this.closeModal();
        });
        document.getElementById('modalForm').addEventListener('submit', (e) => this.handleSubmit(e));

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = {

                page: this.state.page

            };



            const response = await Api.get('/auth/roles/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Roles.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load roles. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');

        if (!tbody) return;



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-secondary">No roles found</td></tr>';

            return;

        }

        const canEdit = Auth.hasAnyRole('platform_admin', 'super_admin');

        tbody.innerHTML = data.map(item => `

            <tr>

                <td><span class="badge badge-primary">${Utils.escapeHtml(item.display_name || item.name)}</span></td>

                <td><code class="text-secondary">${Utils.escapeHtml(item.name)}</code></td>

                <td>${item.hierarchy_level !== undefined && item.hierarchy_level !== null ? Utils.escapeHtml(item.hierarchy_level) : '-'}</td>

                <td>${item.description ? Utils.escapeHtml(item.description) : '-'}</td>

                <td class="actions-cell">

                    ${canEdit ? `
                    <button class="btn btn-sm btn-primary" onclick="Roles.openModal(${item.id})" title="Edit">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="Roles.handleDelete(${item.id})" title="Delete">
                        <i class="fas fa-trash"></i>
                    </button>
                    ` : `
                    <button class="btn btn-sm btn-info" onclick="Roles.openModal(${item.id})" title="View">
                        <i class="fas fa-eye"></i>
                    </button>
                    `}

                </td>

            </tr>

        `).join('');

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    async openModal(id = null) {

        this.clearErrors();

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');

        const canFullEdit = Auth.hasAnyRole('platform_admin', 'super_admin');

        form.reset();

        this.state.editingId = id;

        if (id) {

            title.textContent = 'Edit Role';

            try {

                const data = await Api.get('/auth/roles/' + id + '/');

                document.getElementById('name').value = data.name || '';

                document.getElementById('display_name').value = data.display_name || '';

                document.getElementById('hierarchy_level').value = data.hierarchy_level || '';

                document.getElementById('description').value = data.description || '';

                document.getElementById('modalForm').querySelector('.btn-text').textContent = 'Update';

            } catch (error) {

                Utils.showToast('Failed to load role details', 'danger');

                return;

            }

        } else {

            title.textContent = 'Add Role';

            document.getElementById('modalForm').querySelector('.btn-text').textContent = 'Save';

        }

        const inputs = form.querySelectorAll('input, textarea, select, button[type="submit"]');

        inputs.forEach(input => {

            if (id && !canFullEdit) {

                input.disabled = true;

            } else {

                input.disabled = false;

            }

        });

        modal.classList.add('active');

    },



    closeModal() {

        document.getElementById('modal').classList.remove('active');

        this.state.editingId = null;

        this.clearErrors();

    },



    clearErrors() {

        document.querySelectorAll('.error-text').forEach(el => el.textContent = '');

    },



    async handleSubmit(e) {

        e.preventDefault();

        if (!Auth.hasAnyRole('platform_admin', 'super_admin')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }

        const form = document.getElementById('modalForm');

        const btnText = form.querySelector('.btn-text');

        const submitBtn = form.querySelector('button[type="submit"]');

        submitBtn.disabled = true;

        btnText.textContent = 'Saving...';

        this.clearErrors();

        const payload = {

            name: document.getElementById('name').value.trim(),

            display_name: document.getElementById('display_name').value.trim(),

            hierarchy_level: parseInt(document.getElementById('hierarchy_level').value),

            description: document.getElementById('description').value.trim()

        };

        try {

            if (this.state.editingId) {

                await Api.put('/auth/roles/' + this.state.editingId + '/', payload);

                Utils.showToast('Role updated successfully', 'success');

            } else {

                await Api.post('/auth/roles/', payload);

                Utils.showToast('Role created successfully', 'success');

            }

            this.closeModal();

            this.state.page = 1;

            this.loadData();

        } catch (error) {

            if (error.data) {

                Object.keys(error.data).forEach(key => {

                    const errorEl = document.getElementById(key + '-error');

                    if (errorEl) {

                        errorEl.textContent = Array.isArray(error.data[key]) ? error.data[key].join(', ') : error.data[key];

                    }

                });

            } else {

                Utils.showToast('Failed to save role', 'danger');

            }

        } finally {

            submitBtn.disabled = false;

            btnText.textContent = this.state.editingId ? 'Update' : 'Save';

        }

    },



    async handleDelete(id) {

        if (!Auth.hasAnyRole('platform_admin', 'super_admin')) {

            Utils.showToast('You do not have permission to delete roles', 'danger');

            return;

        }

        const confirmed = await Utils.confirm('Are you sure you want to delete this role? Users assigned this role may be affected.');

        if (!confirmed) return;

        try {

            await Api.delete('/auth/roles/' + id + '/');

            Utils.showToast('Role deleted successfully', 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast(error.data?.error || 'Failed to delete role', 'danger');

        }

    }

};