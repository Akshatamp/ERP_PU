const Employees = {

    state: {

        employees: [],

        departments: [],

        designations: [],

        users: [],

        roles: [],

        editingEmployee: null,

        page: 1,

        scienceDepartmentId: null

    },



    async loadInitialData() {
        try {
            // Show Create User button for Principal and HR Manager
            const role = Auth.getRole();
            const createUserBtn = document.getElementById('createUserBtn');
            if (createUserBtn && (role === 'principal' || role === 'hr_manager')) {
                createUserBtn.style.display = 'inline-flex';
            }

            // Load Departments
            const deptResponse = await Api.get('/academic/departments/');
            this.state.departments = deptResponse.results || deptResponse;
            this.populateDepartmentSelect();



            // Load Designations

            const desigResponse = await Api.get('/hr/designations/');

            this.state.designations = desigResponse.results || desigResponse;

            this.populateDesignationSelect();



            // Load Roles for Create User Modal
            try {
                const rolesResponse = await Api.get('/auth/roles/');
                this.state.roles = rolesResponse;
            } catch (e) {
                console.log('Could not load roles:', e);
            }


            // Load Users without employee profiles

            try {

                const userResponse = await Api.get('/auth/users/', {

                    role__in: 'faculty,hod,admin_staff,accountant,hr_manager,principal',

                    page_size: 500

                });

                this.state.users = userResponse.results || userResponse;

                this.populateUserSelect();

            } catch (e) {

                console.log('Could not load users:', e);

            }



            await this.loadEmployees();

        } catch (error) {

            console.error('Failed to load initial data:', error);

            Utils.showToast('Failed to load data', 'danger');

        }

    },



    init() {
        console.log('[Employees] Page loaded, pathname:', window.location.pathname);
        console.log('[Employees] Starting initialization...');

        // Just check authentication, no role restrictions for now
        if (!Auth.requireAuth()) {
            console.log('[Employees] Authentication failed');
            return;
        }

        console.log('[Employees] Authentication passed');

        // Fetch current user if not available
        const user = Api.getUser();
        if (!user) {
            console.log('[Employees] No user found, fetching...');
            Auth.fetchCurrentUser().then(fetchedUser => {
                console.log('[Employees] Fetched user:', fetchedUser);
                if (fetchedUser) {
                    this.init();
                }
            });
            return;
        }

        console.log('[Employees] User found, proceeding with initialization');
        // Proceed with initialization regardless of role

        // Set max date for DOB and other past dates
        Utils.setMaxDateForPastDates();

        // Excel bulk import
        ImportHelper.init({
            importUrl: '/hr/employees/import/',
            templateUrl: '/hr/employees/import/template/',
            filename: 'employees_import_template.xlsx',
            roles: ['super_admin', 'hr_manager', 'principal'],
            onComplete: () => this.loadEmployees(),
        });

        this.bindEvents();
        this.loadInitialData();
    },



    bindEvents() {

        document.getElementById('addEmployeeBtn').addEventListener('click', () => this.openEmployeeModal());

        document.getElementById('employeeModalClose').addEventListener('click', () => this.closeEmployeeModal());

        document.getElementById('employeeCancelBtn').addEventListener('click', () => this.closeEmployeeModal());

        document.getElementById('employeeModal').addEventListener('click', (e) => {

            if (e.target.id === 'employeeModal') this.closeEmployeeModal();

        });

        document.getElementById('employeeSubmitBtn').addEventListener('click', () => this.saveEmployee());

        // Reset Password Modal events (Super Admin)
        const resetPwdModalClose = document.getElementById('resetPasswordModalClose');
        if (resetPwdModalClose) resetPwdModalClose.addEventListener('click', () => this.closeResetPasswordModal());

        const resetPwdDoneBtn = document.getElementById('resetPasswordDoneBtn');
        if (resetPwdDoneBtn) resetPwdDoneBtn.addEventListener('click', () => this.closeResetPasswordModal());

        const resetPwdModal = document.getElementById('resetPasswordModal');
        if (resetPwdModal) resetPwdModal.addEventListener('click', (e) => {
            if (e.target.id === 'resetPasswordModal') this.closeResetPasswordModal();
        });

        const copyPwdBtn = document.getElementById('copyPasswordBtn');
        if (copyPwdBtn) copyPwdBtn.addEventListener('click', () => this.copyResetPassword());

        // Create User Modal events (for Principals)
        const createUserBtn = document.getElementById('createUserBtn');
        if (createUserBtn) {
            createUserBtn.addEventListener('click', () => this.openCreateUserModal());
        }

        const createUserModalClose = document.getElementById('createUserModalClose');
        if (createUserModalClose) {
            createUserModalClose.addEventListener('click', () => this.closeCreateUserModal());
        }

        const createUserCancelBtn = document.getElementById('createUserCancelBtn');
        if (createUserCancelBtn) {
            createUserCancelBtn.addEventListener('click', () => this.closeCreateUserModal());
        }

        const createUserModal = document.getElementById('createUserModal');
        if (createUserModal) {
            createUserModal.addEventListener('click', (e) => {
                if (e.target.id === 'createUserModal') this.closeCreateUserModal();
            });
        }

        const createUserSubmitBtn = document.getElementById('createUserSubmitBtn');
        if (createUserSubmitBtn) {
            createUserSubmitBtn.addEventListener('click', () => this.createNewUser());
        }



        document.getElementById('filterBtn').addEventListener('click', () => {
            this.state.page = 1;
            this.loadEmployees();
        });

        document.getElementById('departmentFilter').addEventListener('change', () => {
            this.state.page = 1;
            this.loadEmployees();
        });

        document.getElementById('designationFilter').addEventListener('change', () => {
            this.state.page = 1;
            this.loadEmployees();
        });

        document.getElementById('typeFilter').addEventListener('change', () => {
            this.state.page = 1;
            this.loadEmployees();
        });

        document.getElementById('statusFilter').addEventListener('change', () => {
            this.state.page = 1;
            this.loadEmployees();
        });



        // Photo preview

        document.getElementById('employeePhoto').addEventListener('change', (e) => {

            const file = e.target.files[0];

            if (file) {

                const reader = new FileReader();

                reader.onload = (e) => {

                    const preview = document.getElementById('photoPreview');

                    preview.src = e.target.result;

                    preview.style.display = 'block';

                };

                reader.readAsDataURL(file);

            }

        });

    },



    async loadInitialData() {
        try {
            // Show Create User button for Principal and HR Manager
            const role = Auth.getRole();
            const createUserBtn = document.getElementById('createUserBtn');
            if (createUserBtn && (role === 'principal' || role === 'hr_manager')) {
                createUserBtn.style.display = 'inline-flex';
            }

            // Load Departments
            const deptResponse = await Api.get('/academic/departments/');
            this.state.departments = deptResponse.results || deptResponse;
            this.populateDepartmentSelect();

            // Load Designations
            const desigResponse = await Api.get('/hr/designations/');
            this.state.designations = desigResponse.results || desigResponse;
            this.populateDesignationSelect();

            // Load Roles for Create User Modal
            try {
                const rolesResponse = await Api.get('/auth/roles/');
                this.state.roles = rolesResponse.results || rolesResponse;
                console.log('Loaded roles:', this.state.roles);
            } catch (e) {
                console.log('Could not load roles:', e);
            }

            // Load Users without employee profiles
            try {
                const userResponse = await Api.get('/auth/users/', {
                    role__in: 'faculty,hod,admin_staff,accountant,hr_manager,principal',
                    page_size: 500
                });
                this.state.users = userResponse.results || userResponse;
                this.populateUserSelect();
            } catch (e) {
                console.log('Could not load users:', e);
            }

            await this.loadEmployees();
        } catch (error) {
            console.error('Failed to load initial data:', error);
            Utils.showToast('Failed to load data', 'danger');
        }
    },



    populateDepartmentSelect() {

        // Find Science department
        const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
        if (scienceDept) {
            this.state.scienceDepartmentId = scienceDept.id;
        }

        ['departmentFilter', 'employeeDepartment'].forEach(id => {

            const select = document.getElementById(id);

            const currentVal = select.value;

            // For filter: "All Departments", for form: "General (All Departments)" + regular departments
            if (id === 'departmentFilter') {
                select.innerHTML = '<option value="">All Departments</option>';
            } else {
                // Add General option for employee form
                const generalOption = document.createElement('option');
                generalOption.value = '';
                generalOption.textContent = 'General (All Departments)';
                select.appendChild(generalOption);
            }

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                select.appendChild(option);

            });

            if (currentVal) select.value = currentVal;

            // Set Science as default for department filter
            if (id === 'departmentFilter' && scienceDept && !currentVal) {
                select.value = scienceDept.id;
            }

        });

    },



    populateDesignationSelect() {

        const select = document.getElementById('employeeDesignation');

        const filter = document.getElementById('designationFilter').value;

        const currentVal = select.value;



        select.innerHTML = '<option value="">Select Designation</option>';

        this.state.designations.forEach(desig => {

            // Show all designations (removed department filter restriction)
            if (true) {

                const option = document.createElement('option');

                option.value = desig.id;

                option.textContent = Utils.escapeHtml(desig.title);
                select.appendChild(option);

            }

        });



        // Populate filter dropdown

        const filterSelect = document.getElementById('designationFilter');

        const currentFilter = filterSelect.value;

        filterSelect.innerHTML = '<option value="">All Designations</option>';

        this.state.designations.forEach(desig => {

            const option = document.createElement('option');

            option.value = desig.id;

            option.textContent = Utils.escapeHtml(desig.title);

            filterSelect.appendChild(option);

        });

        if (currentFilter) filterSelect.value = currentFilter;

    },



    populateUserSelect() {

        const select = document.getElementById('employeeUser');

        select.innerHTML = '<option value="">Select User</option>';

        this.state.users.forEach(user => {

            const option = document.createElement('option');

            option.value = user.id;

            option.textContent = `${Utils.escapeHtml(user.first_name || '')} ${Utils.escapeHtml(user.last_name || '')} (${user.role?.display_name || user.role?.name || ''})`;

            select.appendChild(option);

        });

    },



    async loadEmployees() {

        const tbody = document.getElementById('employeesTableBody');

        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">Loading employees...</td></tr>';



        try {

            const params = { page: this.state.page };

            // Check URL params for role filter (from dashboard cards)
            const urlParams = new URLSearchParams(window.location.search);
            const roleParam = urlParams.get('role') || urlParams.get('user_role');
            if (roleParam) {
                params.user__role = roleParam;
                // Also set the page title to reflect the filter
                const roleTitles = {
                    'faculty': 'Faculty Members',
                    'hod': 'Heads of Department',
                    'admin_staff': 'Admin Staff',
                    'accountant': 'Accountants',
                    'hr_manager': 'HR Managers'
                };
                const titleEl = document.querySelector('.page-header h1') || document.querySelector('h1');
                if (titleEl && roleTitles[roleParam]) {
                    titleEl.textContent = roleTitles[roleParam];
                }
            }

            const deptFilter = document.getElementById('departmentFilter').value;

            const desigFilter = document.getElementById('designationFilter').value;

            const typeFilter = document.getElementById('typeFilter').value;

            const statusFilter = document.getElementById('statusFilter').value;



            if (deptFilter) params.department = deptFilter;

            if (desigFilter) params.designation = desigFilter;

            if (typeFilter) params.employment_type = typeFilter;

            if (statusFilter)
                params.status = statusFilter;

            // NOTE: User role filtering is now controlled via URL parameter (?user_role=faculty)
            // This allows Principals to see all employees when unfiltered, or filter by specific role when needed

            const response = await Api.get('/hr/employees/', params);

            console.log('Employees API Response:', response);
            console.log('Has results?', 'results' in response);
            console.log('Has page?', 'page' in response);
            console.log('Has total_pages?', 'total_pages' in response);
            console.log('Response type:', typeof response);
            console.log('Response keys:', Object.keys(response));
            console.log('Results or response length:', (response.results?.length || response.length || 0));

            this.state.employees = response.results || response;

            this.renderEmployees();

            // Render pagination
            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Employees.goTo');

        } catch (error) {

            console.error('Failed to load employees:', error);

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load employees</td></tr>';

        }

    },



    renderEmployees() {

        const tbody = document.getElementById('employeesTableBody');



        if (!this.state.employees || this.state.employees.length === 0) {

            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No employees found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.employees.map(emp => {

            const user = emp.user_details || {};

            const photoUrl = emp.photo || `https://ui-avatars.com/api/?name=${encodeURIComponent(user.first_name || 'E')}+${encodeURIComponent(user.last_name || 'E')}&background=2563EB&color=fff`;



            return `

                <tr class="clickable-row" data-employee-id="${emp.id}">

                    <td><img src="${photoUrl}" class="user-avatar" style="width: 36px; height: 36px; object-fit: cover;"></td>

                    <td><code>${Utils.escapeHtml(emp.employee_id || '-')}</code></td>

                    <td>${Utils.escapeHtml(`${user.first_name || ''} ${user.last_name || ''}`.trim() || '-')}</td>

                    <td>${Utils.escapeHtml(emp.department_name || '-')}</td>

                    <td>${Utils.escapeHtml(emp.designation_name || '-')}</td>

                    <td>
                        <span class="badge badge-primary">
                            ${Utils.escapeHtml(
                                emp.employment_type
                                    .replace('_', ' ')
                                    .replace(/\b\w/g, c => c.toUpperCase())
                            )}
                        </span>
                    </td>

                    <td>${emp.date_of_joining ? Utils.formatDate(emp.date_of_joining) : '-'}</td>

                    <td>${Utils.getStatusBadge(emp.status)}</td>

                    <td class="actions-cell">

                        <button class="btn btn-sm btn-light action-btn" onclick="event.stopPropagation(); Employees.viewEmployee('${emp.id}')">

                            <i class="fas fa-eye"></i>

                        </button>

                        <button class="btn btn-sm btn-primary action-btn" onclick="event.stopPropagation(); Employees.editEmployee(${emp.id})">

                            <i class="fas fa-edit"></i>

                        </button>

                        ${(emp.user_id && Auth.hasAnyRole('super_admin', 'platform_admin')) ? `

                        <button class="btn btn-sm btn-warning action-btn" title="Reset Password" onclick="event.stopPropagation(); Employees.resetPassword(${emp.user_id}, '${Utils.escapeHtml(`${user.first_name || ''} ${user.last_name || ''}`.trim() || 'this user').replace(/'/g, "\\'")}')">

                            <i class="fas fa-key"></i>

                        </button>

                        ` : ''}

                    </td>

                </tr>

            `;

        }).join('');



        // Add click event listeners to rows for navigation
        document.querySelectorAll('#employeesTableBody .clickable-row').forEach(row => {
            row.addEventListener('click', function() {
                const employeeId = this.getAttribute('data-employee-id');
                Employees.viewEmployee(employeeId);
            });
        });

    },



    openEmployeeModal(employee = null) {
        // Enable all controls every time modal opens
        document.querySelectorAll("#employeeForm input, #employeeForm select, #employeeForm textarea").forEach(el => {
            el.disabled = false;
        });

        document.getElementById("employeeSubmitBtn").style.display = "inline-block";

        this.state.editingEmployee = employee;



        if (employee) {

            document.getElementById('employeeModalTitle').textContent = 'Edit Employee';

            document.getElementById('employeeId').value = employee.id;

            // Get name from user_details if available
            const user = employee.user_details || {};
            document.getElementById('employeeFirstName').value = user.first_name || '';
            document.getElementById('employeeLastName').value = user.last_name || '';

            document.getElementById('employeeUser').value = employee.user || '';

            document.getElementById('employeeUser').disabled = true;

            document.getElementById('employeeCode').value = employee.employee_id || '';

            document.getElementById('employeeDepartment').value = employee.department || '';

            document.getElementById('employeeDesignation').value = employee.designation || '';

            document.getElementById('employeeDOJ').value = employee.date_of_joining || '';

            document.getElementById('employeeType').value = employee.employment_type || '';

            document.getElementById('employeeQualification').value = employee.qualification || '';

            document.getElementById('employeeSpecialization').value = employee.specialization || '';

            document.getElementById('employeeExperience').value = employee.experience_years || '';

            document.getElementById('employeePreviousEmployer').value = employee.previous_employer || '';

            document.getElementById('employeePAN').value = employee.pan_number || '';

            document.getElementById('employeeAadhar').value = employee.aadhar_number || '';

            document.getElementById('employeeBankName').value = employee.bank_name || '';

            document.getElementById('employeeBankAccount').value = employee.bank_account || '';

            document.getElementById('employeeBankIFSC').value = employee.bank_ifsc || '';

            document.getElementById('employeeBloodGroup').value = employee.blood_group || '';

            document.getElementById('employeeDOB').value = employee.date_of_birth || '';

            document.getElementById('employeeGender').value = employee.gender || '';

            document.getElementById('employeePhone').value = employee.phone || '';

            document.getElementById('employeeAddress').value = employee.address || '';

            document.getElementById('employeeEmergencyName').value = employee.emergency_contact_name || '';

            document.getElementById('employeeEmergencyPhone').value = employee.emergency_contact_phone || '';

            document.getElementById('employeeStatus').value = employee.status || 'active';



            if (employee.photo) {

                const preview = document.getElementById('photoPreview');

                preview.src = employee.photo;

                preview.style.display = 'block';

            }

        } else {

            document.getElementById('employeeModalTitle').textContent = 'Add Employee';

            document.getElementById('employeeForm').reset();

            document.getElementById('photoPreview').style.display = 'none';

            document.getElementById('employeeStatus').value = 'active';

            document.getElementById('employeeGender').value = '';

            document.getElementById('employeeBloodGroup').value = '';

            document.getElementById('employeeId').value = '';

            document.getElementById('employeeUser').disabled = false;

            document.getElementById('photoPreview').style.display = 'none';

            this.populateUserSelect();

        }



        document.getElementById('employeeModal').classList.add('active');

    },



    closeEmployeeModal() {

        document.getElementById("employeeModal").classList.remove("active");

        this.state.editingEmployee = null;

        document.querySelectorAll("#employeeForm input, #employeeForm select, #employeeForm textarea").forEach(el => {
            el.disabled = false;
        });

        document.getElementById("employeeSubmitBtn").style.display = "inline-block";
    },



    async saveEmployee() {

        const form = document.getElementById('employeeForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }

        // Validate: either user must be selected OR both first_name and last_name must be provided
        const userId = document.getElementById('employeeUser').value;
        const firstName = document.getElementById('employeeFirstName').value.trim();
        const lastName = document.getElementById('employeeLastName').value.trim();

        if (!userId && (!firstName || !lastName)) {
            Utils.showToast('Please either select a user or enter first name and last name', 'warning');
            return;
        }

        const data = {
            first_name: firstName,
            last_name: lastName,
            user: userId || null,
            employee_id: document.getElementById('employeeCode').value.trim() || null,
            department: document.getElementById('employeeDepartment').value,
            designation: document.getElementById('employeeDesignation').value,
            date_of_joining: document.getElementById('employeeDOJ').value,
            employment_type: document.getElementById('employeeType').value,
            qualification: document.getElementById('employeeQualification').value.trim(),
            specialization: document.getElementById('employeeSpecialization').value.trim(),
            pan_number: document.getElementById('employeePAN').value.trim().toUpperCase(),
            aadhar_number: document.getElementById('employeeAadhar').value.trim(),
            bank_name: document.getElementById('employeeBankName').value.trim(),
            bank_account: document.getElementById('employeeBankAccount').value.trim(),
            bank_ifsc: document.getElementById('employeeBankIFSC').value.trim().toUpperCase(),
            phone: document.getElementById('employeePhone').value.trim(),
            blood_group: document.getElementById('employeeBloodGroup').value,
            date_of_birth: document.getElementById('employeeDOB').value,
            gender: document.getElementById('employeeGender').value,
            address: document.getElementById('employeeAddress').value.trim(),
            phone: document.getElementById('employeePhone').value.trim(),
            experience_years: document.getElementById('employeeExperience').value,
            previous_employer: document.getElementById('employeePreviousEmployer').value.trim(),
            emergency_contact_name: document.getElementById('employeeEmergencyName').value.trim(),
            emergency_contact_phone: document.getElementById('employeeEmergencyPhone').value.trim(),
            status: document.getElementById('employeeStatus').value
        };



        const photoInput = document.getElementById('employeePhoto');

        if (photoInput.files[0]) {

            data.photo = photoInput.files[0];

        }

        const resumeInput = document.getElementById('employeeResume');

        if (resumeInput.files[0]) {

            data.resume = resumeInput.files[0];
            
        }



        const btn = document.getElementById('employeeSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {

            const formData = new FormData();

            Object.keys(data).forEach(key => {

                if (key === 'photo' && data[key] instanceof File) {

                    formData.append(key, data[key]);

                } else if (data[key] !== null && data[key] !== undefined) {

                    formData.append(key, data[key]);

                }

            });



            if (this.state.editingEmployee) {

                await Api.put(`/hr/employees/${this.state.editingEmployee.id}/`, formData);

            } else {

                await Api.post('/hr/employees/', formData);

            }



            Utils.showToast('Employee saved successfully', 'success');

            this.closeEmployeeModal();

            this.loadEmployees();

        } catch (error) {

            Utils.showToast('Failed to save employee. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save';

        }

    },



    editEmployee(id) {
        id = Number(id);

        const emp = this.state.employees.find(e => e.id === id);

        if (emp) {
            this.openEmployeeModal(emp);
        }
    },



    async viewEmployee(id) {
        try {
            const emp = await Api.get(`/hr/employees/${id}/`);

            // Open existing modal
            this.openEmployeeModal(emp);

            // Change title
            document.getElementById("employeeModalTitle").textContent = "View Employee";

            // Disable all fields
            document.querySelectorAll("#employeeForm input, #employeeForm select, #employeeForm textarea").forEach(el => {
                el.disabled = true;
            });

            // Hide Save button
            document.getElementById("employeeSubmitBtn").style.display = "none";

        } catch (error) {
            Utils.showToast("Failed to load employee details", "danger");
        }
    },



    async loadDesignations() {
        // Designations are already loaded, just filter
        this.populateDesignationSelect();
    },

    goTo(page) {
        this.state.page = page;
        this.loadEmployees();
    },

    // Create User Modal functions
    async openCreateUserModal() {
        document.getElementById('createUserForm').reset();

        // Populate roles from database
        const roleSelect = document.getElementById('newUserRole');
        roleSelect.innerHTML = '<option value="">Loading roles...</option>';

        // Get current user's role
        const currentRole = Auth.getRole();

        // Ensure roles are loaded
        let roles = this.state.roles;
        if (!roles || !Array.isArray(roles) || roles.length === 0) {
            try {
                const rolesResponse = await Api.get('/auth/roles/');
                roles = rolesResponse.results || rolesResponse;
                this.state.roles = roles;
                console.log('Fetched roles:', roles);
            } catch (e) {
                console.error('Failed to load roles:', e);
                roleSelect.innerHTML = '<option value="">Failed to load roles</option>';
                return;
            }
        }

        // Filter roles based on current user's permissions
        const allowedRoles = {
            'hr_manager': ['faculty', 'admin_staff', 'accountant'],
            'principal': ['faculty', 'hod'],
            'super_admin': ['faculty', 'hod', 'admin_staff', 'accountant', 'hr_manager', 'principal']
        };

        const allowed = allowedRoles[currentRole] || [];

        roleSelect.innerHTML = '<option value="">Select Role</option>';

        // Ensure roles is an array before using forEach
        const rolesArray = Array.isArray(roles) ? roles : [];

        rolesArray.forEach(role => {
            // Show all roles if super_admin, otherwise filter by allowed roles
            if (currentRole === 'super_admin' || allowed.includes(role.name)) {
                const option = document.createElement('option');
                option.value = role.name;
                option.textContent = role.display_name || role.name;
                roleSelect.appendChild(option);
            }
        });

        document.getElementById('createUserModal').classList.add('active');
    },

    closeCreateUserModal() {
        document.getElementById('createUserModal').classList.remove('active');
        document.getElementById('createUserForm').reset();
    },

    async createNewUser() {
        const form = document.getElementById('createUserForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const password = document.getElementById('newUserPassword').value;
        const passwordConfirm = document.getElementById('newUserPasswordConfirm').value;

        if (password !== passwordConfirm) {
            Utils.showToast('Passwords do not match', 'danger');
            return;
        }

        if (password.length < 8) {
            Utils.showToast('Password must be at least 8 characters', 'danger');
            return;
        }

        const roleName = document.getElementById('newUserRole').value;

        if (!roleName) {
            Utils.showToast('Please select a role', 'danger');
            return;
        }

        // Get role ID from loaded roles
        const roleObj = this.state.roles.find(r => r.name === roleName);
        if (!roleObj) {
            Utils.showToast('Invalid role selected', 'danger');
            return;
        }

        try {
            const data = {
                email: document.getElementById('newUserEmail').value,
                username: document.getElementById('newUserUsername').value,
                first_name: document.getElementById('newUserFirstName').value,
                last_name: document.getElementById('newUserLastName').value,
                role_id: roleObj.id,
                phone: document.getElementById('newUserPhone').value,
                password: password,
                password_confirm: passwordConfirm
            };

            const btn = document.getElementById('createUserSubmitBtn');
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Creating...';

            // Use the appropriate endpoint based on user role
            const currentUserRole = Auth.getRole();
            const endpoint = currentUserRole === 'hr_manager' ? '/auth/users/hr-create/' : '/auth/users/faculty-hod/';
            await Api.post(endpoint, data);

            Utils.showToast('User account created successfully! Now create the employee record.', 'success');
            this.closeCreateUserModal();

            // Reload users list
            try {
                const userResponse = await Api.get('/auth/users/', {
                    role__in: 'faculty,hod,admin_staff,accountant,hr_manager,principal',
                    page_size: 500
                });
                this.state.users = userResponse.results || userResponse;
                this.populateUserSelect();
            } catch (e) {
                console.log('Could not reload users:', e);
            }

            // Open employee modal to create employee record
            this.openEmployeeModal();

        } catch (error) {
            Utils.showToast('Failed to create user. ' + (error.data?.detail || ''), 'danger');
        } finally {
            const btn = document.getElementById('createUserSubmitBtn');
            btn.disabled = false;
            btn.innerHTML = 'Create Account';
        }
    },

    async resetPassword(userId, userName) {
        if (!Auth.hasAnyRole('super_admin', 'platform_admin')) {
            Utils.showToast('Only Super Admin can reset passwords', 'danger');
            return;
        }

        const confirmed = await Utils.confirm(`Generate a new password for "${userName}"? Their old password will stop working immediately.`);
        if (!confirmed) return;

        try {
            const response = await Api.post(`/auth/users/${userId}/reset-password/`, {});

            document.getElementById('resetPasswordName').textContent = userName;
            document.getElementById('resetPasswordUsername').textContent = response.username || '-';
            document.getElementById('resetPasswordValue').textContent = response.password || '-';
            document.getElementById('resetPasswordModal').classList.add('active');
        } catch (error) {
            Utils.showToast(error.data?.detail || 'Failed to reset password', 'danger');
        }
    },

    closeResetPasswordModal() {
        const modal = document.getElementById('resetPasswordModal');
        if (modal) modal.classList.remove('active');
        document.getElementById('resetPasswordValue').textContent = '';
        document.getElementById('resetPasswordUsername').textContent = '';
    },

    async copyResetPassword() {
        const password = document.getElementById('resetPasswordValue').textContent.trim();
        if (!password) return;
        try {
            await navigator.clipboard.writeText(password);
            Utils.showToast('Password copied to clipboard', 'success');
        } catch (e) {
            const textarea = document.createElement('textarea');
            textarea.value = password;
            document.body.appendChild(textarea);
            textarea.select();
            document.execCommand('copy');
            document.body.removeChild(textarea);
            Utils.showToast('Password copied to clipboard', 'success');
        }
    }

};

