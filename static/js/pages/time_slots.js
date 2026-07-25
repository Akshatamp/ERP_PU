const TimeSlots = {
    state: {
        page: 1,
        editingId: null,
        timeSlots: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Show Add button for Super Admin, Principal, and HOD
        if (Auth.hasAnyRole('super_admin', 'hod', 'principal')) {
            document.getElementById('createBtn').style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('createBtn').addEventListener('click', () => this.openModal());
        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
        document.getElementById('modal').addEventListener('click', (e) => {
            if (e.target.id === 'modal') this.closeModal();
        });
        document.getElementById('saveBtn').addEventListener('click', (e) => this.handleSubmit(e));

        // Filter events
        document.getElementById('breakTypeFilter').addEventListener('change', (e) => {
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.page = 1;
            this.loadData();
        });
    },

    async loadData() {
        Utils.showLoading('tableBody');

        try {
            const params = { page: this.state.page };
            
            const breakType = document.getElementById('breakTypeFilter').value;
            if (breakType) params.break_type = breakType;

            const status = document.getElementById('statusFilter').value;
            if (status !== '') params.is_active = status === 'true' ? 'true' : 'false';

            const response = await Api.get('/timetable/time-slots/', params);
            this.state.timeSlots = response.results || response;
            this.renderTable(this.state.timeSlots);
        } catch (error) {
            Utils.showError('tableBody', 'Failed to load time slots. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());
        }
    },

    renderTable(data) {
        const tbody = document.getElementById('tableBody');

        if (!data || data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No time slots found</td></tr>';
            return;
        }

        const canEdit = Auth.hasAnyRole('super_admin', 'hod', 'principal');

        const breakTypeLabels = {
            'none': 'None',
            'short_break': 'Short Break',
            'lunch': 'Lunch Break',
            'tea': 'Tea Break'
        };

        tbody.innerHTML = data.map(item => {
            const startTime = this.formatTime(item.start_time);
            const endTime = this.formatTime(item.end_time);
            const breakTypeLabel = breakTypeLabels[item.break_type] || item.break_type;

            return `
            <tr>
                <td><strong>${item.slot_number}</strong></td>
                <td>${startTime}</td>
                <td>${endTime}</td>
                <td>${Utils.escapeHtml(breakTypeLabel)}</td>
                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="TimeSlots.openModal('${item.id}')" ${!canEdit ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="TimeSlots.handleDelete('${item.id}')" ${!canEdit ? 'disabled' : ''}>
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>
            `;
        }).join('');
    },

    formatTime(timeStr) {
        if (!timeStr) return '';
        return timeStr.substring(0, 5); // Format "HH:MM:SS" to "HH:MM"
    },

    async openModal(id = null) {
        if (!Auth.hasAnyRole('super_admin', 'hod', 'principal')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        this.clearErrors();
        const modal = document.getElementById('modal');
        const title = document.getElementById('modalTitle');

        if (id) {
            try {
                const data = await Api.get(`/timetable/time-slots/${id}/`);
                this.state.editingId = id;
                title.textContent = 'Edit Time Slot';

                // Populate form fields
                document.getElementById('slot_number').value = data.slot_number;
                document.getElementById('start_time').value = data.start_time;
                document.getElementById('end_time').value = data.end_time;
                document.getElementById('break_type').value = data.break_type;
                document.getElementById('is_active').value = data.is_active ? 'true' : 'false';
            } catch (error) {
                Utils.showToast('Failed to load time slot details', 'danger');
                return;
            }
        } else {
            this.state.editingId = null;
            title.textContent = 'Add Time Slot';
            document.getElementById('modalForm').reset();
            document.getElementById('is_active').value = 'true';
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
        document.querySelectorAll('.form-group').forEach(group => group.classList.remove('has-error'));
        document.querySelectorAll('.error-text').forEach(span => span.textContent = '');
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

        this.clearErrors();

        const formData = {
            slot_number: parseInt(document.getElementById('slot_number').value),
            start_time: document.getElementById('start_time').value,
            end_time: document.getElementById('end_time').value,
            break_type: document.getElementById('break_type').value,
            is_active: document.getElementById('is_active').value === 'true'
        };

        // Validation
        if (!formData.slot_number || formData.slot_number < 1) {
            this.showError('slot_number', 'Slot number must be a positive integer');
            return;
        }
        if (!formData.start_time) {
            this.showError('start_time', 'Start time is required');
            return;
        }
        if (!formData.end_time) {
            this.showError('end_time', 'End time is required');
            return;
        }
        if (formData.start_time >= formData.end_time) {
            Utils.showToast('End time must be after start time', 'warning');
            return;
        }

        try {
            const btn = document.getElementById('saveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = true;
            btnText.textContent = 'Saving...';

            if (this.state.editingId) {
                await Api.patch(`/timetable/time-slots/${this.state.editingId}/`, formData);
                Utils.showToast('Time slot updated successfully', 'success');
            } else {
                await Api.post('/timetable/time-slots/', formData);
                Utils.showToast('Time slot created successfully', 'success');
            }

            this.closeModal();
            this.loadData();
        } catch (error) {
            console.error('Failed to save time slot:', error);
            let errorMsg = 'Failed to save time slot';
            if (error.data?.detail) {
                errorMsg = error.data.detail;
            } else if (error.data?.non_field_errors) {
                errorMsg = Array.isArray(error.data.non_field_errors) ? error.data.non_field_errors[0] : error.data.non_field_errors;
            }
            Utils.showToast(errorMsg, 'danger');

            // Handle field errors
            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    if (Array.isArray(error.data[field])) {
                        this.showError(field, error.data[field][0]);
                    }
                });
            }
        } finally {
            const btn = document.getElementById('saveBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = false;
            btnText.textContent = 'Save';
        }
    },

    async handleDelete(id) {
        if (!Auth.hasAnyRole('super_admin', 'hod', 'principal')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        const confirmed = await Utils.confirm('Are you sure you want to delete this time slot?');
        if (!confirmed) return;

        try {
            await Api.delete(`/timetable/time-slots/${id}/`);
            Utils.showToast('Time slot deleted successfully', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to delete time slot. ' + (error.data?.detail || ''), 'danger');
        }
    }
};
