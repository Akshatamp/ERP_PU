const SubjectMasters = {

    state: {

        page: 1,

        search: '',

        subjectTypeFilter: '',

        isActiveFilter: '',

        editingId: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for Super Admin, HOD and Admin Staff
        if (Auth.hasAnyRole('super_admin', 'hod', 'admin_staff')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }

        // Excel bulk import
        ImportHelper.init({
            importUrl: '/academic/subject-masters/import/',
            templateUrl: '/academic/subject-masters/import/template/',
            filename: 'subject_masters_import_template.xlsx',
            roles: ['super_admin', 'hod', 'admin_staff'],
            onComplete: () => this.loadData(),
        });



        this.bindEvents();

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



        document.getElementById('subjectTypeFilter').addEventListener('change', (e) => {

            this.state.subjectTypeFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('isActiveFilter').addEventListener('change', (e) => {

            this.state.isActiveFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('resetFilters').addEventListener('click', () => {

            document.getElementById('searchInput').value = '';

            document.getElementById('subjectTypeFilter').value = '';

            document.getElementById('isActiveFilter').value = '';

            this.state.search = '';

            this.state.subjectTypeFilter = '';

            this.state.isActiveFilter = '';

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



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.subjectTypeFilter) params.subject_type = this.state.subjectTypeFilter;

            if (this.state.isActiveFilter !== '') params.is_active = this.state.isActiveFilter === 'true';



            const response = await Api.get('/academic/subject-masters/', params);
            console.log('API Response:', response);
            console.log('Results:', response.results);

            this.renderTable(response.results || []);

            const totalPages = response.total_pages || Math.ceil(response.count / 100);

            Utils.renderPagination(
                'pagination-container',
                this.state.page,
                totalPages,
                'SubjectMasters.goTo'
            );

        } catch (error) {

            Utils.showError('table-body', 'Failed to load subjects. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {
        console.log('renderTable data:', data);
        console.log('First item credit:', data[0]?.credit);

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No subjects found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr>

                <td><span class="badge badge-info">${Utils.escapeHtml(item.code || '-')}</span></td>

                <td>${Utils.escapeHtml(item.name || '-')}</td>

                <td>${item.credit || '-'}</td>

                <td>${this.getSubjectTypeBadge(item.subject_type)}</td>

                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="SubjectMasters.openModal('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff') ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>

                    <button class="btn btn-sm btn-danger" onclick="SubjectMasters.handleDelete('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff') ? 'disabled' : ''}>

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>

        `).join('');

    },



    getSubjectTypeBadge(type) {

        const typeColors = {

            'theory': 'primary',

            'laboratory': 'success',

            'project': 'warning',

            'elective': 'info',

            'seminar': 'secondary'

        };

        const color = typeColors[type] || 'secondary';

        const label = (type || '').replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());

        return `<span class="badge badge-${color}">${Utils.escapeHtml(label)}</span>`;

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    async openModal(id = null) {

        if (!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        if (id) {

            try {

                const data = await Api.get(`/academic/subject-masters/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Subject';



                document.getElementById('code').value = data.code || '';

                document.getElementById('name').value = data.name || '';

                document.getElementById('short_name').value = data.short_name || '';

                document.getElementById('description').value = data.description || '';

                document.getElementById('credit').value = data.credit || data.credits || '';

                document.getElementById('subject_type').value = data.subject_type || 'theory';

                document.getElementById('is_active').checked = data.is_active !== false;

            } catch (error) {

                Utils.showToast('Failed to load subject details', 'danger');

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Subject';

            form.reset();

            document.getElementById('subject_type').value = 'theory';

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

            code: document.getElementById('code').value.trim(),

            name: document.getElementById('name').value.trim(),

            short_name: document.getElementById('short_name').value.trim(),

            description: document.getElementById('description').value.trim(),

            credit: parseInt(document.getElementById('credit').value) || null,

            subject_type: document.getElementById('subject_type').value,

            is_active: document.getElementById('is_active').checked

        };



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

        if (!formData.credit || formData.credit < 1) {

            this.showError('credit', 'Valid credit is required');

            return;

        }



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/academic/subject-masters/${this.state.editingId}/`, formData);

                Utils.showToast('Subject updated successfully', 'success');

            } else {

                await Api.post('/academic/subject-masters/', formData);

                Utils.showToast('Subject created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            const errorMsg = error.data?.detail || 'Failed to save subject';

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

        if (!Auth.hasAnyRole('super_admin', 'hod', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        try {
            // Get subject info for the modal
            const subjectData = await Api.get(`/academic/subject-masters/${id}/`);
            const subjectName = subjectData.code || 'this subject';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(subjectName, 'Subject');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/subject-masters/${id}/`;
                successMessage = 'Subject temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete subject.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/subject-masters/${id}/permanent-delete/`;
                successMessage = 'Subject permanently deleted from database.';
                errorMessage = 'Failed to permanently delete subject.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();

        } catch (error) {
            let errorMsg = 'Failed to delete subject. ';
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

