const Students = {

    state: {

        page: 1,

        search: '',

        departmentFilter: '',

        programFilter: '',

        yearFilter: '',

        academicYearFilter: '',

        statusFilter: '',

        sectionFilter: '',

        languageFilter: '',

        departments: [],

        programs: [],

        years: [],

        scienceDepartmentId: null,

        selectedIds: new Set()

    },



    async init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for admins

        if (Auth.hasAnyRole('super_admin', 'admin_staff', 'hod')) {

            document.getElementById('addBtn').style.display = 'inline-flex';

        }

        // Excel bulk import

        ImportHelper.init({

            importUrl: '/student/students/import/',

            templateUrl: '/student/students/import/template/',

            filename: 'students_import_template.xlsx',

            roles: ['super_admin', 'admin_staff'],

            onComplete: () => this.loadData(),

        });



        // If navigated from a Section page, restrict this list to that section.

        const urlParams = new URLSearchParams(window.location.search);

        this.state.sectionFilter = urlParams.get('section') || '';

        if (!this.state.sectionFilter) {

            const m = window.location.pathname.match(/^\/academic\/sections\/(\d+)\/students\/$/);

            if (m) this.state.sectionFilter = m[1];

        }



        const clearBtn = document.getElementById('clearSectionFilter');

        if (clearBtn) {

            clearBtn.addEventListener('click', () => {

                window.location.href = '/students/';

            });

        }



        this.bindEvents();

        if (this.state.sectionFilter) this.loadSection();

        this.loadDepartments();

        await this.loadAcademicYears();

        this.loadData();

    },



    bindEvents() {

        document.getElementById('addBtn').addEventListener('click', () => {

            window.location.href = '/students/create/';

        });



        const searchInput = document.getElementById('searchInput');

        searchInput.addEventListener('input', Utils.debounce((e) => {

            this.state.search = e.target.value.trim();

            this.state.page = 1;

            this.loadData();

        }, 300));



        document.getElementById('departmentFilter').addEventListener('change', (e) => {

            this.state.departmentFilter = e.target.value;

            this.state.programFilter = '';

            this.state.yearFilter = '';

            this.state.page = 1;



            // Reset program and year filters

            document.getElementById('programFilter').innerHTML = '<option value="">All Programs</option>';

            document.getElementById('yearFilter').innerHTML = '<option value="">All Years</option>';



            if (e.target.value) {

                this.loadPrograms(e.target.value);

            }



            this.loadData();

        });



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.programFilter = e.target.value;

            this.state.yearFilter = '';

            this.state.page = 1;



            // Reset year filter

            document.getElementById('yearFilter').innerHTML = '<option value="">All Years</option>';



            if (e.target.value) {

                this.loadYears(e.target.value);

            }



            this.loadData();

        });



        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.yearFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        const academicYearFilter = document.getElementById('academicYearFilter');

        if (academicYearFilter) {

            academicYearFilter.addEventListener('change', (e) => {

                this.state.academicYearFilter = e.target.value;

                this.state.page = 1;

            this.loadData();

        });



        // Bulk WhatsApp button

        document.getElementById('bulkSendWelcomeWhatsAppBtn').addEventListener('click', () => this.sendBulkWelcomeWhatsApp());

        document.getElementById('selectAllStudents').addEventListener('change', (e) => this.toggleSelectAll());

        }



        document.getElementById('statusFilter').addEventListener('change', (e) => {

            // Sanitize the status value - remove any colon and following characters
            let statusValue = e.target.value;
            if (statusValue && statusValue.includes(':')) {
                statusValue = statusValue.split(':')[0];
            }

            this.state.statusFilter = statusValue;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('languageFilter').addEventListener('change', (e) => {

            this.state.languageFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('resetFilters').addEventListener('click', () => {

            document.getElementById('searchInput').value = '';

            document.getElementById('programFilter').innerHTML = '<option value="">All Programs</option>';

            document.getElementById('yearFilter').innerHTML = '<option value="">All Years</option>';

            document.getElementById('statusFilter').value = '';

            document.getElementById('languageFilter').value = '';

            document.getElementById('academicYearFilter').value = '';



            this.state.search = '';

            // Reset to Science department instead of empty
            if (this.state.scienceDepartmentId) {
                this.state.departmentFilter = this.state.scienceDepartmentId;
                document.getElementById('departmentFilter').value = this.state.scienceDepartmentId;
                this.loadPrograms(this.state.scienceDepartmentId);
            } else {
                this.state.departmentFilter = '';
                document.getElementById('departmentFilter').value = '';
            }

            this.state.programFilter = '';

            this.state.yearFilter = '';

            this.state.academicYearFilter = '';

            this.state.statusFilter = '';

            this.state.languageFilter = '';

            this.state.page = 1;



            this.loadData();

        });

    },



    async loadAcademicYears() {

        const select = document.getElementById('academicYearFilter');

        if (!select) return;

        try {

            const response = await Api.get('/academic/academic-years/');

            const academicYears = response.results || response;

            select.innerHTML = '<option value="">All Academic Years</option>';

            academicYears.forEach(ay => {

                const option = document.createElement('option');

                option.value = ay.id;

                option.textContent = Utils.escapeHtml(ay.year || `AY ${ay.id}`);

                if (ay.is_current) option.textContent += ' (Current)';

                select.appendChild(option);

            });



            // Auto-select the current academic year if one is marked
            const current = academicYears.find(ay => ay.is_current);

            if (current) {

                select.value = current.id;

                this.state.academicYearFilter = current.id;

            }

        } catch (error) {

            console.error('Failed to load academic years:', error);

            select.innerHTML = '<option value="">All Academic Years</option>';

        }

    },



    async loadDepartments() {

        try {

            const response = await Api.get('/academic/departments/');

            this.state.departments = response.results || response;



            const deptSelect = document.getElementById('departmentFilter');

            deptSelect.innerHTML = '<option value="">All Departments</option>';

            // Find Science department and set as default (skip when viewing a specific section)
            const scienceDept = this.state.sectionFilter ? null : this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
                this.state.departmentFilter = scienceDept.id;
            }

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                deptSelect.appendChild(option);

            });

            // Set the Science department as selected in the dropdown
            if (scienceDept) {
                deptSelect.value = scienceDept.id;
                // Load programs for Science department
                this.loadPrograms(scienceDept.id);
            }

        } catch (error) {

            console.error('Failed to load departments:', error);

        }

    },



    async loadPrograms(departmentId) {

        try {

            const response = await Api.get(`/academic/programs/?department=${departmentId}`);

            this.state.programs = response.results || response;



            const progSelect = document.getElementById('programFilter');

            progSelect.innerHTML = '<option value="">All Programs</option>';

            this.state.programs.forEach(prog => {

                const option = document.createElement('option');

                option.value = prog.id;

                option.textContent = Utils.escapeHtml(prog.short_name || prog.name);

                progSelect.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load programs:', error);

        }

    },



    async loadYears(programId) {

        try {

            const response = await Api.get(`/academic/course-years/?program=${programId}`);

            this.state.years = response.results || response;



            const yearSelect = document.getElementById('yearFilter');

            yearSelect.innerHTML = '<option value="">All Years</option>';

            this.state.years.forEach(year => {

                const option = document.createElement('option');

                option.value = year.id;

                option.textContent = `Year ${year.year_number} - ${Utils.escapeHtml(year.name || '')}`;

                yearSelect.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadSection() {

        const sectionTitle = document.getElementById('sectionTitle');

        const bannerTitle = document.getElementById('sectionBannerTitle');

        const banner = document.getElementById('sectionBanner');



        try {

            const data = await Api.get(`/academic/sections/${this.state.sectionFilter}/`);

            const name = data.name || this.state.sectionFilter;

            const courseYear = data.course_year_name ? ` (${data.course_year_name})` : '';

            if (sectionTitle) sectionTitle.textContent = `Section ${name} - Students`;

            if (bannerTitle) bannerTitle.textContent = ` Showing students of Section ${name}${courseYear}`;

            if (banner) banner.style.display = 'block';

        } catch (error) {

            if (sectionTitle) sectionTitle.textContent = 'Section Students';

        }

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.departmentFilter) params.department = this.state.departmentFilter;

            if (this.state.programFilter) params.program = this.state.programFilter;

            if (this.state.yearFilter) params.current_year = this.state.yearFilter;

            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;

            if (this.state.sectionFilter) params.current_section = this.state.sectionFilter;

            if (this.state.statusFilter) {
                // Sanitize status value - remove any colon and following characters
                let statusValue = this.state.statusFilter;
                if (statusValue.includes(':')) {
                    statusValue = statusValue.split(':')[0];
                }
                // "Inactive" is a deactivation state (is_active=false), not a Student.status choice.
                if (statusValue === 'inactive') {
                    params.is_active = 'false';
                } else {
                    params.status = statusValue;
                }
            }

            if (this.state.languageFilter) params.language = this.state.languageFilter;



            const response = await Api.get('/student/students/', params);

            console.log('Students API Response:', response);
            console.log('Has results?', 'results' in response);
            console.log('Has page?', 'page' in response);
            console.log('Has total_pages?', 'total_pages' in response);

            this.clearSelection();

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Students.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load students. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="10" class="text-center text-secondary">No students found</td></tr>';

            return;

        }



        const canEdit = Auth.hasAnyRole('super_admin', 'admin_staff', 'hod', 'principal');



        tbody.innerHTML = data.map(item => `

            <tr class="clickable-row" data-student-id="${item.id}">

                <td style="width: 40px; text-align: center;">
                    <input type="checkbox" class="student-checkbox" value="${item.id}" onclick="event.stopPropagation(); Students.toggleSelection('${item.id}', this.checked)">
                </td>

                <td><span class="badge badge-info">${Utils.escapeHtml((item.student_id || '-').toUpperCase())}</span></td>

                <td>

                    <div class="d-flex align-center gap-2">

                        <div class="user-avatar-sm">${Utils.escapeHtml((item.first_name?.[0] || '') + (item.last_name?.[0] || ''))}</div>

                        <div>

                            <div class="font-weight-bold">${Utils.escapeHtml(item.first_name + ' ' + item.last_name)}</div>

                            <div class="text-secondary" style="font-size: 12px;">@${Utils.escapeHtml(item.username || '')}</div>

                        </div>

                    </div>

                </td>

                <td>${Utils.escapeHtml(item.department_name || '-')}</td>

                <td>${Utils.escapeHtml(item.program_name || '-')}</td>

                <td>${Utils.escapeHtml(item.current_year_name || '-')}</td>

                <td>${item.current_section_name ? Utils.escapeHtml(item.current_section_name) : '-'}</td>

                <td>${Utils.getStatusBadge(item.status || 'active')}</td>

                <td class="actions-cell">

                    <button class="btn btn-sm btn-secondary action-btn" onclick="event.stopPropagation(); Students.viewStudent('${item.id}')">

                        <i class="fas fa-eye"></i> View

                    </button>

                    ${canEdit ? `

                        <button class="btn btn-sm btn-primary action-btn" onclick="event.stopPropagation(); Students.editStudent('${item.id}')">

                            <i class="fas fa-edit"></i> Edit

                        </button>

                        ${item.is_active ? `

                            <button class="btn btn-sm btn-warning action-btn" onclick="event.stopPropagation(); Students.deactivateStudent('${item.id}')">

                                <i class="fas fa-user-slash"></i>

                            </button>

                        ` : `

                            <button class="btn btn-sm btn-success action-btn" onclick="event.stopPropagation(); Students.activateStudent('${item.id}')">

                                <i class="fas fa-user-check"></i>

                            </button>

                        `}

                    ` : ''}

                </td>

            </tr>

        `).join('');



        // Add click event listeners to rows for navigation
        document.querySelectorAll('#table-body .clickable-row').forEach(row => {
            row.addEventListener('click', function() {
                const studentId = this.getAttribute('data-student-id');
                Students.viewStudent(studentId);
            });
        });

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    viewStudent(id) {

        window.location.href = `/students/${id}/`;

    },


    toggleSelection(studentId, isChecked) {

        if (isChecked) {

            this.state.selectedIds.add(studentId);

        } else {

            this.state.selectedIds.delete(studentId);

        }

        this.updateBulkBar();

    },


    toggleSelectAll() {

        const selectAll = document.getElementById('selectAllStudents');

        const isChecked = selectAll.checked;

        // Update all checkboxes

        document.querySelectorAll('.student-checkbox').forEach(cb => {

            cb.checked = isChecked;

        });

        if (isChecked) {

            // Select all visible student IDs

            document.querySelectorAll('.student-checkbox').forEach(cb => {

                this.state.selectedIds.add(cb.value);

            });

        } else {

            this.state.selectedIds.clear();

        }

        this.updateBulkBar();

    },


    clearSelection() {

        this.state.selectedIds.clear();

        document.querySelectorAll('.student-checkbox').forEach(cb => cb.checked = false);

        document.getElementById('selectAllStudents').checked = false;

        this.updateBulkBar();

    },


    updateBulkBar() {

        const count = this.state.selectedIds.size;

        const bar = document.getElementById('bulkWhatsAppBar');

        const btn = document.getElementById('bulkSendWelcomeWhatsAppBtn');

        const countSpan = document.getElementById('bulkWhatsAppCount');

        if (count > 0) {

            bar.style.display = 'block';

            countSpan.textContent = count;

            btn.disabled = false;

        } else {

            bar.style.display = 'none';

        }

    },


    async sendBulkWelcomeWhatsApp() {

        const ids = Array.from(this.state.selectedIds);

        if (ids.length === 0) {

            Utils.showToast('No students selected', 'warning');

            return;

        }

        try {

            const btn = document.getElementById('bulkSendWelcomeWhatsAppBtn');

            const original = btn.innerHTML;

            btn.disabled = true;

            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';

            const res = await Api.post('/student/students/send-bulk-welcome-whatsapp/', {

                student_ids: ids

            });

            Utils.showToast(res.message || `Welcome WhatsApp sent to ${res.sent_count} student(s)`, 'success');

            this.clearSelection();

            btn.innerHTML = original;

            btn.disabled = false;

        } catch (error) {

            Utils.showToast(error.data?.detail || 'Failed to send bulk Welcome WhatsApp', 'danger');

            const btn = document.getElementById('bulkSendWelcomeWhatsAppBtn');

            if (btn) {

                btn.disabled = false;

                btn.innerHTML = '<i class="fab fa-whatsapp"></i><span>Send Welcome WhatsApp to <strong id="bulkWhatsAppCount">0</strong> selected student(s)</span>';

            }

        }

    },



    editStudent(id) {

        window.location.href = `/students/create/?edit_id=${id}`;

    },



    async deactivateStudent(id) {

        const confirmed = await Utils.confirm('Are you sure you want to deactivate this student?');

        if (!confirmed) return;



        try {

            await Api.patch(`/student/students/${id}/`, { is_active: false, status: 'withdrawn' });

            Utils.showToast('Student deactivated successfully', 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast('Failed to deactivate student. ' + (error.data?.detail || ''), 'danger');

        }

    },



    async activateStudent(id) {

        const confirmed = await Utils.confirm('Are you sure you want to activate this student?');

        if (!confirmed) return;



        try {

            await Api.patch(`/student/students/${id}/`, { is_active: true, status: 'active' });

            Utils.showToast('Student activated successfully', 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast('Failed to activate student. ' + (error.data?.detail || ''), 'danger');

        }

    }

};

