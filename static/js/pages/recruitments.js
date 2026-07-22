const Recruitments = {

    state: {

        recruitments: [],

        departments: [],

        designations: [],

        editingRecruitment: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        if (!['super_admin', 'admin_staff', 'hr_manager'].includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        this.bindEvents();

        this.loadInitialData();

    },



    bindEvents() {

        document.getElementById('addRecruitmentBtn').addEventListener('click', () => this.openRecruitmentModal());

        document.getElementById('recruitmentSubmitBtn').addEventListener('click', () => this.saveRecruitment());

        document.getElementById('statusFilter').addEventListener('change', () => this.renderRecruitments());

        document.getElementById('deptFilter').addEventListener('change', () => this.renderRecruitments());

        document.getElementById('recruitmentDept').addEventListener('change', () => this.loadDesignations());

    },



    async loadInitialData() {

        try {

            await Promise.all([

                this.loadDepartments(),

                this.loadDesignations(),

                this.loadRecruitments()

            ]);

        } catch (error) {

            console.error('Failed to load initial data:', error);

        }

    },



    async loadDepartments() {

        try {

            const response = await Api.get('/academic/departments/');

            this.state.departments = response.results || response;



            const filterSelect = document.getElementById('deptFilter');

            const modalSelect = document.getElementById('recruitmentDept');



            filterSelect.innerHTML = '<option value="">All Departments</option>';

            modalSelect.innerHTML = '<option value="">Select Department</option>';



            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                filterSelect.appendChild(option.cloneNode(true));

                modalSelect.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load departments:', error);

        }

    },



    async loadDesignations() {

        try {

            const response = await Api.get('/hr/designations/');

            this.state.designations = response.results || response;

            this.populateDesignationSelect();

        } catch (error) {

            console.error('Failed to load designations:', error);

        }

    },



    populateDesignationSelect() {

        const select = document.getElementById('recruitmentDesignation');

        const currentVal = select.value;

        const deptFilter = document.getElementById('recruitmentDept').value;



        select.innerHTML = '<option value="">Select Designation</option>';

        this.state.designations.forEach(desig => {

            if (!deptFilter || desig.department === deptFilter || !desig.department) {

                const option = document.createElement('option');

                option.value = desig.id;

                option.textContent = Utils.escapeHtml(desig.title);

                select.appendChild(option);

            }

        });



        if (currentVal) {

            // Try to restore the previous value if it still exists

            select.value = currentVal;

        }

    },



    async loadRecruitments() {

        try {

            const response = await Api.get('/hr/recruitments/', { ordering: '-created_at' });

            this.state.recruitments = response.results || response;

            this.renderRecruitments();

        } catch (error) {

            console.error('Failed to load recruitments:', error);

        }

    },



    renderRecruitments() {

        const tbody = document.getElementById('recruitmentsTableBody');

        const statusFilter = document.getElementById('statusFilter').value;

        const deptFilter = document.getElementById('deptFilter').value;



        let filtered = this.state.recruitments;

        if (statusFilter) filtered = filtered.filter(r => r.status === statusFilter);

        if (deptFilter) filtered = filtered.filter(r => r.department === deptFilter);



        if (!filtered || filtered.length === 0) {

            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No recruitment records found</td></tr>';

            return;

        }



        tbody.innerHTML = filtered.map(rec => {

            const salaryRange = (rec.salary_range_min || rec.salary_range_max)

                ? `${rec.salary_range_min ? Utils.formatCurrency(rec.salary_range_min) : 'Not specified'} - ${rec.salary_range_max ? Utils.formatCurrency(rec.salary_range_max) : 'Not specified'}`

                : '-';



            return `

                <tr>

                    <td>${Utils.escapeHtml(rec.position)}</td>

                    <td>${Utils.escapeHtml(rec.department_name || '-')}</td>

                    <td>${Utils.escapeHtml(rec.designation_title || '-')}</td>

                    <td><span class="badge badge-primary">${rec.vacancy_count}</span></td>

                    <td>${salaryRange}</td>

                    <td>${rec.last_date ? Utils.formatDate(rec.last_date) : '-'}</td>

                    <td>${this.getStatusBadge(rec.status)}</td>

                    <td>

                        <button class="btn btn-sm btn-primary" onclick="Recruitments.editRecruitment('${rec.id}')">

                            <i class="fas fa-edit"></i>

                        </button>

                        <button class="btn btn-sm btn-danger" onclick="Recruitments.deleteRecruitment('${rec.id}')">

                            <i class="fas fa-trash"></i>

                        </button>

                    </td>

                </tr>

            `;

        }).join('');

    },



    getStatusBadge(status) {

        const badges = {

            'draft': '<span class="badge badge-secondary">Draft</span>',

            'open': '<span class="badge badge-success">Open</span>',

            'closed': '<span class="badge badge-dark">Closed</span>',

            'on_hold': '<span class="badge badge-warning">On Hold</span>'

        };

        return badges[status] || `<span class="badge badge-secondary">${status}</span>`;

    },



    openRecruitmentModal(recruitment = null) {

        this.state.editingRecruitment = recruitment;



        if (recruitment) {

            document.getElementById('recruitmentModalTitle').textContent = 'Edit Vacancy';

            document.getElementById('recruitmentId').value = recruitment.id;

            document.getElementById('recruitmentPosition').value = recruitment.position || '';

            document.getElementById('recruitmentDept').value = recruitment.department || '';

            document.getElementById('recruitmentVacancies').value = recruitment.vacancy_count || 1;

            document.getElementById('recruitmentStatus').value = recruitment.status || 'draft';

            document.getElementById('recruitmentMinSalary').value = recruitment.salary_range_min || '';

            document.getElementById('recruitmentMaxSalary').value = recruitment.salary_range_max || '';

            document.getElementById('recruitmentLastDate').value = recruitment.last_date || '';

            document.getElementById('recruitmentDescription').value = recruitment.description || '';

            document.getElementById('recruitmentQualifications').value = recruitment.required_qualification || '';



            // Load and set designation

            this.loadDesignations().then(() => {

                document.getElementById('recruitmentDesignation').value = recruitment.designation || '';

            });

        } else {

            document.getElementById('recruitmentModalTitle').textContent = 'Add Vacancy';

            document.getElementById('recruitmentForm').reset();

            document.getElementById('recruitmentId').value = '';

            document.getElementById('recruitmentVacancies').value = 1;

            document.getElementById('recruitmentStatus').value = 'draft';

            this.populateDesignationSelect();

        }



        document.getElementById('recruitmentModal').classList.add('active');

    },



    async saveRecruitment() {

        const form = document.getElementById('recruitmentForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const minSalary = parseFloat(document.getElementById('recruitmentMinSalary').value) || null;

        const maxSalary = parseFloat(document.getElementById('recruitmentMaxSalary').value) || null;



        if (minSalary && maxSalary && minSalary > maxSalary) {

            Utils.showToast('Minimum salary cannot be greater than maximum salary', 'warning');

            return;

        }



        const data = {

            position: document.getElementById('recruitmentPosition').value.trim(),

            department: document.getElementById('recruitmentDept').value,

            designation: document.getElementById('recruitmentDesignation').value,

            vacancy_count: parseInt(document.getElementById('recruitmentVacancies').value),

            status: document.getElementById('recruitmentStatus').value,

            salary_range_min: minSalary,

            salary_range_max: maxSalary,

            last_date: document.getElementById('recruitmentLastDate').value || null,

            description: document.getElementById('recruitmentDescription').value.trim(),

            required_qualification: document.getElementById('recruitmentQualifications').value.trim()

        };



        const btn = document.getElementById('recruitmentSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {

            if (this.state.editingRecruitment) {

                await Api.put(`/hr/recruitments/${this.state.editingRecruitment.id}/`, data);

            } else {

                await Api.post('/hr/recruitments/', data);

            }



            Utils.showToast('Vacancy saved successfully', 'success');

            document.getElementById('recruitmentModal').classList.remove('active');

            await this.loadRecruitments();

        } catch (error) {

            Utils.showToast('Failed to save vacancy. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save';

        }

    },



    editRecruitment(id) {

        const rec = this.state.recruitments.find(r => r.id == id);

        if (rec) this.openRecruitmentModal(rec);

    },



    async deleteRecruitment(id) {

        const confirmed = await Utils.confirm('Are you sure you want to delete this vacancy?');

        if (!confirmed) return;



        try {

            await Api.delete(`/hr/recruitments/${id}/`);

            Utils.showToast('Vacancy deleted successfully', 'success');

            await this.loadRecruitments();

        } catch (error) {

            Utils.showToast('Failed to delete vacancy', 'danger');

        }

    }

};

