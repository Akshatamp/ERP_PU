const Classrooms = {

    state: {
        page: 1,
        buildingFilter: '',
        roomTypeFilter: '',
        statusFilter: '',
        searchQuery: '',
        editingId: null,
        classrooms: []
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

        document.getElementById('roomTypeFilter').addEventListener('change', (e) => {
            this.state.roomTypeFilter = e.target.value;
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
            if (this.state.roomTypeFilter) params.room_type = this.state.roomTypeFilter;
            if (this.state.statusFilter !== '') params.is_active = this.state.statusFilter === 'true';

            const response = await Api.get('/timetable/classrooms/', params);

            // Filter by search query client-side if needed
            let results = response.results || response;
            if (this.state.searchQuery) {
                const query = this.state.searchQuery.toLowerCase();
                results = results.filter(room =>
                    (room.room_number && room.room_number.toLowerCase().includes(query)) ||
                    (room.building && room.building.toLowerCase().includes(query))
                );
            }

            this.renderTable(results);

            // Store buildings for filter
            this.populateFilters(response.results || response);

        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load classrooms</td></tr>';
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
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No classrooms found</td></tr>';
            return;
        }

        const canEdit = Auth.hasRole('super_admin');

        tbody.innerHTML = data.map(item => `
            <tr>
                <td><strong>${Utils.escapeHtml(item.room_number)}</strong></td>
                <td>${Utils.escapeHtml(item.building || '-')}</td>
                <td>${item.floor || '-'}</td>
                <td>${this.getRoomTypeBadge(item.room_type)}</td>
                <td>${item.capacity || '-'}</td>
                <td>
                    ${item.has_projector ? '<span class="badge badge-info" style="margin-right: 4px;">Projector</span>' : ''}
                    ${item.has_ac ? '<span class="badge badge-success" style="margin-right: 4px;">A/C</span>' : ''}
                    ${item.has_whiteboard ? '<span class="badge badge-secondary">Whiteboard</span>' : ''}
                </td>
                <td>${item.is_active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-secondary">Inactive</span>'}</td>
                <td class="actions-cell">
                    <div class="action-buttons">
                        <button class="btn btn-sm btn-warning" onclick="Classrooms.editClassroom('${item.id}')" ${!canEdit ? 'disabled' : ''} title="Edit">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="Classrooms.deleteClassroom('${item.id}')" ${!canEdit ? 'disabled' : ''} title="Delete">
                            <i class="fas fa-trash"></i>
                        </button>
                        <button class="btn btn-sm btn-${item.is_active ? 'danger' : 'success'}" onclick="Classrooms.toggleStatus('${item.id}', ${!item.is_active})" ${!canEdit ? 'disabled' : ''} title="${item.is_active ? 'Deactivate' : 'Activate'}">
                            <i class="fas fa-${item.is_active ? 'times' : 'check'}"></i>
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="Classrooms.deleteClassroom('${item.id}')" ${!canEdit ? 'disabled' : ''} title="Delete">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `).join('');
    },

    getRoomTypeBadge(type) {
        const badges = {
            'lecture': '<span class="badge badge-primary">Lecture Hall</span>',
            'seminar': '<span class="badge badge-info">Seminar Hall</span>',
            'smart': '<span class="badge badge-success">Smart Classroom</span>',
            'other': '<span class="badge badge-secondary">Other</span>'
        };
        return badges[type] || badges['other'];
    },

    openModal(id = null) {
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can manage classrooms', 'danger');
            return;
        }

        this.clearErrors();
        const modal = document.getElementById('modal');
        const title = document.getElementById('modalTitle');

        if (id) {
            this.state.editingId = id;
            title.textContent = 'Edit Classroom';
            this.loadClassroomData(id);
        } else {
            this.state.editingId = null;
            title.textContent = 'Add Classroom';
            document.getElementById('modalForm').reset();
            // Set default values
            document.getElementById('floor').value = '1';
            document.getElementById('capacity').value = '60';
            document.getElementById('has_whiteboard').checked = true;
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
            Utils.showToast('Only Super Admin can manage classrooms', 'danger');
            return;
        }

        this.clearErrors();

        const formData = {
            room_number: document.getElementById('room_number').value?.trim() || null,
            building: document.getElementById('building').value?.trim() || null,
            floor: parseInt(document.getElementById('floor').value) || 1,
            capacity: parseInt(document.getElementById('capacity').value) || null,
            room_type: document.getElementById('room_type').value || null,
            has_projector: document.getElementById('has_projector').checked || false,
            has_ac: document.getElementById('has_ac').checked || false,
            has_whiteboard: document.getElementById('has_whiteboard').checked || false,
            is_active: document.getElementById('is_active').value === 'true'
        };

        // Validation
        if (!formData.room_number) {
            this.showError('room_number', 'Room number is required');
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
                await Api.put(`/timetable/classrooms/${this.state.editingId}/`, formData);
                Utils.showToast('Classroom updated successfully', 'success');
            } else {
                await Api.post('/timetable/classrooms/', formData);
                Utils.showToast('Classroom added successfully', 'success');
            }

            this.closeModal();
            this.loadData();

        } catch (error) {
            console.error('Error saving classroom:', error);
            let errorMsg = 'Failed to save classroom';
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

    async loadClassroomData(id) {
        try {
            const response = await Api.get(`/timetable/classrooms/${id}/`);

            document.getElementById('room_number').value = response.room_number || '';
            document.getElementById('building').value = response.building || '';
            document.getElementById('floor').value = response.floor || 1;
            document.getElementById('capacity').value = response.capacity || 60;
            document.getElementById('room_type').value = response.room_type || 'lecture';
            document.getElementById('has_projector').checked = response.has_projector || false;
            document.getElementById('has_ac').checked = response.has_ac || false;
            document.getElementById('has_whiteboard').checked = response.has_whiteboard !== false;
            document.getElementById('is_active').value = response.is_active ? 'true' : 'false';

        } catch (error) {
            console.error('Failed to load classroom data:', error);
            Utils.showToast('Failed to load classroom data', 'danger');
            this.closeModal();
        }
    },

    editClassroom(id) {
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can edit classrooms', 'danger');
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
        const confirmed = await Utils.confirm(`Are you sure you want to ${action} this classroom?`);

        if (!confirmed) return;

        try {
            await Api.patch(`/timetable/classrooms/${id}/`, { is_active: newStatus });
            Utils.showToast(`Classroom ${action}d successfully`, 'success');
            this.loadData();
        } catch (error) {
            console.error(`Failed to ${action} classroom:`, error);
            Utils.showToast(`Failed to ${action} classroom`, 'danger');
        }
    },

    async deleteClassroom(id) {
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can delete classrooms', 'danger');
            return;
        }

        const deleteType = await Utils.confirmDeleteType('this classroom', 'Classroom');

        if (!deleteType) return;

        if (deleteType === 'permanent' && !Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can permanently delete records', 'danger');
            return;
        }

        try {
            const endpoint = deleteType === 'permanent'
                ? `/timetable/classrooms/${id}/?permanent=true`
                : `/timetable/classrooms/${id}/`;
            await Api.delete(endpoint);
            Utils.showToast(deleteType === 'permanent'
                ? 'Classroom permanently deleted.'
                : 'Classroom deactivated.', 'success');
            this.loadData();
        } catch (error) {
            console.error('Failed to delete classroom:', error);
            let errorMsg = 'Failed to delete classroom';
            if (error.data) {
                errorMsg = error.data.error || error.data.detail || errorMsg;
            }
            Utils.showToast(errorMsg, 'danger');
        }
    },

    goTo(page) {
        this.state.page = page;
        this.loadData();
    },

    async deleteClassroom(id) {
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only Super Admin can delete classrooms', 'danger');
            return;
        }

        const confirmed = await Utils.confirm('Are you sure you want to delete this classroom? This action cannot be undone.');

        if (!confirmed) return;

        try {
            await Api.delete(`/timetable/classrooms/${id}/`);
            Utils.showToast('Classroom deleted successfully', 'success');
            this.loadData();
        } catch (error) {
            console.error('Failed to delete classroom:', error);
            Utils.showToast('Failed to delete classroom', 'danger');
        }
    }
};

console.log('Classrooms module loaded');
