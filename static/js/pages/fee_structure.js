const FeeStructure = {

    state: {

        components: [],

        structures: [],

        academicYears: [],

        departments: [],

        programs: [],

        years: [],

        selectedAcademicYear: null,

        selectedDepartment: null,

        selectedProgram: null,

        selectedYear: null,

        editingComponent: null,

        editingStructure: null,

        scienceDepartmentId: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        if (!['super_admin', 'admin_staff', 'accountant', 'principal', 'hod'].includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        // Block past due dates in the structure form picker
        this.setDueDateMin();

        this.bindEvents();

        this.loadComponents();

        this.loadFilters();

    },



    setDueDateMin() {
        // Prevent selecting a past due date when creating a fee structure
        const input = document.getElementById('structureDueDate');
        if (input) {
            input.min = new Date().toISOString().split('T')[0];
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



        // Components

        document.getElementById('addComponentBtn').addEventListener('click', () => this.openComponentModal());

        document.getElementById('componentModalClose').addEventListener('click', () => this.closeComponentModal());

        document.getElementById('componentCancelBtn').addEventListener('click', () => this.closeComponentModal());

        document.getElementById('componentModal').addEventListener('click', (e) => {

            if (e.target.id === 'componentModal') this.closeComponentModal();

        });

        document.getElementById('componentSubmitBtn').addEventListener('click', () => this.saveComponent());



        // Structures - Filters

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {

            this.state.selectedAcademicYear = e.target.value || null;

            this.state.selectedDepartment = null;

            this.state.selectedProgram = null;

            this.state.selectedYear = null;

            document.getElementById('departmentFilter').value = '';

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('programFilter').disabled = true;

            document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

            document.getElementById('yearFilter').disabled = true;

            document.getElementById('structuresCard').style.display = 'none';

            document.getElementById('noStructures').style.display = 'flex';

        });



        document.getElementById('departmentFilter').addEventListener('change', (e) => {

            this.state.selectedDepartment = e.target.value || null;

            this.state.selectedProgram = null;

            this.state.selectedYear = null;

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';



            if (e.target.value) {

                this.loadPrograms(e.target.value);

            } else {

                document.getElementById('programFilter').disabled = true;

                document.getElementById('yearFilter').disabled = true;

            }

            document.getElementById('structuresCard').style.display = 'none';

            document.getElementById('noStructures').style.display = 'flex';

        });



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.selectedProgram = e.target.value;

            this.state.selectedYear = null;

            document.getElementById('yearFilter').value = '';



            if (e.target.value) {

                this.loadYears(e.target.value);

            } else {

                document.getElementById('yearFilter').disabled = true;

                document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

            }

            document.getElementById('structuresCard').style.display = 'none';

            document.getElementById('noStructures').style.display = 'flex';

        });



        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.selectedYear = e.target.value || null;

        });



        document.getElementById('loadStructuresBtn').addEventListener('click', () => this.loadStructures());

        document.getElementById('addStructureBtn').addEventListener('click', () => this.openStructureModal());



        // Structure Modal

        document.getElementById('structureModalClose').addEventListener('click', () => this.closeStructureModal());

        document.getElementById('structureCancelBtn').addEventListener('click', () => this.closeStructureModal());

        document.getElementById('structureModal').addEventListener('click', (e) => {

            if (e.target.id === 'structureModal') this.closeStructureModal();

        });

        document.getElementById('structureSubmitBtn').addEventListener('click', () => this.saveStructure());



        // Structure form program change

        document.getElementById('structureProgram').addEventListener('change', (e) => {

            if (e.target.value) {

                this.loadStructureYears(e.target.value);

            } else {

                document.getElementById('structureYear').innerHTML = '<option value="">Select Year</option>';

                document.getElementById('structureYear').disabled = true;

                document.getElementById('structureComponent').innerHTML = '<option value="">Select Component</option>';

                document.getElementById('structureComponent').disabled = true;

            }

        });



        // Structure form academic year change - reload years for the selected program

        document.getElementById('structureAcademicYear').addEventListener('change', (e) => {

            const programId = document.getElementById('structureProgram').value;

            if (programId) {

                this.loadStructureYears(programId);

            } else {

                document.getElementById('structureYear').innerHTML = '<option value="">Select Year</option>';

                document.getElementById('structureYear').disabled = true;

            }

        });



        // Structure form year change - filter components by selected year

        document.getElementById('structureYear').addEventListener('change', (e) => {

            const programId = document.getElementById('structureProgram').value;

            const yearNumber = e.target.value;

            if (programId && yearNumber) {

                this.loadComponentsForYear(programId, yearNumber);

            } else {

                document.getElementById('structureComponent').innerHTML = '<option value="">Select Component</option>';

                document.getElementById('structureComponent').disabled = true;

            }

        });

    },



    async loadComponents() {

        const tbody = document.getElementById('componentsTableBody');

        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">Loading components...</td></tr>';



        try {

            const response = await Api.get('/fees/fee-components/');

            this.state.components = response.results || response;

            this.renderComponents();

        } catch (error) {

            console.error('Failed to load components:', error);

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load components</td></tr>';

        }

    },



    renderComponents() {

        const tbody = document.getElementById('componentsTableBody');



        if (!this.state.components || this.state.components.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No components found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.components.map(comp => `

            <tr>

                <td><code>${Utils.escapeHtml(comp.code || '-')}</code></td>

                <td>${Utils.escapeHtml(comp.name)}</td>

                <td><span class="badge fee-type-${comp.fee_type || 'other'}">${Utils.escapeHtml((comp.fee_type || 'other').replace('_', ' '))}</span></td>

                <td>${Utils.escapeHtml(comp.description || '-').substring(0, 50)}${comp.description && comp.description.length > 50 ? '...' : ''}</td>

                <td>${Utils.getStatusBadge(comp.is_active ? 'active' : 'inactive')}</td>

                <td>

                    <button class="btn btn-sm btn-light" onclick="FeeStructure.editComponent('${comp.id}')">

                        <i class="fas fa-edit"></i>

                    </button>

                    <button class="btn btn-sm btn-danger" onclick="FeeStructure.deleteComponent('${comp.id}')">

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>

        `).join('');

    },



    openComponentModal(component = null) {

        this.state.editingComponent = component;



        if (component) {

            document.getElementById('componentModalTitle').textContent = 'Edit Fee Component';

            document.getElementById('componentId').value = component.id;

            document.getElementById('componentCode').value = component.code || '';

            document.getElementById('componentName').value = component.name || '';

            document.getElementById('componentType').value = component.fee_type || '';

            document.getElementById('componentStatus').value = component.is_active ? 'active' : 'inactive';

            document.getElementById('componentDescription').value = component.description || '';

        } else {

            document.getElementById('componentModalTitle').textContent = 'Add Fee Component';

            document.getElementById('componentForm').reset();

            document.getElementById('componentId').value = '';

            document.getElementById('componentStatus').value = 'active';

        }



        document.getElementById('componentModal').classList.add('active');

    },



    closeComponentModal() {

        document.getElementById('componentModal').classList.remove('active');

        this.state.editingComponent = null;

    },



    async saveComponent() {

        const form = document.getElementById('componentForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const data = {

            code: document.getElementById('componentCode').value.trim(),

            name: document.getElementById('componentName').value.trim(),

            fee_type: document.getElementById('componentType').value,

            description: document.getElementById('componentDescription').value.trim(),

            is_active: document.getElementById('componentStatus').value === 'active'

        };



        const btn = document.getElementById('componentSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {

            if (this.state.editingComponent) {

                await Api.put(`/fees/fee-components/${this.state.editingComponent.id}/`, data);

            } else {

                await Api.post('/fees/fee-components/', data);

            }



            Utils.showToast(this.state.editingComponent ? 'Component updated' : 'Component added', 'success');

            this.closeComponentModal();

            this.loadComponents();

        } catch (error) {

            Utils.showToast('Failed to save component. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save';

        }

    },



    editComponent(id) {

        const comp = this.state.components.find(c => c.id == id);

        if (comp) this.openComponentModal(comp);

    },



    async deleteComponent(id) {

        const confirmed = await Utils.confirm('Are you sure you want to delete this component?');

        if (!confirmed) return;



        try {

            await Api.delete(`/fees/fee-components/${id}/`);

            Utils.showToast('Component deleted', 'success');

            this.loadComponents();

        } catch (error) {

            Utils.showToast('Failed to delete component. ' + (error.data?.detail || ''), 'danger');

        }

    },



    async loadFilters() {

        try {

            // Academic Years

            const ayResponse = await Api.get('/academic/academic-years/');

            this.state.academicYears = ayResponse.results || ayResponse;



            ['academicYearFilter', 'structureAcademicYear'].forEach(id => {

                const select = document.getElementById(id);

                select.innerHTML = '<option value="">Select Year</option>';

                this.state.academicYears.forEach(ay => {

                    const option = document.createElement('option');

                    option.value = ay.id;

                    option.textContent = Utils.escapeHtml(ay.year);

                    if (ay.is_current) option.selected = true;

                    select.appendChild(option);

                });

                if (id === 'academicYearFilter' && this.state.academicYears.find(ay => ay.is_current)) {

                    this.state.selectedAcademicYear = this.state.academicYears.find(ay => ay.is_current).id;

                }

            });



            // Departments

            const deptResponse = await Api.get('/academic/departments/');

            this.state.departments = deptResponse.results || deptResponse;

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
                this.state.selectedDepartment = scienceDept.id;
            }


            ['departmentFilter'].forEach(id => {

                const select = document.getElementById(id);

                select.innerHTML = '<option value="">Department</option>';

                this.state.departments.forEach(dept => {

                    const option = document.createElement('option');

                    option.value = dept.id;

                    option.textContent = Utils.escapeHtml(dept.name);

                    select.appendChild(option);

                });

                // Set Science as default
                if (scienceDept) {
                    select.value = scienceDept.id;
                }

            });



            // All Programs for structure modal

            const progResponse = await Api.get('/academic/programs/');

            this.state.programs = progResponse.results || progResponse;

            const progSelect = document.getElementById('structureProgram');

            progSelect.innerHTML = '<option value="">Select Program</option>';

            this.state.programs.forEach(prog => {

                const option = document.createElement('option');

                option.value = prog.id;

                option.textContent = Utils.escapeHtml(prog.name);

                progSelect.appendChild(option);

            });



            // All Active Components

            const compResponse = await Api.get('/fees/fee-components/?is_active=true');

            const compSelect = document.getElementById('structureComponent');

            compSelect.innerHTML = '<option value="">Select Component</option>';

            (compResponse.results || compResponse).forEach(comp => {

                const option = document.createElement('option');

                option.value = comp.id;

                option.textContent = `${Utils.escapeHtml(comp.code)} - ${Utils.escapeHtml(comp.name)}`;

                compSelect.appendChild(option);

            });



            document.getElementById('noStructures').style.display = 'flex';

        } catch (error) {

            console.error('Failed to load filters:', error);

        }

    },



    async loadPrograms(departmentId) {

        try {

            const response = await Api.get(`/academic/programs/?department=${departmentId}`);

            this.state.programs = response.results || response;

            const select = document.getElementById('programFilter');

            select.innerHTML = '<option value="">Program</option>';

            this.state.programs.forEach(prog => {

                const option = document.createElement('option');

                option.value = prog.id;

                option.textContent = Utils.escapeHtml(prog.name);

                select.appendChild(option);

            });

            select.disabled = false;

        } catch (error) {

            console.error('Failed to load programs:', error);

        }

    },



    async loadYears(programId) {

        try {

            const params = { program: programId };
            if (this.state.selectedAcademicYear) params.academic_year = this.state.selectedAcademicYear;

            const response = await Api.get('/academic/course-years/', params);

            this.state.years = response.results || response;

            const select = document.getElementById('yearFilter');

            select.innerHTML = '<option value="">Year</option>';

            this.state.years.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                const ayLabel = sem.academic_year_year ? ` (${Utils.escapeHtml(sem.academic_year_year)})` : '';

                option.textContent = Utils.escapeHtml(sem.name || `Year ${(sem.year_number || '')}`) + ayLabel;

                select.appendChild(option);

            });

            select.disabled = false;

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadStructureYears(programId) {

        try {

            const params = { program: programId };
            const modalAy = document.getElementById('structureAcademicYear').value;
            if (modalAy) params.academic_year = modalAy;

            const response = await Api.get('/academic/course-years/', params);

            const select = document.getElementById('structureYear');

            select.innerHTML = '<option value="">Select Year</option>';

            (response.results || response).forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.year_number;

                const ayLabel = sem.academic_year_year ? ` (${Utils.escapeHtml(sem.academic_year_year)})` : '';

                option.textContent = Utils.escapeHtml(sem.name || `Year ${(sem.year_number || '')}`) + ayLabel;

                select.appendChild(option);

            });

            select.disabled = false;

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadComponentsForYear(programId, yearNumber) {

        try {

            // Load all active components

            const compResponse = await Api.get('/fees/fee-components/?is_active=true');

            const allComponents = compResponse.results || compResponse;

            const compSelect = document.getElementById('structureComponent');

            compSelect.innerHTML = '<option value="">Select Component</option>';

            allComponents.forEach(comp => {

                const option = document.createElement('option');

                option.value = comp.id;

                option.textContent = `${Utils.escapeHtml(comp.code)} - ${Utils.escapeHtml(comp.name)}`;

                compSelect.appendChild(option);

            });

            compSelect.disabled = false;

        } catch (error) {

            console.error('Failed to load components:', error);

        }

    },



    async loadStructures() {

        if (!this.state.selectedYear) {

            Utils.showToast('Please select academic year, department, program, and year', 'warning');

            return;

        }



        const tbody = document.getElementById('structuresTableBody');

        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">Loading structures...</td></tr>';

        document.getElementById('structuresCard').style.display = 'block';

        document.getElementById('noStructures').style.display = 'none';



        try {

            const selectedYearObj = this.state.years.find(y => String(y.id) === String(this.state.selectedYear));

            const yearNum = selectedYearObj?.year_number;



            const response = await Api.get('/fees/fee-structures/', {

                program: this.state.selectedProgram,

                year_number: yearNum,

                academic_year: this.state.selectedAcademicYear

            });

            this.state.structures = response.results || response;

            this.renderStructures();

        } catch (error) {

            console.error('Failed to load structures:', error);

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load structures</td></tr>';

        }

    },



    renderStructures() {

        const tbody = document.getElementById('structuresTableBody');



        if (!this.state.structures || this.state.structures.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No fee structures found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.structures.map(struct => {

            const program = struct.program_details || struct.program_name || '-';

            const Year = struct.year_label || struct.year_details || struct.year_name || `Year ${struct.year_number || '-'}`;

            const component = struct.component_details || struct.component_name || '-';



            return `

                <tr>

                    <td>${Utils.escapeHtml(program)}</td>

                    <td>${Utils.escapeHtml(Year)}</td>

                    <td>${Utils.escapeHtml(component)}</td>

                    <td><strong>${Utils.formatCurrency(struct.amount || 0)}</strong></td>

                    <td>${struct.due_date ? Utils.formatDate(struct.due_date) : '-'}</td>

                    <td>

                        <button class="btn btn-sm btn-light" onclick="FeeStructure.editStructure('${struct.id}')">

                            <i class="fas fa-edit"></i>

                        </button>

                        <button class="btn btn-sm btn-danger" onclick="FeeStructure.deleteStructure('${struct.id}')">

                            <i class="fas fa-trash"></i>

                        </button>

                    </td>

                </tr>

            `;

        }).join('');

    },



    openStructureModal(structure = null) {

        this.state.editingStructure = structure;

        // Re-apply each time: today's date advances between page loads
        this.setDueDateMin();

        // When editing a legacy structure whose due date is already in the
        // past, relax the min so the row can still be opened and saved
        const dueDateInput = document.getElementById('structureDueDate');
        if (structure && structure.due_date) {
            const today = new Date().toISOString().split('T')[0];
            dueDateInput.min = structure.due_date < today ? structure.due_date : today;
        }



        if (structure) {

            document.getElementById('structureModalTitle').textContent = 'Edit Fee Structure';

            document.getElementById('structureId').value = structure.id;

            document.getElementById('structureAcademicYear').value = structure.academic_year || '';

            document.getElementById('structureProgram').value = structure.program || '';

            if (structure.program) this.loadStructureYears(structure.program);

            document.getElementById('structureYear').value = (structure.year_number || '');

            document.getElementById('structureComponent').value = structure.fee_component || '';

            document.getElementById('structureAmount').value = structure.amount || '';

            document.getElementById('structureDueDate').value = structure.due_date || '';

        } else {

            document.getElementById('structureModalTitle').textContent = 'Add Fee Structure';

            document.getElementById('structureForm').reset();

            document.getElementById('structureId').value = '';

            document.getElementById('structureYear').innerHTML = '<option value="">Select Year</option>';

            document.getElementById('structureYear').disabled = true;

        }



        document.getElementById('structureModal').classList.add('active');

    },



    closeStructureModal() {

        document.getElementById('structureModal').classList.remove('active');

        this.state.editingStructure = null;

    },



    async saveStructure() {

        const form = document.getElementById('structureForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const data = {

            academic_year: document.getElementById('structureAcademicYear').value,

            program: document.getElementById('structureProgram').value,

            year_number: parseInt(document.getElementById('structureYear').value) || 0,

            fee_component: document.getElementById('structureComponent').value,

            amount: parseFloat(document.getElementById('structureAmount').value) || 0,

            due_date: document.getElementById('structureDueDate').value

        };



        const btn = document.getElementById('structureSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {

            if (this.state.editingStructure) {

                await Api.put(`/fees/fee-structures/${this.state.editingStructure.id}/`, data);

            } else {

                await Api.post('/fees/fee-structures/', data);

            }



            Utils.showToast(this.state.editingStructure ? 'Structure updated' : 'Structure added', 'success');

            this.closeStructureModal();

            this.loadStructures();

        } catch (error) {

            Utils.showToast('Failed to save structure. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save';

        }

    },



    editStructure(id) {

        const struct = this.state.structures.find(s => s.id == id);

        if (struct) this.openStructureModal(struct);

    },



    async deleteStructure(id) {

        const confirmed = await Utils.confirm('Are you sure you want to delete this structure?');

        if (!confirmed) return;



        try {

            await Api.delete(`/fees/fee-structures/${id}/`);

            Utils.showToast('Structure deleted', 'success');

            this.loadStructures();

        } catch (error) {

            Utils.showToast('Failed to delete structure. ' + (error.data?.detail || ''), 'danger');

        }

    }

};

