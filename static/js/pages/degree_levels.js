const DegreeLevels = {

    state: {

        page: 1,

        search: '',

        isActive: '',

        editingId: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for Super Admin and Admin Staff
        if (Auth.hasAnyRole('super_admin', 'admin_staff')) {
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



            const response = await Api.get('/academic/degree-levels/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'DegreeLevels.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load degree levels. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No degree levels found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => {

            const description = item.description ? (item.description.length > 50 ? item.description.substring(0, 50) + '...' : item.description) : '-';

            return `

                <tr>

                    <td><span class="badge badge-info">${Utils.escapeHtml(item.code)}</span></td>

                    <td>${Utils.escapeHtml(item.name)}</td>

                    <td>${item.duration_years || '-'}</td>

                    <td><span class="text-secondary">${Utils.escapeHtml(description)}</span></td>

                    <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>

                    <td>

                        <button class="btn btn-sm btn-primary" onclick="DegreeLevels.openModal(${item.id})" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>
                            <i class="fas fa-edit"></i>
                        </button>

                        <button class="btn btn-sm btn-danger" onclick="DegreeLevels.handleDelete(${item.id})" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>

                            <i class="fas fa-trash"></i>

                        </button>

                    </td>

                </tr>

            `;

        }).join('');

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

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        if (id) {

            try {

                const data = await Api.get(`/academic/degree-levels/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Degree Level';



                document.getElementById('code').value = data.code || '';

                document.getElementById('name').value = data.name || '';

                document.getElementById('duration_years').value = data.duration_years || '';

                document.getElementById('is_active').value = data.is_active ? 'true' : 'false';

                document.getElementById('description').value = data.description || '';

            } catch (error) {

                Utils.showToast('Failed to load degree level details', 'danger');

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Degree Level';

            form.reset();

            document.getElementById('is_active').value = 'true';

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

            code: document.getElementById('code').value.trim(),

            name: document.getElementById('name').value.trim(),

            duration_years: parseFloat(document.getElementById('duration_years').value),

            is_active: document.getElementById('is_active').value === 'true',

            description: document.getElementById('description').value.trim()

        };



        // Validation

        if (!formData.code) {

            this.showError('code', 'Code is required');

            return;

        }

        if (!formData.name) {

            this.showError('name', 'Name is required');

            return;

        }

        if (!formData.duration_years || formData.duration_years < 0.5) {

            this.showError('duration_years', 'Duration must be at least 0.5 years');

            return;

        }



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/academic/degree-levels/${this.state.editingId}/`, formData);

                Utils.showToast('Degree level updated successfully', 'success');

            } else {

                await Api.post('/academic/degree-levels/', formData);

                Utils.showToast('Degree level created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            const errorMsg = error.data?.detail || 'Failed to save degree level';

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



    async handleDelete(id) {

        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }



        const confirmed = await Utils.confirm('Are you sure you want to delete this degree level?');

        if (!confirmed) return;



        try {

            await Api.delete(`/academic/degree-levels/${id}/`);

            Utils.showToast('Degree level deleted successfully', 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast('Failed to delete degree level. ' + (error.data?.detail || ''), 'danger');

        }

    }

};

