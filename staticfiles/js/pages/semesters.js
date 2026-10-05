const CourseSemesters = {

    state: {

        page: 1,

        search: '',

        programFilter: '',

        statusFilter: '',

        editingId: null,

        programs: [],

        academicYears: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for Super Admin and Admin Staff
        if (Auth.hasAnyRole('super_admin', 'admin_staff')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }



        this.bindEvents();

        this.loadDependencies();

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



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.programFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('statusFilter').addEventListener('change', (e) => {

            this.state.statusFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('resetFilters').addEventListener('click', () => {

            document.getElementById('searchInput').value = '';

            document.getElementById('programFilter').value = '';

            document.getElementById('statusFilter').value = '';

            this.state.search = '';

            this.state.programFilter = '';

            this.state.statusFilter = '';

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('modal').addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });



        document.getElementById('modalForm').addEventListener('submit', (e) => this.handleSubmit(e));



        // Auto-suggest year name when year number changes

        const yearNumberInput = document.getElementById('year_number');

        if (yearNumberInput) {

            yearNumberInput.addEventListener('input', (e) => {

                const num = e.target.value;

                const suffixes = ['st', 'nd', 'rd', 'th', 'th', 'th', 'th', 'th'];

                const suffix = num <= 8 ? suffixes[num - 1] || 'th' : 'th';

                document.getElementById('name').value = `Year ${num}`;

            });

        }

    },



    async loadDependencies() {

        try {

            const [progResp, yearResp] = await Promise.all([

                Api.get('/academic/programs/'),

                Api.get('/academic/academic-years/')

            ]);



            const programs = Array.isArray(progResp) ? progResp : (progResp.results || []);



            this.state.programs = programs;

            this.state.academicYears = yearResp.results || yearResp;



            this.populateProgramSelect(document.getElementById('program'));

            this.populateProgramSelect(document.getElementById('programFilter'));

            this.populateAcademicYearSelect(document.getElementById('academic_year'));

        } catch (error) {

            console.error('Failed to load dependencies:', error);

        }

    },



    populateProgramSelect(select) {

        if (!select) return;

        const currentValue = select.value;

        select.innerHTML = '<option value="">-- Select Program --</option>';

        this.state.programs.forEach(prog => {

            const option = document.createElement('option');

            option.value = prog.id;

            option.textContent = Utils.escapeHtml(prog.short_name || prog.name);

            select.appendChild(option);

        });

        if (currentValue) select.value = currentValue;

    },



    populateAcademicYearSelect(select) {

        if (!select) return;

        select.innerHTML = '<option value="">-- Select Academic Year --</option>';

        this.state.academicYears.forEach(year => {

            const option = document.createElement('option');

            option.value = year.id;

            option.textContent = Utils.escapeHtml(year.year);

            select.appendChild(option);

        });

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.programFilter) params.program = this.state.programFilter;

            if (this.state.statusFilter) params.status = this.state.statusFilter;



            const response = await Api.get('/academic/course-years/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'CourseSemesters.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load years. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No years found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr>

                <td>${Utils.escapeHtml(item.program_code || '-')}</td>

                <td><span class="badge badge-info">${item.year_number || '-'}</span></td>

                <td>${Utils.escapeHtml(item.name || '-')}</td>

                <td>${Utils.escapeHtml(item.academic_year_year || '-')}</td>

                <td>${Utils.formatDate(item.start_date)}</td>

                <td>${Utils.formatDate(item.end_date)}</td>

                <td>${Utils.getStatusBadge(item.status || 'upcoming')}</td>

                <td>${item.is_current ? '<span class="badge badge-success">Current</span>' : '-'}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="CourseSemesters.openModal('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>

                    <button class="btn btn-sm btn-danger" onclick="CourseSemesters.handleDelete('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>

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

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        if (id) {

            try {

                const data = await Api.get(`/academic/course-years/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Year';



                document.getElementById('program').value = data.program_id ?? '';
                document.getElementById('year_number').value = data.year_number || '';

                document.getElementById('name').value = data.name || '';

                document.getElementById('academic_year').value = data.academic_year_id ?? '';

                document.getElementById('start_date').value = data.start_date || '';

                document.getElementById('end_date').value = data.end_date || '';

                document.getElementById('status').value = data.status || 'upcoming';

                document.getElementById('is_current').checked = data.is_current || false;

            } catch (error) {

                Utils.showToast('Failed to load year details', 'danger');

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Year';

            form.reset();

            document.getElementById('status').value = 'upcoming';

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

            program: document.getElementById('program').value || null,

            year_number: parseInt(document.getElementById('year_number').value) || null,

            name: document.getElementById('name').value.trim(),

            academic_year: document.getElementById('academic_year').value || null,

            start_date: document.getElementById('start_date').value,

            end_date: document.getElementById('end_date').value,

            status: document.getElementById('status').value,

            is_current: document.getElementById('is_current').checked

        };



        if (!formData.program) {

            this.showError('program', 'Program is required');

            return;

        }

        if (!formData.year_number || formData.year_number < 1) {

            this.showError('year_number', 'Year number is required');

            return;

        }

        if (!formData.name) {

            this.showError('name', 'Name is required');

            return;

        }

        if (!formData.academic_year) {

            this.showError('academic_year', 'Academic year is required');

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

                await Api.patch(`/academic/course-years/${this.state.editingId}/`, formData);

                Utils.showToast('Year updated successfully', 'success');

            } else {

                await Api.post('/academic/course-years/', formData);

                Utils.showToast('Year created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            const errorMsg = error.data?.detail || 'Failed to save year';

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
            // Get course year info for the modal
            const yearData = await Api.get(`/academic/course-years/${id}/`);
            const yearName = yearData.name || 'this year';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(yearName, 'Course Year');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/course-years/${id}/`;
                successMessage = 'Course Year temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete year.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/course-years/${id}/permanent-delete/`;
                successMessage = 'Course Year permanently deleted from database.';
                errorMessage = 'Failed to permanently delete year.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();

        } catch (error) {
            let errorMsg = 'Failed to delete year. ';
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

