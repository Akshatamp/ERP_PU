const SalaryStructure = {

    state: {

        components: [],

        structures: [],

        designations: [],

        academicYears: [],

        editingComponent: null,

        editingStructure: null

    },



    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        console.log('[SalaryStructure.init] User role:', role);

        if (!['super_admin', 'admin_staff', 'hr_manager'].includes(role)) {
            Utils.showToast('Access denied', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        // Show add buttons only for super_admin and hr_manager
        const canAdd = Auth.hasAnyRole('super_admin', 'hr_manager');
        console.log('[SalaryStructure.init] canAdd:', canAdd, 'for role:', role);

        const addComponentBtn = document.getElementById('addComponentBtn');
        const addStructureBtn = document.getElementById('addStructureBtn');

        console.log('[SalaryStructure.init] addComponentBtn:', addComponentBtn, 'addStructureBtn:', addStructureBtn);

        // Force button visibility for debugging
        if (canAdd) {
            if (addComponentBtn) {
                addComponentBtn.style.display = 'inline-flex';
                addComponentBtn.style.visibility = 'visible';
                addComponentBtn.style.opacity = '1';
                console.log('[SalaryStructure.init] addComponentBtn display set to:', addComponentBtn.style.display);
            }
            if (addStructureBtn) {
                addStructureBtn.style.display = 'inline-flex';
                addStructureBtn.style.visibility = 'visible';
                addStructureBtn.style.opacity = '1';
                console.log('[SalaryStructure.init] addStructureBtn display set to:', addStructureBtn.style.display);
            }
        } else {
            if (addComponentBtn) addComponentBtn.style.display = 'none';
            if (addStructureBtn) addStructureBtn.style.display = 'none';
            console.log('[SalaryStructure.init] Buttons hidden - user does not have add permission');
        }

        this.bindEvents();
        this.loadInitialData();
    },



    bindEvents() {
        console.log('[SalaryStructure.bindEvents] Binding events...');

        const addComponentBtn = document.getElementById('addComponentBtn');
        const addStructureBtn = document.getElementById('addStructureBtn');
        const componentSubmitBtn = document.getElementById('componentSubmitBtn');
        const structureSubmitBtn = document.getElementById('structureSubmitBtn');
        const structureBasic = document.getElementById('structureBasic');

        console.log('[SalaryStructure.bindEvents] Buttons found:', {
            addComponentBtn,
            addStructureBtn,
            componentSubmitBtn,
            structureSubmitBtn,
            structureBasic
        });

        if (addComponentBtn) {
            addComponentBtn.addEventListener('click', () => {
                console.log('[addComponentBtn] Clicked!');
                this.openComponentModal();
            });
        }
        if (componentSubmitBtn) {
            componentSubmitBtn.addEventListener('click', () => this.saveComponent());
        }

        if (addStructureBtn) {
            addStructureBtn.addEventListener('click', () => {
                console.log('[addStructureBtn] Clicked!');
                this.openStructureModal();
            });
        }
        if (structureSubmitBtn) {
            structureSubmitBtn.addEventListener('click', () => this.saveStructure());
        }

        if (structureBasic) {
            structureBasic.addEventListener('input', () => this.calculateSalaryPreview());
        }

        // Add designation change listener to auto-fill basic pay
        const structureDesignation = document.getElementById('structureDesignation');
        if (structureDesignation) {
            structureDesignation.addEventListener('change', (e) => this.onDesignationChange(e));
        }

        console.log('[SalaryStructure.bindEvents] Events bound successfully');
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

            console.log('[loadComponents] Loaded components:', this.state.components);

            this.renderComponents();

        } catch (error) {

            console.error('Failed to load components:', error);

        }

    },



    renderComponents() {
        const tbody = document.getElementById('componentsTable');
        const canEdit = Auth.hasAnyRole('super_admin', 'hr_manager');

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
                <td>${comp.calculation_type === 'fixed' ? Utils.formatCurrency(comp.calculation_value) : comp.calculation_value + '%'}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="SalaryStructure.editComponent('${comp.id}')" ${!canEdit ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="SalaryStructure.deleteComponent('${comp.id}')" ${!canEdit ? 'disabled' : ''}>
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>

        `).join('');

    },



    openComponentModal(component = null) {
        console.log('[SalaryStructure.openComponentModal] Called with component:', component);
        this.state.editingComponent = component;

        if (component) {
            document.getElementById('componentModalTitle').textContent = 'Edit Component';
            document.getElementById('componentId').value = component.id;
            document.getElementById('componentName').value = component.name;
            document.getElementById('componentCode').value = component.code;
            document.getElementById('componentType').value = component.component_type;
            document.getElementById('componentCalcType').value = component.calculation_type;
            document.getElementById('componentValue').value = component.calculation_value;
            document.getElementById('componentDescription').value = component.description || '';
        } else {
            document.getElementById('componentModalTitle').textContent = 'Add Component';
            document.getElementById('componentForm').reset();
            document.getElementById('componentId').value = '';
        }

        const modal = document.getElementById('componentModal');
        console.log('[SalaryStructure.openComponentModal] Modal element:', modal);
        if (modal) {
            modal.style.display = 'flex';
            modal.classList.add('active');  // Add this to make modal visible
            console.log('[SalaryStructure.openComponentModal] Modal display set to flex and active class added');
        } else {
            console.error('[SalaryStructure.openComponentModal] Modal element not found!');
        }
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
            calculation_value: parseFloat(document.getElementById('componentValue').value)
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

            const modal = document.getElementById('componentModal');
            modal.style.display = 'none';
            modal.classList.remove('active');

            await this.loadComponents();

        } catch (error) {

            Utils.showToast('Failed to save component. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save';

        }

    },



    editComponent(id) {
        console.log('[SalaryStructure.editComponent] Called with id:', id, 'Type:', typeof id);
        console.log('[SalaryStructure.editComponent] Available components:', this.state.components);
        // Convert both to string for comparison to handle type mismatches
        const comp = this.state.components.find(c => String(c.id) === String(id));
        console.log('[SalaryStructure.editComponent] Found component:', comp);
        if (comp) {
            this.openComponentModal(comp);
        } else {
            console.error('[SalaryStructure.editComponent] Component not found with id:', id);
        }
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
            console.log('[SalaryStructure.loadStructures] Fetching structures...');
            const response = await Api.get('/hr/salary-structures/');
            this.state.structures = response.results || response;
            console.log('[SalaryStructure.loadStructures] Loaded structures:', this.state.structures);
            this.renderStructures();
        } catch (error) {
            console.error('[SalaryStructure.loadStructures] Failed to load structures:', error);
        }
    },



    renderStructures() {
        const tbody = document.getElementById('structuresTable');
        const canEdit = Auth.hasAnyRole('super_admin', 'hr_manager');

        if (!this.state.structures || this.state.structures.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No structures found</td></tr>';
            return;
        }



        tbody.innerHTML = this.state.structures.map(struct => `

            <tr class="${struct.is_active === false ? 'table-muted' : ''}">
                <td>${Utils.escapeHtml(struct.designation_name || '-')}</td>
                <td>${Utils.escapeHtml(struct.academic_year_name || '-')}</td>
                <td>${Utils.formatCurrency(struct.basic_pay)}</td>
                <td class="text-success">${Utils.formatCurrency(struct.total_earnings || 0)}</td>
                <td class="text-danger">${Utils.formatCurrency(struct.total_deductions || 0)}</td>
                <td class="font-weight-bold">${Utils.formatCurrency(struct.net_salary || 0)}</td>
                <td>${struct.is_active === false ? '<span class="badge badge-secondary">Inactive</span>' : '<span class="badge badge-success">Active</span>'}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="SalaryStructure.editStructure('${struct.id}')" ${!canEdit ? 'disabled' : ''} title="Edit">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm ${struct.is_active === false ? 'btn-success' : 'btn-warning'}" onclick="SalaryStructure.toggleStructureStatus('${struct.id}', ${struct.is_active === false ? 'true' : 'false'})" ${!canEdit ? 'disabled' : ''} title="${struct.is_active === false ? 'Activate' : 'Deactivate'}">
                        <i class="fas ${struct.is_active === false ? 'fa-check' : 'fa-ban'}"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="SalaryStructure.deleteStructure('${struct.id}')" ${!canEdit ? 'disabled' : ''} title="Delete">
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>

        `).join('');

    },



    onDesignationChange(event) {
        const selectedOption = event.target.options[event.target.selectedIndex];
        const minSalary = selectedOption.dataset.minSalary || 0;
        const basicPayInput = document.getElementById('structureBasic');

        // Auto-fill basic pay with min_salary from designation
        if (minSalary > 0 && basicPayInput) {
            basicPayInput.value = minSalary;
            // Recalculate salary preview with the new basic pay
            this.calculateSalaryPreview();
        }
    },



    async loadDesignations() {
        try {
            const response = await Api.get('/hr/designations/');
            this.state.designations = response.results || response;
            console.log('[SalaryStructure.loadDesignations] Loaded designations:', this.state.designations);
        } catch (error) {
            console.error('Failed to load designations:', error);
        }
    },



    async loadAcademicYears() {
        try {
            const response = await Api.get('/academic/academic-years/');
            this.state.academicYears = response.results || response;
            console.log('[SalaryStructure.loadAcademicYears] Loaded academic years:', this.state.academicYears);
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },



    openStructureModal(structure = null) {

        this.state.editingStructure = structure;



        // Populate dropdowns
        console.log('[SalaryStructure.openStructureModal] Populating dropdowns...');
        console.log('[SalaryStructure.openStructureModal] Designations:', this.state.designations);
        console.log('[SalaryStructure.openStructureModal] Academic years:', this.state.academicYears);

        const desigSelect = document.getElementById('structureDesignation');
        desigSelect.innerHTML = '<option value="">Select Designation</option>';
        this.state.designations.forEach(d => {
            const option = document.createElement('option');
            option.value = d.id;
            // Store min_salary in data attribute for auto-fill
            option.dataset.minSalary = d.min_salary || 0;
            // Use 'name' or 'title' depending on what the API returns
            option.textContent = Utils.escapeHtml(d.name || d.title || d.id);
            desigSelect.appendChild(option);
        });
        console.log('[SalaryStructure.openStructureModal] Designation options added:', desigSelect.options.length);

        const yearSelect = document.getElementById('structureYear');
        yearSelect.innerHTML = '<option value="">Select Year</option>';
        this.state.academicYears.forEach(y => {
            const option = document.createElement('option');
            option.value = y.id;
            // Use 'name' or 'year' depending on what the API returns
            option.textContent = Utils.escapeHtml(y.name || y.year || y.id);
            yearSelect.appendChild(option);
        });
        console.log('[SalaryStructure.openStructureModal] Academic year options added:', yearSelect.options.length);



        // Prepare existing values for editing (empty for new structure)
        let existingValues = {};
        if (structure) {
            // Backend returns components as a dictionary
            // Format: { 'BASIC': {'type': 'fixed', 'value': 10000}, 'HRA': {...} }
            existingValues = structure.components || {};
        }

        // Build component values with existing or default values
        this.buildComponentValuesContainer(existingValues);



        if (structure) {

            document.getElementById('structureModalTitle').textContent = 'Edit Salary Structure';

            document.getElementById('structureId').value = structure.id;

            document.getElementById('structureDesignation').value = structure.designation || '';

            document.getElementById('structureYear').value = structure.academic_year || '';

            document.getElementById('structureBasic').value = structure.basic_pay || '';

        } else {

            document.getElementById('structureModalTitle').textContent = 'Add Salary Structure';

            document.getElementById('structureForm').reset();

            document.getElementById('structureId').value = '';

        }



        this.calculateSalaryPreview();

        const modal = document.getElementById('structureModal');
        console.log('[SalaryStructure.openStructureModal] Modal element:', modal);
        if (modal) {
            modal.style.display = 'flex';
            modal.classList.add('active');  // Add this to make modal visible
            console.log('[SalaryStructure.openStructureModal] Modal display set to flex and active class added');
        } else {
            console.error('[SalaryStructure.openStructureModal] Modal element not found!');
        }

    },



    buildComponentValuesContainer(existingValues = {}) {

        const container = document.getElementById('componentValuesContainer');

        container.innerHTML = '';



        if (!this.state.components || this.state.components.length === 0) {

            container.innerHTML = '<p class="text-secondary">No components available. Please add components first.</p>';

            return;

        }



        // Separate earnings and deductions
        const earnings = this.state.components.filter(c => c.component_type === 'earning');
        const deductions = this.state.components.filter(c => c.component_type === 'deduction');



        // Helper to create component row
        const createComponentRow = (comp) => {
            const div = document.createElement('div');
            div.className = 'component-row';
            // Use existing value if provided, otherwise use default calculation_value from component
            const defaultValue = existingValues[comp.code]?.value || comp.calculation_value || 0;

            console.log('[buildComponentValuesContainer] Component:', comp.name, 'calculation_value:', comp.calculation_value, 'defaultValue:', defaultValue);

            div.innerHTML = `
                <div>
                    <label style="font-size: 13px; font-weight: 500;">${Utils.escapeHtml(comp.name)}</label>
                    <span class="text-secondary" style="font-size: 12px;">(${comp.calculation_type === 'fixed' ? 'Fixed' : '% of Basic'})</span>
                </div>
                <input type="number" id="comp_val_${comp.id}" class="form-control" step="0.01" min="0"
                    placeholder="${comp.calculation_type === 'fixed' ? 'Amount' : '%'}"
                    value="${defaultValue}"
                    data-comp-id="${comp.id}" data-comp-type="${comp.component_type}" data-calc-type="${comp.calculation_type}"
                    oninput="SalaryStructure.calculateSalaryPreview()">
            `;
            return div;
        };



        // Add earnings section
        if (earnings.length > 0) {
            const earningsHeader = document.createElement('div');
            earningsHeader.className = 'component-section-header';
            earningsHeader.innerHTML = '<h4 style="color: var(--success); font-size: 14px; margin: 10px 0;">Earnings</h4>';
            container.appendChild(earningsHeader);

            earnings.forEach(comp => {
                container.appendChild(createComponentRow(comp));
            });
        }



        // Add deductions section
        if (deductions.length > 0) {
            const deductionsHeader = document.createElement('div');
            deductionsHeader.className = 'component-section-header';
            deductionsHeader.innerHTML = '<h4 style="color: var(--danger); font-size: 14px; margin: 15px 0 10px;">Deductions</h4>';
            container.appendChild(deductionsHeader);

            deductions.forEach(comp => {
                container.appendChild(createComponentRow(comp));
            });
        }

    },



    calculateSalaryPreview() {

        const basicPay = parseFloat(document.getElementById('structureBasic').value) || 0;

        let totalEarnings = basicPay;

        let totalDeductions = 0;

        let actualBasicPay = basicPay; // This will be used for percentage calculations



        this.state.components.forEach(comp => {

            const input = document.getElementById(`comp_val_${comp.id}`);

            if (!input) return;



            const value = parseFloat(input.value) || 0;

            let calculatedValue = 0;



            // Check if this is a basic salary component (by code name)
            const isBasicSalaryComponent = comp.code && (comp.code.toUpperCase().includes('BASIC') || comp.code.toLowerCase().includes('basic'));



            if (comp.calculation_type === 'fixed') {

                calculatedValue = value;



                // If this is a basic salary component and has a value, use it as the base
                if (isBasicSalaryComponent && value > 0) {

                    // Replace the basic_pay in total earnings with this component's value

                    // Subtract the original basic_pay and add this component's value

                    totalEarnings = totalEarnings - basicPay + value;

                    // Use this as the base for percentage calculations

                    actualBasicPay = value;

                }

            } else {

                // For percentage components, use the actual basic pay (which might be from a basic salary component)

                calculatedValue = (actualBasicPay * value) / 100;

            }



            // Only add to total if it's NOT a basic salary component (already handled above)

            if (!isBasicSalaryComponent) {

                if (comp.component_type === 'earning') {

                    totalEarnings += calculatedValue;

                } else {

                    totalDeductions += calculatedValue;

                }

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



        // Build component values in the format expected by the backend
        // Backend expects: { 'CODE': { 'type': 'fixed|percentage_of_basic', 'value': 10000 } }
        const components = {};
        this.state.components.forEach(comp => {
            const input = document.getElementById(`comp_val_${comp.id}`);
            if (input && input.value) {
                components[comp.code] = {
                    type: comp.calculation_type,
                    value: parseFloat(input.value)
                };
            }
        });

        const data = {
            designation: document.getElementById('structureDesignation').value,
            academic_year: document.getElementById('structureYear').value,
            basic_pay: parseFloat(document.getElementById('structureBasic').value),
            components: components
        };



        const btn = document.getElementById('structureSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';



        try {
            console.log('[SalaryStructure.saveStructure] Saving structure with data:', data);
            if (this.state.editingStructure) {
                await Api.put(`/hr/salary-structures/${this.state.editingStructure.id}/`, data);
            } else {
                await Api.post('/hr/salary-structures/', data);
            }

            Utils.showToast('Salary structure saved successfully', 'success');

            const modal = document.getElementById('structureModal');
            modal.style.display = 'none';
            modal.classList.remove('active');

            console.log('[SalaryStructure.saveStructure] Reloading structures...');
            await this.loadStructures();
            console.log('[SalaryStructure.saveStructure] Structures reloaded:', this.state.structures);

        } catch (error) {
            console.error('[SalaryStructure.saveStructure] Error saving structure:', error);
            Utils.showToast('Failed to save structure. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Save Structure';

        }

    },



    editStructure(id) {
        console.log('[SalaryStructure.editStructure] Called with id:', id, 'Type:', typeof id);
        console.log('[SalaryStructure.editStructure] Available structures:', this.state.structures);
        // Convert both to string for comparison to handle type mismatches
        const struct = this.state.structures.find(s => String(s.id) === String(id));
        console.log('[SalaryStructure.editStructure] Found structure:', struct);
        if (struct) {
            this.openStructureModal(struct);
        } else {
            console.error('[SalaryStructure.editStructure] Structure not found with id:', id);
        }
    },



    async deleteStructure(id) {

        const struct = this.state.structures.find(s => String(s.id) === String(id));

        const confirmMsg = struct && struct.payroll_count && struct.payroll_count > 0
            ? `This salary structure has ${struct.payroll_count} payroll record(s). Deleting it will also delete those records. Continue?`
            : 'Are you sure you want to delete this salary structure?';

        const confirmed = await Utils.confirm(confirmMsg);

        if (!confirmed) return;



        try {

            await Api.delete(`/hr/salary-structures/${id}/`);

            Utils.showToast('Salary structure deleted successfully', 'success');

            await this.loadStructures();

        } catch (error) {

            // Check if it's a payroll constraint error
            if (error.data?.detail?.includes('payroll record')) {

                // Offer to deactivate instead
                const deactivate = await Utils.confirm(

                    'Cannot delete structure with existing payroll records.\n\n' +

                    'Would you like to deactivate it instead? It will no longer be available for new payrolls.'

                );

                if (deactivate) {

                    await this.toggleStructureStatus(id, false);

                }

            } else {

                Utils.showToast(error.data?.detail || 'Failed to delete structure', 'danger');

            }

        }

    },



    async toggleStructureStatus(id, isActive) {

        try {

            await Api.patch(`/hr/salary-structures/${id}/`, { is_active: isActive });

            Utils.showToast(isActive ? 'Salary structure activated' : 'Salary structure deactivated', 'success');

            await this.loadStructures();

        } catch (error) {

            Utils.showToast('Failed to update structure status', 'danger');

        }

    }

};

