const AcademicYears = {

    state: {

        page: 1,

        search: '',

        status: '',

        editingId: null

    },

    deriveYearLabel() {
        const startValue = document.getElementById('start_date').value;
        const endValue = document.getElementById('end_date').value;
        if (startValue && endValue) {
            document.getElementById('year').value =
                `${startValue.split('-')[0]}-${endValue.split('-')[0]}`;
        }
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
                // Auto-derive Year label from Start/End dates
        document.getElementById('start_date').addEventListener('change', () => this.deriveYearLabel());
        document.getElementById('end_date').addEventListener('change', () => this.deriveYearLabel());



        // Search with debounce

        const searchInput = document.getElementById('searchInput');

        searchInput.addEventListener('input', Utils.debounce((e) => {

            this.state.search = e.target.value.trim();

            this.state.page = 1;

            this.loadData();

        }, 300));



        // Status filter

        document.getElementById('statusFilter').addEventListener('change', (e) => {

            this.state.status = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        // Reset filters

        document.getElementById('resetFilters').addEventListener('click', () => {

            document.getElementById('searchInput').value = '';

            document.getElementById('statusFilter').value = '';

            this.state.search = '';

            this.state.status = '';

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

                search: this.state.search,

                status: this.state.status

            };



            const response = await Api.get('/academic/academic-years/', params);

            this.renderTable(response.results || []);

            const pageSize = 20;

            const totalPages = Math.ceil((response.count || 0) / pageSize);

            Utils.renderPagination('pagination-container', this.state.page || 1, totalPages, 'AcademicYears.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load academic years. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No academic years found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr>

                <td>${Utils.escapeHtml(item.year)}</td>

                <td>${Utils.formatDate(item.start_date)}</td>

                <td>${Utils.formatDate(item.end_date)}</td>

                <td>${Utils.getStatusBadge(item.status)}</td>

                <td>${item.is_current ? '<span class="badge badge-success">Yes</span>' : '<span class="badge badge-secondary">No</span>'}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="AcademicYears.openModal(${item.id})" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>

                    <button class="btn btn-sm btn-danger" onclick="AcademicYears.handleDelete(${item.id})" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''} title="Delete">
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

        // Check permissions
        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        if (id) {

            // Edit mode - fetch existing data

            try {

                const data = await Api.get(`/academic/academic-years/${id}/`);

                this.state.editingId = id;
                

                title.textContent = 'Edit Academic Year';



                document.getElementById('year').value = data.year || '';

                document.getElementById('start_date').value = data.start_date || '';

                document.getElementById('end_date').value = data.end_date || '';

                this.deriveYearLabel();

                document.getElementById('status').value = data.status || 'upcoming';

                document.getElementById('is_current').checked = data.is_current || false;

            } catch (error) {

                Utils.showToast('Failed to load academic year details', 'danger');

                return;

            }

        } else {

            // Add mode

            this.state.editingId = null;

            title.textContent = 'Add Academic Year';

            form.reset();

            document.getElementById('is_current').checked = false;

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

            year: document.getElementById('year').value.trim(),

            start_date: document.getElementById('start_date').value,

            end_date: document.getElementById('end_date').value,

            status: document.getElementById('status').value,

            is_current: document.getElementById('is_current').checked

        };



        // Basic validation

        if (!formData.year) {

            this.showError('year', 'Year is required');

            return;

        }

        if (!formData.start_date) {

            this.showError('start_date', 'Start date is required');

            return;

        }

        if (!formData.end_date) {

            this.showError('end_date', 'End date is required');

            return;

        }

        if (new Date(formData.end_date) <= new Date(formData.start_date)) {

            this.showError('end_date', 'End date must be after start date');

            return;

        }



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/academic/academic-years/${this.state.editingId}/`, formData);

                Utils.showToast('Academic year updated successfully', 'success');

            } else {

                await Api.post('/academic/academic-years/', formData);

                Utils.showToast('Academic year created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            let errorMsg = 'Failed to save academic year';

            const data = error.data;

            if (data && typeof data === 'object') {

                const entry = Object.entries(data).find(

                    ([, value]) => Array.isArray(value) ? value.length > 0 : value

                );

                if (entry) {

                    const [, value] = entry;

                    errorMsg = Array.isArray(value) ? value[0] : value;

                } else if (data.detail) {

                    errorMsg = data.detail;

                }

            } else if (typeof data === 'string' && data) {

                errorMsg = data;

            }

            Utils.showToast(errorMsg, 'danger');



            // Handle field-specific errors

            if (data) {

                Object.keys(data).forEach(field => {

                    if (Array.isArray(data[field])) {

                        this.showError(field, data[field][0]);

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
            // Get academic year info for the modal
            const yearData = await Api.get(`/academic/academic-years/${id}/`);
            const yearName = yearData.year || 'this academic year';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(yearName, 'Academic Year');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/academic-years/${id}/`;
                successMessage = 'Academic year temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete academic year.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/academic-years/${id}/permanent-delete/`;
                successMessage = 'Academic year permanently deleted from database.';
                errorMessage = 'Failed to permanently delete academic year.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();

        } catch (error) {
            let errorMsg = 'Failed to delete academic year. ';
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

