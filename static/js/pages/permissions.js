const Permissions = {

    state: {

        currentRoleId: null,

        modules: [

            'academic_years', 'degree_levels', 'departments', 'programs', 'semesters', 'sections',

            'subjects', 'course_subjects', 'faculty_allocations', 'students', 'student_documents',

            'promotions', 'timetable', 'attendance', 'assignments', 'submissions', 'examinations',

            'marks_entry', 'results', 'fee_structures', 'fee_collections', 'scholarships',

            'employees', 'payroll', 'leave_management', 'notifications', 'reports', 'users',

            'roles', 'permissions', 'audit_logs'

        ],

        permissions: ['can_create', 'can_view', 'can_update', 'can_delete', 'can_approve', 'can_export']

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Only Super Admin should see this page

        if (!Auth.hasRole('super_admin')) {

            document.querySelector('.content').innerHTML = `

                <div class="error-container">

                    <div class="error-icon">🔒</div>

                    <p class="error-message">You don't have permission to access this page.</p>

                </div>

            `;

            return;

        }



        this.bindEvents();

        this.loadRoles();

    },



    bindEvents() {

        const roleSelect = document.getElementById('roleSelect');

        if (roleSelect) {

            roleSelect.addEventListener('change', (e) => {

                this.state.currentRoleId = e.target.value;

                if (this.state.currentRoleId) {

                    this.loadPermissions(this.state.currentRoleId);

                }

            });

        }



        const saveBtn = document.getElementById('savePermissionsBtn');

        if (saveBtn) {

            saveBtn.addEventListener('click', () => this.handleSave());

        }

    },



    async loadRoles() {

        const roleSelect = document.getElementById('roleSelect');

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



            if (roles.length > 0) {

                roleSelect.value = String(roles[0].id);

                this.state.currentRoleId = roles[0].id;

                this.loadPermissions(roles[0].id);

            }



        } catch (error) {

            Utils.showToast('Failed to load roles', 'danger');

        }

    },



    async loadPermissions(roleId) {

        const tableBody = document.getElementById('permissions-table-body');

        if (!tableBody) return;



        tableBody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading permissions...</td></tr>';



        try {

            const response = await Api.get('/auth/permissions/', { role: roleId });

            const permissions = response.results || response;



            this.renderPermissionsTable(permissions);

        } catch (error) {

            tableBody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load permissions</td></tr>';

        }

    },



    renderPermissionsTable(permissions) {

        const tableBody = document.getElementById('permissions-table-body');

        if (!tableBody) return;



        if (!permissions || permissions.length === 0) {

            tableBody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No permissions found</td></tr>';

            return;

        }



        // Create a map for quick lookup

        const permMap = {};

        permissions.forEach(p => {

            permMap[p.module] = p;

        });



        tableBody.innerHTML = this.state.modules.map(module => {

            const perm = permMap[module] || {};

            const moduleName = module.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());



            return `

                <tr>

                    <td><strong>${Utils.escapeHtml(moduleName)}</strong></td>

                    <td class="text-center">

                        <input type="checkbox" class="perm-checkbox" data-module="${module}" data-perm="can_create" ${perm.can_create ? 'checked' : ''}>

                    </td>

                    <td class="text-center">

                        <input type="checkbox" class="perm-checkbox" data-module="${module}" data-perm="can_view" ${perm.can_view ? 'checked' : ''}>

                    </td>

                    <td class="text-center">

                        <input type="checkbox" class="perm-checkbox" data-module="${module}" data-perm="can_update" ${perm.can_update ? 'checked' : ''}>

                    </td>

                    <td class="text-center">

                        <input type="checkbox" class="perm-checkbox" data-module="${module}" data-perm="can_delete" ${perm.can_delete ? 'checked' : ''}>

                    </td>

                    <td class="text-center">

                        <input type="checkbox" class="perm-checkbox" data-module="${module}" data-perm="can_approve" ${perm.can_approve ? 'checked' : ''}>

                    </td>

                    <td class="text-center">

                        <input type="checkbox" class="perm-checkbox" data-module="${module}" data-perm="can_export" ${perm.can_export ? 'checked' : ''}>

                    </td>

                </tr>

            `;

        }).join('');

    },



    async handleSave() {

        if (!this.state.currentRoleId) {

            Utils.showToast('Please select a role first', 'warning');

            return;

        }



        const saveBtn = document.getElementById('savePermissionsBtn');

        const btnText = saveBtn.querySelector('.btn-text');

        const originalText = btnText.textContent;



        saveBtn.disabled = true;

        btnText.textContent = 'Saving...';



        try {

            const checkboxes = document.querySelectorAll('.perm-checkbox');

            const permissionsData = {};



            checkboxes.forEach(checkbox => {

                const module = checkbox.dataset.module;

                const perm = checkbox.dataset.perm;



                if (!permissionsData[module]) {

                    permissionsData[module] = {

                        role: parseInt(this.state.currentRoleId),

                        module: module

                    };

                }



                permissionsData[module][perm] = checkbox.checked;

            });



            const payload = Object.values(permissionsData);



            await Api.post('/auth/permissions/bulk-update/', { permissions: payload });

            Utils.showToast('Permissions updated successfully', 'success');

        } catch (error) {

            Utils.showToast(error.data?.detail || 'Failed to update permissions', 'danger');

        } finally {

            saveBtn.disabled = false;

            btnText.textContent = originalText;

        }

    }

};

