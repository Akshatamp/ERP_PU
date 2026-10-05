const Laboratories = {

    state: {
        page: 1,
        buildingFilter: '',
        statusFilter: '',
        searchQuery: '',
        editingId: null,
        laboratories: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Show Create button for Super Admin
        const createBtn = document.getElementById('createBtn');
        if (Auth.hasRole('super_admin') && createBtn) {
            createBtn.style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadData();
    },

    bindEvents() {
        // Filter events
        document.getElementById('buildingFilter').addEventListener('change', (e) => {
            this.state.buildingFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.statusFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('searchInput').addEventListener('input', (e) => {
            this.state.searchQuery = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        // Create button event
        const createBtn = document.getElementById('createBtn');
        if (createBtn) {
            createBtn.addEventListener('click', () => this.openModal());
        }

        // Modal events
        const modalClose = document.getElementById('modalClose');
        const cancelBtn = document.getElementById('cancelBtn');
        const modal = document.getElementById('modal');

        if (modalClose) modalClose.addEventListener('click', () => this.closeModal());
        if (cancelBtn) cancelBtn.addEventListener('click', () => this.closeModal());
        if (modal) modal.addEventListener('click', (e) => {
            if (e.target.id === 'modal') this.closeModal();
        });

        const saveBtn = document.getElementById('saveBtn');
        if (saveBtn) saveBtn.addEventListener('click', (e) => this.handleSubmit(e));

        // has_systems checkbox toggle
        const hasSystemsCheckbox = document.getElementById('has_systems');
        if (hasSystemsCheckbox) {
            hasSystemsCheckbox.addEventListener('change', (e) => {
                const systemCountGroup = document.getElementById('systemCountGroup');
                if (systemCountGroup) {
                    systemCountGroup.style.display = e.target.checked ? 'block' : 'none';
                }
            });
        }
    },

    async loadData() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading...</td></tr>';

        try {
            const params = { page: this.state.page };

            if (this.state.buildingFilter) params.building = this.state.buildingFilter;
            if (this.state.statusFilter !== '') params.is_active = this.state.statusFilter === 'true';

            const response = await Api.get('/timetable/laboratories/', params);

            // Filter by search query client-side if needed
            let results = response.results || response;
            if (this.state.searchQuery) {
                const query = this.state.searchQuery.toLowerCase();
                results = results.filter(lab =>
                    (lab.lab_code && lab.lab_code.toLowerCase().includes(query)) ||
                    (lab.name && lab.name.toLowerCase().includes(query))
                );
            }

            this.renderTable(results);

            // Store buildings for filter
            this.populateFilters(response.results || response);

        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load laboratories</td></tr>';
            console.error('Failed to load data:', error);
        }
    },

    populateFilters(data) {
        // Populate building filter
        const buildings = [...new Set(data.map(item => item.building).filter(Boolean))];
        const buildingSelect = document.getElementById('buildingFilter');
        const currentValue = buildingSelect.value;

        buildingSelect.innerHTML = '<option value="">All Buildings</option>';
        buildings.forEach(building => {
            const option = document.createElement('option');
            option.value = building;
            option.textContent = Utils.escapeHtml(building);
            buildingSelect.appendChild(option);
        });

        // Restore selection if exists
        if (currentValue && buildings.includes(currentValue)) {
            buildingSelect.value = currentValue;
        }
    },

    renderTable(data) {
        const tbody = document.getElementById('tableBody');

        if (!data || data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No laboratories found</td></tr>';
            return;
        }

        const canEdit = Auth.hasRole('super_admin');

        tbody.innerHTML = data.map(item => `
            <tr>
                <td><strong>${Utils.escapeHtml(item.lab_code)}</strong></td>
                <td>${Utils.escapeHtml(item.name || '-')}</td>
                <td>${Utils.escapeHtml(item.building || '-')}</td>
                <td>${Utils.escapeHtml(item.lab_type || '-')}</td>
                <td>${item.capacity || '-'}</td>
                <td>
                    ${item.has_systems ?
                        `<span class="badge badge-info">${item.system_count || 0} Systems</span>` :
                        '<span class="text-secondary">-</span>'
                    }
                </td>
                <td>${item.is_active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-secondary">Inactive</span>'}</td>
                <td class="actions-cell">
                    <div class="action-buttons">
                        <button class="btn btn-sm btn-warning" onclick="Laboratories.editLaboratory('${item.id}')" ${!canEdit ? 'disabled' : ''} title="Edit">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button class="btn btn-sm btn-${item.is_active ? 'danger' : 'success'}" onclick="Laboratories.toggleStatus('${item.id}', ${!item.is_active})" ${!canEdit ? 'disabled' : ''} title="${item.is_active ? 'Deactivate' : 'Activate'}">
                            <i class="fas fa-${item.is_active ? 'times' : 'check'}"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `).join('');
    },

    openModal(id = null) {
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can manage laboratories', 'danger');
            return;
        }

        this.clearErrors();
        const modal = document.getElementById('modal');
        const title = document.getElementById('modalTitle');

        if (id) {
            this.state.editingId = id;
            title.textContent = 'Edit Laboratory';
            this.loadLaboratoryData(id);
        } else {
            this.state.editingId = null;
            title.textContent = 'Add Laboratory';
            document.getElementById('modalForm').reset();
            // Set default values
            document.getElementById('capacity').value = '30';
        }

        modal.classList.add('active');
    },

    closeModal() {
        document.getElementById('modal').classList.remove('active');
        document.getElementById('modalForm').reset();
        this.state.editingId = null;
        this.clearErrors();
        // Reset system count display
        document.getElementById('systemCountGroup').style.display = 'none';
    },

    clearErrors() {
        document.querySelectorAll('#modalForm .form-group').forEach(group => group.classList.remove('has-error'));
        document.querySelectorAll('#modalForm .error-text').forEach(span => span.textContent = '');
        document.getElementById('modalAlert').style.display = 'none';
    },

    showError(field, message) {
        const group = document.getElementById(field)?.closest('.form-group');
        const errorSpan = document.getElementById(`${field}-error`);
        if (group && errorSpan) {
            group.classList.add('has-error');
            errorSpan.textContent = message;
        }
    },

    async handleSubmit(e) {
        e.preventDefault();

        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can manage laboratories', 'danger');
            return;
        }

        this.clearErrors();

        const hasSystems = document.getElementById('has_systems').checked;
        const formData = {
            lab_code: document.getElementById('lab_code').value?.trim() || null,
            name: document.getElementById('name').value?.trim() || null,
            building: document.getElementById('building').value?.trim() || null,
            capacity: parseInt(document.getElementById('capacity').value) || null,
            lab_type: document.getElementById('lab_type').value?.trim() || null,
            has_systems: hasSystems,
            system_count: hasSystems ? (parseInt(document.getElementById('system_count').value) || 0) : 0,
            is_active: document.getElementById('is_active').value === 'true'
        };

        // Validation
        if (!formData.lab_code) {
            this.showError('lab_code', 'Lab code is required');
            return;
        }
        if (!formData.name) {
            this.showError('name', 'Lab name is required');
            return;
        }
        if (!formData.building) {
            this.showError('building', 'Building is required');
            return;
        }
        if (!formData.capacity || formData.capacity < 1) {
            this.showError('capacity', 'Valid capacity is required');
            return;
        }

        try {
            const btn = document.getElementById('saveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = true;
            btnText.textContent = 'Saving...';

            if (this.state.editingId) {
                await Api.put(`/timetable/laboratories/${this.state.editingId}/`, formData);
                Utils.showToast('Laboratory updated successfully', 'success');
            } else {
                await Api.post('/timetable/laboratories/', formData);
                Utils.showToast('Laboratory added successfully', 'success');
            }

            this.closeModal();
            this.loadData();

        } catch (error) {
            console.error('Error saving laboratory:', error);
            let errorMsg = 'Failed to save laboratory';
            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    if (Array.isArray(error.data[field])) {
                        const fieldError = error.data[field][0];
                        this.showError(field, fieldError);
                        errorMsg = fieldError;
                    }
                });
            } else if (error.message) {
                errorMsg = error.message;
            }
            Utils.showToast(errorMsg, 'danger');

        } finally {
            const btn = document.getElementById('saveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = false;
            btnText.textContent = 'Save';
        }
    },

    async loadLaboratoryData(id) {
        try {
            const response = await Api.get(`/timetable/laboratories/${id}/`);

            document.getElementById('lab_code').value = response.lab_code || '';
            document.getElementById('name').value = response.name || '';
            document.getElementById('building').value = response.building || '';
            document.getElementById('capacity').value = response.capacity || 30;
            document.getElementById('lab_type').value = response.lab_type || '';
            document.getElementById('has_systems').checked = response.has_systems || false;
            document.getElementById('system_count').value = response.system_count || 0;
            document.getElementById('is_active').value = response.is_active ? 'true' : 'false';

            // Show system count if has_systems is true
            document.getElementById('systemCountGroup').style.display = response.has_systems ? 'block' : 'none';

        } catch (error) {
            console.error('Failed to load laboratory data:', error);
            Utils.showToast('Failed to load laboratory data', 'danger');
            this.closeModal();
        }
    },

    editLaboratory(id) {
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can edit laboratories', 'danger');
            return;
        }
        this.openModal(id);
    },

    async toggleStatus(id, newStatus) {
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can change status', 'danger');
            return;
        }

        const action = newStatus ? 'activate' : 'deactivate';
        const confirmed = await Utils.confirm(`Are you sure you want to ${action} this laboratory?`);

        if (!confirmed) return;

        try {
            await Api.patch(`/timetable/laboratories/${id}/`, { is_active: newStatus });
            Utils.showToast(`Laboratory ${action}d successfully`, 'success');
            this.loadData();
        } catch (error) {
            console.error(`Failed to ${action} laboratory:`, error);
            Utils.showToast(`Failed to ${action} laboratory`, 'danger');
        }
    },

    goTo(page) {
        this.state.page = page;
        this.loadData();
    }
};

console.log('Laboratories module loaded');
