const Scholarships = {

    state: {

        isStudent: false,

        scholarshipTypes: [],

        applications: [],

        academicYears: [],

        editingType: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        this.state.isStudent = role === 'student';



        this.bindEvents();

        this.loadScholarshipTypes();

        this.loadAcademicYears();



        if (this.state.isStudent) {

            document.getElementById('applyScholarshipBtn').style.display = 'inline-flex';

            document.getElementById('typesHeader').querySelector('.btn-primary').style.display = 'none';

            this.loadApplications();

        }



        // Load applications initially for non-students

        if (!this.state.isStudent) {

            this.loadApplications();

        }

    },



    bindEvents() {

        // Tab switching

        document.querySelectorAll('.tab-btn').forEach(btn => {

            btn.addEventListener('click', (e) => {

                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));

                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

                e.target.classList.add('active');

                document.getElementById(e.target.dataset.tab).classList.add('active');

            });

        });



        // Types

        document.getElementById('addTypeBtn').addEventListener('click', () => this.openTypeModal());

        document.getElementById('typeModalClose').addEventListener('click', () => this.closeTypeModal());

        document.getElementById('typeCancelBtn').addEventListener('click', () => this.closeTypeModal());

        document.getElementById('typeModal').addEventListener('click', (e) => {

            if (e.target.id === 'typeModal') this.closeTypeModal();

        });

        document.getElementById('typeSubmitBtn').addEventListener('click', () => this.saveType());



        // Apply

        document.getElementById('applyScholarshipBtn').addEventListener('click', () => this.openApplyModal());

        document.getElementById('applyModalClose').addEventListener('click', () => this.closeApplyModal());

        document.getElementById('applyCancelBtn').addEventListener('click', () => this.closeApplyModal());

        document.getElementById('applyModal').addEventListener('click', (e) => {

            if (e.target.id === 'applyModal') this.closeApplyModal();

        });

        document.getElementById('applySubmitBtn').addEventListener('click', () => this.submitApplication());



        // Applications

        document.getElementById('loadApplicationsBtn').addEventListener('click', () => this.loadApplications());

    },



    async loadScholarshipTypes() {

        const tbody = document.getElementById('typesTableBody');

        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">Loading...</td></tr>';



        try {

            const response = await Api.get('/fees/scholarships/');

            this.state.scholarshipTypes = response.results || response;

            this.renderTypes();

        } catch (error) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load</td></tr>';

        }

    },



    renderTypes() {

        const tbody = document.getElementById('typesTableBody');



        if (!this.state.scholarshipTypes || this.state.scholarshipTypes.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No scholarship types found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.scholarshipTypes.map(type => {

            const concessionText = type.concession_type === 'percentage'

                ? `${type.concession_value}%`

                : Utils.formatCurrency(type.concession_value);



            return `

                <tr>

                    <td>${Utils.escapeHtml(type.name)}</td>

                    <td><code>${Utils.escapeHtml(type.code)}</code></td>

                    <td>${Utils.escapeHtml((type.scholarship_type || type.type || '').replace('_', ' '))}</td>

                    <td><strong>${concessionText}</strong></td>

                    <td>${Utils.getStatusBadge(type.is_active ? 'active' : 'inactive')}</td>

                    <td>

                        <button class="btn btn-sm btn-light" onclick="Scholarships.editType('${type.id}')">

                            <i class="fas fa-edit"></i>

                        </button>

                        ${!this.state.isStudent ? `

                            <button class="btn btn-sm btn-danger" onclick="Scholarships.deleteType('${type.id}')">

                                <i class="fas fa-trash"></i>

                            </button>

                        ` : ''}

                    </td>

                </tr>

            `;

        }).join('');

    },



    openTypeModal(type = null) {

        this.state.editingType = type;



        if (type) {

            document.getElementById('typeModalTitle').textContent = 'Edit Scholarship Type';

            document.getElementById('typeId').value = type.id;

            document.getElementById('typeName').value = type.name || '';

            document.getElementById('typeCode').value = type.code || '';

            document.getElementById('typeType').value = type.scholarship_type || type.type || '';

            document.getElementById('typeStatus').value = type.is_active ? 'active' : 'inactive';

            document.getElementById('concessionType').value = type.concession_type || 'percentage';

            document.getElementById('concessionValue').value = type.concession_value || '';

            document.getElementById('typeDescription').value = type.description || '';

        } else {

            document.getElementById('typeModalTitle').textContent = 'Add Scholarship Type';

            document.getElementById('typeForm').reset();

            document.getElementById('typeId').value = '';

            document.getElementById('typeStatus').value = 'active';

            document.getElementById('concessionType').value = 'percentage';

        }



        document.getElementById('typeModal').classList.add('active');

    },



    closeTypeModal() {

        document.getElementById('typeModal').classList.remove('active');

        this.state.editingType = null;

    },



    async saveType() {

        const form = document.getElementById('typeForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const data = {

            name: document.getElementById('typeName').value.trim(),

            code: document.getElementById('typeCode').value.trim(),

            scholarship_type: document.getElementById('typeType').value,

            concession_type: document.getElementById('concessionType').value,

            concession_value: parseFloat(document.getElementById('concessionValue').value) || 0,

            description: document.getElementById('typeDescription').value.trim(),

            is_active: document.getElementById('typeStatus').value === 'active'

        };



        const btn = document.getElementById('typeSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {

            if (this.state.editingType) {

                await Api.put(`/fees/scholarships/${this.state.editingType.id}/`, data);

            } else {

                await Api.post('/fees/scholarships/', data);

            }



            Utils.showToast('Scholarship type saved', 'success');

            this.closeTypeModal();

            this.loadScholarshipTypes();

        } catch (error) {

            Utils.showToast('Failed to save. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save';

        }

    },



    editType(id) {

        const type = this.state.scholarshipTypes.find(t => String(t.id) === String(id));

        if (type) this.openTypeModal(type);

    },



    async deleteType(id) {

        const confirmed = await Utils.confirm('Are you sure you want to delete this scholarship type?');

        if (!confirmed) return;



        try {

            await Api.delete(`/fees/scholarships/${id}/`);

            Utils.showToast('Scholarship type deleted', 'success');

            this.loadScholarshipTypes();

        } catch (error) {

            Utils.showToast('Failed to delete. ' + (error.data?.detail || ''), 'danger');

        }

    },



    async loadAcademicYears() {

        try {

            const response = await Api.get('/academic/academic-years/');

            this.state.academicYears = response.results || response;



            // Populate apply modal dropdown

            const select = document.getElementById('applyAcademicYear');

            select.innerHTML = '<option value="">Select Year</option>';

            this.state.academicYears.forEach(ay => {

                const option = document.createElement('option');

                option.value = ay.id;

                option.textContent = Utils.escapeHtml(ay.year);

                if (ay.is_current) option.selected = true;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load academic years:', error);

        }

    },



    async loadApplications() {

        const tbody = document.getElementById('applicationsTableBody');

        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">Loading...</td></tr>';



        try {

            const params = {};

            const statusFilter = document.getElementById('applicationStatusFilter').value;

            if (statusFilter) params.status = statusFilter;



            if (this.state.isStudent) {

                const user = Api.getUser();

                if (user?.student_profile) {

                    params.student = user.student_profile;

                }

            }



            const response = await Api.get('/fees/student-scholarships/', params);

            this.state.applications = response.results || response;

            this.renderApplications();

        } catch (error) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load</td></tr>';

        }

    },



    renderApplications() {

        const tbody = document.getElementById('applicationsTableBody');



        if (!this.state.applications || this.state.applications.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No applications found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.applications.map(app => {

            const student = app.student_details || {};

            const scholarship = app.scholarship_details || {};

            const concession = app.concession_amount || scholarship.concession_value || 0;



            return `

                <tr>

                    <td>${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}</td>

                    <td>${Utils.escapeHtml(scholarship.name || app.scholarship_name || '-')}</td>

                    <td><strong>${scholarship.concession_type === 'percentage' ? concession + '%' : Utils.formatCurrency(concession)}</strong></td>

                    <td>${Utils.escapeHtml(app.academic_year_name || '-')}</td>

                    <td>${Utils.getStatusBadge(app.status || 'pending')}</td>

                    <td>

                        ${!this.state.isStudent && app.status === 'pending' ? `

                            <button class="btn btn-sm btn-success" onclick="Scholarships.approveApplication('${app.id}')">

                                <i class="fas fa-check"></i>

                            </button>

                        ` : ''}

                        ${app.status === 'rejected' ? `

                            <button class="btn btn-sm btn-light" onclick="alert('Reason: ${Utils.escapeHtml(app.rejection_reason || 'N/A')}')">

                                <i class="fas fa-info-circle"></i>

                            </button>

                        ` : ''}

                    </td>

                </tr>

            `;

        }).join('');

    },



    openApplyModal() {

        const user = Api.getUser();

        if (!user?.student_profile) {

            Utils.showToast('Student profile not found', 'danger');

            return;

        }



        // Populate active scholarships

        const select = document.getElementById('applyScholarship');

        select.innerHTML = '<option value="">Select Scholarship</option>';

        this.state.scholarshipTypes.filter(s => s.is_active).forEach(scholarship => {

            const option = document.createElement('option');

            option.value = scholarship.id;

            option.textContent = `${Utils.escapeHtml(scholarship.name)} (${scholarship.concession_type === 'percentage' ? scholarship.concession_value + '%' : Utils.formatCurrency(scholarship.concession_value)})`;

            select.appendChild(option);

        });



        document.getElementById('applyForm').reset();

        document.getElementById('applyModal').classList.add('active');

    },



    closeApplyModal() {

        document.getElementById('applyModal').classList.remove('active');

    },



    async submitApplication() {

        const form = document.getElementById('applyForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const data = {

            scholarship: document.getElementById('applyScholarship').value,

            academic_year: document.getElementById('applyAcademicYear').value,

            remarks: document.getElementById('applyRemarks').value.trim()

        };



        const btn = document.getElementById('applySubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';



        try {

            await Api.post('/fees/student-scholarships/', data);

            Utils.showToast('Application submitted successfully', 'success');

            this.closeApplyModal();

            this.loadApplications();

        } catch (error) {

            Utils.showToast('Failed to submit. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Submit Application';

        }

    },



    async approveApplication(id) {

        const confirmed = await Utils.confirm('Approve this scholarship application?');

        if (!confirmed) return;



        try {

            await Api.post(`/fees/student-scholarships/${id}/approve/`, {});

            Utils.showToast('Scholarship approved', 'success');

            this.loadApplications();

        } catch (error) {

            Utils.showToast('Failed to approve. ' + (error.data?.detail || ''), 'danger');

        }

    }

};

