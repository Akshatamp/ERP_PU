const LeaveTypes = {
    state: {
        leaveTypes: [],
        editingId: null,
        deleteId: null
    },

    init() {
        if (!Auth.requireAuth()) return;
        this.bindEvents();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('addLeaveTypeBtn').addEventListener('click', () => this.openModal());
        document.getElementById('leaveTypeForm').addEventListener('submit', (e) => {
            e.preventDefault();
            this.handleSubmit();
        });

        // Filters
        document.getElementById('applicableToFilter').addEventListener('change', () => this.loadData());
        document.getElementById('statusFilter').addEventListener('change', () => this.loadData());

        // Carry forward checkbox toggle
        document.getElementById('is_carry_forward').addEventListener('change', (e) => {
            document.getElementById('maxCarryForwardGroup').style.display = e.target.checked ? 'block' : 'none';
        });

        // Delete confirmation
        document.getElementById('confirmDeleteBtn').addEventListener('click', () => this.confirmDelete());
    },

    async loadData() {
        try {
            const params = {};
            const applicableToFilter = document.getElementById('applicableToFilter').value;
            const statusFilter = document.getElementById('statusFilter').value;

            if (applicableToFilter) params.applicable_to = applicableToFilter;
            if (statusFilter !== '') params.is_active = statusFilter === 'true';

            const response = await Api.get('/hr/leave-types/', params);
            this.state.leaveTypes = response.results || response;
            this.renderTable();
            this.updateStats();
        } catch (error) {
            console.error('Failed to load leave types:', error);
            Utils.showError('leaveTypesTableBody', 'Failed to load leave types');
        }
    },

    updateStats() {
        const allTypes = this.state.leaveTypes;

        document.getElementById('totalTypes').textContent = allTypes.length;
        document.getElementById('activeTypes').textContent = allTypes.filter(lt => lt.is_active).length;
        document.getElementById('carryForwardTypes').textContent = allTypes.filter(lt => lt.is_carry_forward).length;
        document.getElementById('paidTypes').textContent = allTypes.filter(lt => lt.is_paid).length;
    },

    renderTable() {
        const tbody = document.getElementById('leaveTypesTableBody');
        const emptyState = document.getElementById('emptyState');

        if (!this.state.leaveTypes.length) {
            tbody.innerHTML = '';
            emptyState.style.display = 'block';
            return;
        }

        emptyState.style.display = 'none';
        tbody.innerHTML = this.state.leaveTypes.map(lt => `
            <tr>
                <td><span class="badge badge-code">${Utils.escapeHtml(lt.code)}</span></td>
                <td>
                    <strong>${Utils.escapeHtml(lt.name)}</strong>
                    ${lt.description ? `<br><small style="color: #6b7280;">${Utils.escapeHtml(lt.description.substring(0, 50))}${lt.description.length > 50 ? '...' : ''}</small>` : ''}
                </td>
                <td><span style="font-weight: 600; color: #1f2937;">${lt.total_days}</span> <small style="color: #6b7280;">days</small></td>
                <td><span class="badge badge-applicable">${this.getApplicableToLabel(lt.applicable_to)}</span></td>
                <td>
                    ${lt.is_carry_forward
                        ? `<span class="check-icon check-yes"><i class="fas fa-check"></i></span> <small>${lt.max_carry_forward_days || 0} days</small>`
                        : `<span class="check-icon check-no"><i class="fas fa-times"></i></span>`
                    }
                </td>
                <td>
                    ${lt.is_paid
                        ? `<span class="check-icon check-yes"><i class="fas fa-check"></i></span>`
                        : `<span class="check-icon check-no"><i class="fas fa-times"></i></span>`
                    }
                </td>
                <td>${lt.is_active ? '<span class="badge badge-active">Active</span>' : '<span class="badge badge-inactive">Inactive</span>'}</td>
                <td>
                    <div class="action-buttons">
                        <button class="btn btn-primary btn-icon" onclick="LeaveTypes.edit(${lt.id})" ${!Auth.hasAnyRole('super_admin', 'hr_manager') ? 'disabled' : ''} title="Edit">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button class="btn btn-danger btn-icon" onclick="LeaveTypes.delete(${lt.id})" ${!Auth.hasAnyRole('super_admin', 'hr_manager') ? 'disabled' : ''} title="Delete">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `).join('');
    },

    getApplicableToLabel(value) {
        const labels = {
            'all': 'All Employees',
            'faculty': 'Faculty Only',
            'non_faculty': 'Non-Faculty Only'
        };
        return labels[value] || value;
    },

    openModal(id = null) {
        this.state.editingId = id;
        const modal = document.getElementById('leaveTypeModal');
        const title = document.getElementById('modalTitle');

        title.innerHTML = id
            ? '<i class="fas fa-edit" style="color: #4f46e5; margin-right: 8px;"></i>Edit Leave Type'
            : '<i class="fas fa-plus-circle" style="color: #4f46e5; margin-right: 8px;"></i>Add Leave Type';

        if (id) {
            const leaveType = this.state.leaveTypes.find(lt => lt.id === id);
            if (leaveType) {
                document.getElementById('code').value = leaveType.code;
                document.getElementById('name').value = leaveType.name;
                document.getElementById('total_days').value = leaveType.total_days;
                document.getElementById('applicable_to').value = leaveType.applicable_to;
                document.getElementById('is_carry_forward').checked = leaveType.is_carry_forward;
                document.getElementById('max_carry_forward_days').value = leaveType.max_carry_forward_days || 6;
                document.getElementById('maxCarryForwardGroup').style.display = leaveType.is_carry_forward ? 'block' : 'none';
                document.getElementById('is_paid').checked = leaveType.is_paid;
                document.getElementById('requires_proof').checked = leaveType.requires_proof || false;
                document.getElementById('description').value = leaveType.description || '';
                document.getElementById('is_active').checked = leaveType.is_active;
            }
        } else {
            document.getElementById('leaveTypeForm').reset();
            document.getElementById('is_active').checked = true;
            document.getElementById('maxCarryForwardGroup').style.display = 'none';
        }

        modal.classList.add('active');
    },

    closeModal() {
        document.getElementById('leaveTypeModal').classList.remove('active');
        this.state.editingId = null;
    },

    edit(id) {
        this.openModal(id);
    },

    delete(id) {
        const leaveType = this.state.leaveTypes.find(lt => lt.id === id);
        if (!leaveType) return;

        this.state.deleteId = id;
        document.getElementById('deleteWarning').textContent =
            `This will delete "${leaveType.name}" and cannot be undone.`;
        document.getElementById('deleteModal').classList.add('active');
    },

    closeDeleteModal() {
        document.getElementById('deleteModal').classList.remove('active');
        this.state.deleteId = null;
    },

    async confirmDelete() {
        if (!this.state.deleteId) return;

        try {
            await Api.delete(`/hr/leave-types/${this.state.deleteId}/`);
            Utils.showToast('Leave type deleted successfully', 'success');
            this.closeDeleteModal();
            this.loadData();
        } catch (error) {
            console.error('Failed to delete leave type:', error);
            console.log('Error data:', error.data);

            // Extract error message from various possible formats
            let errorMsg = 'Failed to delete leave type';
            if (error.data) {
                if (typeof error.data === 'string') {
                    errorMsg = error.data;
                } else if (error.data.detail) {
                    errorMsg = error.data.detail;
                } else if (error.data.error) {
                    errorMsg = error.data.error;
                } else if (Array.isArray(error.data) && error.data.length > 0) {
                    errorMsg = error.data[0];
                }
            } else if (error.message) {
                errorMsg = error.message;
            }

            console.log('Displaying error message:', errorMsg);
            Utils.showToast(errorMsg, 'danger');
            this.closeDeleteModal();
        }
    },

    async handleSubmit() {
        const formData = {
            code: document.getElementById('code').value.trim(),
            name: document.getElementById('name').value.trim(),
            total_days: parseInt(document.getElementById('total_days').value),
            applicable_to: document.getElementById('applicable_to').value,
            is_carry_forward: document.getElementById('is_carry_forward').checked,
            max_carry_forward_days: document.getElementById('is_carry_forward').checked
                ? parseInt(document.getElementById('max_carry_forward_days').value) || 0
                : 0,
            is_paid: document.getElementById('is_paid').checked,
            requires_proof: document.getElementById('requires_proof').checked,
            description: document.getElementById('description').value.trim(),
            is_active: document.getElementById('is_active').checked
        };

        // Validation
        if (!formData.code) {
            Utils.showToast('Code is required', 'danger');
            return;
        }
        if (!formData.name) {
            Utils.showToast('Name is required', 'danger');
            return;
        }
        if (formData.total_days < 1) {
            Utils.showToast('Total days must be at least 1', 'danger');
            return;
        }

        try {
            const btn = document.querySelector('#leaveTypeForm button[type="submit"]');
            btn.disabled = true;
            btn.textContent = 'Saving...';

            if (this.state.editingId) {
                await Api.patch(`/hr/leave-types/${this.state.editingId}/`, formData);
                Utils.showToast('Leave type updated successfully', 'success');
            } else {
                await Api.post('/hr/leave-types/', formData);
                Utils.showToast('Leave type created successfully. Leave balances will be created for all active employees.', 'success');
            }

            this.closeModal();
            this.loadData();
        } catch (error) {
            console.error('Failed to save leave type:', error);
            if (error.data) {
                const firstError = Object.values(error.data)[0];
                const errorMsg = Array.isArray(firstError) ? firstError[0] : firstError;
                Utils.showToast(errorMsg || 'Failed to save leave type', 'danger');
            } else {
                Utils.showToast('Failed to save leave type', 'danger');
            }
        } finally {
            const btn = document.querySelector('#leaveTypeForm button[type="submit"]');
            btn.disabled = false;
            btn.textContent = 'Save';
        }
    }
};

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => LeaveTypes.init());
