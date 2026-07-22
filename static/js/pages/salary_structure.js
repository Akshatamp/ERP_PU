const SalaryStructure = {

    state: {

        components: [],

        structures: [],

        designations: [],

        academicYears: [],

        structureComponents: [],

        editingComponent: null,

        editingStructure: null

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

        document.getElementById('addComponentBtn').addEventListener('click', () => this.openComponentModal());

        document.getElementById('componentSubmitBtn').addEventListener('click', () => this.saveComponent());



        document.getElementById('addStructureBtn').addEventListener('click', () => this.openStructureModal());

        document.getElementById('structureSubmitBtn').addEventListener('click', () => this.saveStructure());



        document.getElementById('structureBasic').addEventListener('input', () => this.calculateSalaryPreview());

    },



    async loadInitialData() {

        try {

            await Promise.all([

                this.loadComponents(),

                this.loadStructures(),

                this.loadDesignations(),

                this.loadAcademicYears()

            ]);

        } catch (error) {

            console.error('Failed to load initial data:', error);

            Utils.showToast('Failed to load data', 'danger');

        }

    },



    async loadComponents() {

        try {

            const response = await Api.get('/hr/salary-components/');

            this.state.components = response.results || response;

            this.renderComponents();

        } catch (error) {

            console.error('Failed to load components:', error);

        }

    },



    renderComponents() {

        const tbody = document.getElementById('componentsTable');



        if (!this.state.components || this.state.components.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No components found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.components.map(comp => `

            <tr>

                <td>${Utils.escapeHtml(comp.name)}</td>

                <td><code>${Utils.escapeHtml(comp.code)}</code></td>

                <td>${comp.component_type === 'earning' ? '<span class="badge badge-success">Earning</span>' : '<span class="badge badge-danger">Deduction</span>'}</td>

                <td>${comp.calculation_type === 'fixed' ? 'Fixed Amount' : '% of Basic'}</td>

                <td>${comp.calculation_type === 'fixed' ? Utils.formatCurrency(comp.value) : comp.value + '%'}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="SalaryStructure.editComponent('${comp.id}')">

                        <i class="fas fa-edit"></i>

                    </button>

                    <button class="btn btn-sm btn-danger" onclick="SalaryStructure.deleteComponent('${comp.id}')">

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>

        `).join('');

    },



    openComponentModal(component = null) {

        this.state.editingComponent = component;



        if (component) {

            document.getElementById('componentModalTitle').textContent = 'Edit Component';

            document.getElementById('componentId').value = component.id;

            document.getElementById('componentName').value = component.name;

            document.getElementById('componentCode').value = component.code;

            document.getElementById('componentType').value = component.component_type;

            document.getElementById('componentCalcType').value = component.calculation_type;

            document.getElementById('componentValue').value = component.value;

            document.getElementById('componentDescription').value = component.description || '';

        } else {

            document.getElementById('componentModalTitle').textContent = 'Add Component';

            document.getElementById('componentForm').reset();

            document.getElementById('componentId').value = '';

        }



        document.getElementById('componentModal').style.display = 'flex';

    },



    async saveComponent() {

        const form = document.getElementById('componentForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        const data = {

            name: document.getElementById('componentName').value.trim(),

            code: document.getElementById('componentCode').value.trim().toUpperCase(),

            component_type: document.getElementById('componentType').value,

            calculation_type: document.getElementById('componentCalcType').value,

            value: parseFloat(document.getElementById('componentValue').value),

            description: document.getElementById('componentDescription').value.trim()

        };



        const btn = document.getElementById('componentSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {

            if (this.state.editingComponent) {

                await Api.put(`/hr/salary-components/${this.state.editingComponent.id}/`, data);

            } else {

                await Api.post('/hr/salary-components/', data);

            }



            Utils.showToast('Component saved successfully', 'success');

            document.getElementById('componentModal').style.display = 'none';

            await this.loadComponents();

        } catch (error) {

            Utils.showToast('Failed to save component. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save';

        }

    },



    editComponent(id) {

        const comp = this.state.components.find(c => c.id === id);

        if (comp) this.openComponentModal(comp);

    },



    async deleteComponent(id) {

        const confirmed = await Utils.confirm('Are you sure you want to delete this component?');

        if (!confirmed) return;



        try {

            await Api.delete(`/hr/salary-components/${id}/`);

            Utils.showToast('Component deleted successfully', 'success');

            await this.loadComponents();

        } catch (error) {

            Utils.showToast('Failed to delete component', 'danger');

        }

    },



    async loadStructures() {

        try {

            const response = await Api.get('/hr/salary-structures/');

            this.state.structures = response.results || response;

            this.renderStructures();

        } catch (error) {

            console.error('Failed to load structures:', error);

        }

    },



    renderStructures() {

        const tbody = document.getElementById('structuresTable');



        if (!this.state.structures || this.state.structures.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No structures found</td></tr>';

            return;

        }



        tbody.innerHTML = this.state.structures.map(struct => `

            <tr>

                <td>${Utils.escapeHtml(struct.designation_name || '-')}</td>

                <td>${Utils.escapeHtml(struct.academic_year_name || '-')}</td>

                <td>${Utils.formatCurrency(struct.basic_pay)}</td>

                <td class="text-success">${Utils.formatCurrency(struct.total_earnings || 0)}</td>

                <td class="text-danger">${Utils.formatCurrency(struct.total_deductions || 0)}</td>

                <td class="font-weight-bold">${Utils.formatCurrency(struct.net_salary || 0)}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="SalaryStructure.editStructure('${struct.id}')">

                        <i class="fas fa-edit"></i>

                    </button>

                    <button class="btn btn-sm btn-danger" onclick="SalaryStructure.deleteStructure('${struct.id}')">

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>

        `).join('');

    },



    async loadDesignations() {

        try {

            const response = await Api.get('/hr/designations/');

            this.state.designations = response.results || response;

        } catch (error) {

            console.error('Failed to load designations:', error);

        }

    },



    async loadAcademicYears() {

        try {

            const response = await Api.get('/academic/academic-years/');

            this.state.academicYears = response.results || response;

        } catch (error) {

            console.error('Failed to load academic years:', error);

        }

    },



    openStructureModal(structure = null) {

        this.state.editingStructure = structure;



        // Populate dropdowns

        const desigSelect = document.getElementById('structureDesignation');

        desigSelect.innerHTML = '<option value="">Select Designation</option>';

        this.state.designations.forEach(d => {

            const option = document.createElement('option');

            option.value = d.id;

            option.textContent = Utils.escapeHtml(d.name);

            desigSelect.appendChild(option);

        });



        const yearSelect = document.getElementById('structureYear');

        yearSelect.innerHTML = '<option value="">Select Year</option>';

        this.state.academicYears.forEach(y => {

            const option = document.createElement('option');

            option.value = y.id;

            option.textContent = Utils.escapeHtml(y.name);

            yearSelect.appendChild(option);

        });



        // Build component values

        this.buildComponentValuesContainer();



        if (structure) {

            document.getElementById('structureModalTitle').textContent = 'Edit Salary Structure';

            document.getElementById('structureId').value = structure.id;

            document.getElementById('structureDesignation').value = structure.designation || '';

            document.getElementById('structureYear').value = structure.academic_year || '';

            document.getElementById('structureBasic').value = structure.basic_pay || '';



            // Load existing component values

            this.state.structureComponents = structure.component_values || [];



            // Set values in the form

            this.state.structureComponents.forEach(compVal => {

                const input = document.getElementById(`comp_val_${compVal.component}`);

                if (input) input.value = compVal.value;

            });

        } else {

            document.getElementById('structureModalTitle').textContent = 'Add Salary Structure';

            document.getElementById('structureForm').reset();

            document.getElementById('structureId').value = '';

            this.state.structureComponents = [];

        }



        this.calculateSalaryPreview();

        document.getElementById('structureModal').style.display = 'flex';

    },



    buildComponentValuesContainer() {

        const container = document.getElementById('componentValuesContainer');

        container.innerHTML = '';



        if (!this.state.components || this.state.components.length === 0) {

            container.innerHTML = '<p class="text-secondary">No components available. Please add components first.</p>';

            return;

        }



        this.state.components.forEach(comp => {

            const div = document.createElement('div');

            div.className = 'component-row';

            div.innerHTML = `

                <div>

                    <label style="font-size: 13px; font-weight: 500;">${Utils.escapeHtml(comp.name)}</label>

                    <span class="text-secondary" style="font-size: 12px;">(${comp.calculation_type === 'fixed' ? 'Fixed' : '% of Basic'})</span>

                </div>

                <input type="number" id="comp_val_${comp.id}" class="form-control" step="0.01" min="0"

                    placeholder="${comp.calculation_type === 'fixed' ? 'Amount' : '%'}"

                    data-comp-id="${comp.id}" data-comp-type="${comp.component_type}" data-calc-type="${comp.calculation_type}"

                    oninput="SalaryStructure.calculateSalaryPreview()">

            `;

            container.appendChild(div);

        });

    },



    calculateSalaryPreview() {

        const basicPay = parseFloat(document.getElementById('structureBasic').value) || 0;

        let totalEarnings = basicPay;

        let totalDeductions = 0;



        this.state.components.forEach(comp => {

            const input = document.getElementById(`comp_val_${comp.id}`);

            if (!input) return;



            const value = parseFloat(input.value) || 0;

            let calculatedValue = 0;



            if (comp.calculation_type === 'fixed') {

                calculatedValue = value;

            } else {

                calculatedValue = (basicPay * value) / 100;

            }



            if (comp.component_type === 'earning') {

                totalEarnings += calculatedValue;

            } else {

                totalDeductions += calculatedValue;

            }

        });



        const netSalary = totalEarnings - totalDeductions;



        document.getElementById('totalEarningsPreview').textContent = Utils.formatCurrency(totalEarnings);

        document.getElementById('totalDeductionsPreview').textContent = Utils.formatCurrency(totalDeductions);

        document.getElementById('netSalaryPreview').textContent = Utils.formatCurrency(netSalary);

    },



    async saveStructure() {

        const form = document.getElementById('structureForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }



        // Build component values array

        const componentValues = [];

        this.state.components.forEach(comp => {

            const input = document.getElementById(`comp_val_${comp.id}`);

            if (input && input.value) {

                componentValues.push({

                    component: comp.id,

                    value: parseFloat(input.value)

                });

            }

        });



        const data = {

            designation: document.getElementById('structureDesignation').value,

            academic_year: document.getElementById('structureYear').value,

            basic_pay: parseFloat(document.getElementById('structureBasic').value),

            component_values: componentValues

        };



        const btn = document.getElementById('structureSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {

            if (this.state.editingStructure) {

                await Api.put(`/hr/salary-structures/${this.state.editingStructure.id}/`, data);

            } else {

                await Api.post('/hr/salary-structures/', data);

            }



            Utils.showToast('Salary structure saved successfully', 'success');

            document.getElementById('structureModal').style.display = 'none';

            await this.loadStructures();

        } catch (error) {

            Utils.showToast('Failed to save structure. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save Structure';

        }

    },



    editStructure(id) {

        const struct = this.state.structures.find(s => s.id === id);

        if (struct) this.openStructureModal(struct);

    },



    async deleteStructure(id) {

        const confirmed = await Utils.confirm('Are you sure you want to delete this salary structure?');

        if (!confirmed) return;



        try {

            await Api.delete(`/hr/salary-structures/${id}/`);

            Utils.showToast('Salary structure deleted successfully', 'success');

            await this.loadStructures();

        } catch (error) {

            Utils.showToast('Failed to delete structure', 'danger');

        }

    }

};

