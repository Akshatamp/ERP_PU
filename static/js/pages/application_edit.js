const ApplicationEdit = {
    applicationId: null,
    applicationData: null,

    init() {
        if (!Auth.requireAuth()) return;

        const pathParts = window.location.pathname.split('/');
        // Handle both /admissions/applications/1/edit/ and /admissions/applications/1/edit patterns
        const editIndex = pathParts.indexOf('edit');
        if (editIndex > 0) {
            this.applicationId = pathParts[editIndex - 1];
        } else {
            this.applicationId = pathParts[pathParts.length - 2] || pathParts[pathParts.length - 1];
        }

        if (!this.applicationId || isNaN(this.applicationId)) {
            Utils.showToast('Invalid application ID. Please check the URL and try again.', 'danger');
            // Redirect back to applications list after a delay
            setTimeout(() => {
                window.location.href = '/admissions/applications/';
            }, 3000);
            return;
        }

        this.loadApplication();
        this.bindEvents();
    },

    bindEvents() {
        document.getElementById('saveBtn').addEventListener('click', () => this.saveChanges());
        document.getElementById('cancelBtn').addEventListener('click', () => {
            window.location.href = '/admissions/applications/';
        });
    },

    async loadApplication() {
        try {
            const response = await Api.get(`/admissions/applications/${this.applicationId}/`);
            this.applicationData = response;
            this.populateForm(response);
        } catch (error) {
            console.error('Failed to load application:', error);
            Utils.showToast('Failed to load application details', 'danger');
        }
    },

    populateForm(data) {
        document.getElementById('application_id').value = data.id;
        document.getElementById('appNumber').textContent = data.application_number || '-';
        document.getElementById('appNumber2').textContent = data.application_number || '-';

        const currentStatus = data.status || 'applied';
        document.getElementById('merit_score').value = data.merit_score || '';
        document.getElementById('remarks').value = data.remarks || '';

        document.getElementById('fullName').textContent =
            [data.first_name, data.middle_name, data.last_name].filter(Boolean).join(' ') || '-';
        document.getElementById('email').textContent = data.email || '-';
        document.getElementById('phone').textContent = data.phone || '-';
        document.getElementById('dob').textContent = data.date_of_birth || '-';
        document.getElementById('gender').textContent = data.gender || '-';
        document.getElementById('category').textContent = data.category || '-';

        document.getElementById('cycleName').textContent = data.admission_cycle_name || data.admission_cycle || '-';
        document.getElementById('pref1').textContent = data.program_preference_1_name || data.program_preference_1 || '-';
        document.getElementById('pref2').textContent = data.program_preference_2_name || data.program_preference_2 || '-';
        document.getElementById('prevSchool').textContent = data.previous_school || '-';
        document.getElementById('prevBoard').textContent = data.previous_board || '-';
        document.getElementById('prevQual').textContent = data.previous_qualification || '-';
        document.getElementById('prevPct').textContent = data.previous_percentage || '-';

        document.getElementById('currentStatusBadge').textContent = currentStatus;
        document.getElementById('currentStatusBadge').className = `badge badge-${this.getStatusColor(currentStatus)}`;
        document.getElementById('submittedAt').textContent = data.created_at ? Utils.formatDateTime(data.created_at) : '-';
        document.getElementById('updatedAt').textContent = data.updated_at ? Utils.formatDateTime(data.updated_at) : '-';

        // Populate status dropdown with only valid transitions
        this.populateStatusOptions(currentStatus);

        const docs = data.documents || [];
        document.getElementById('docCount').textContent = docs.length;
        const docsList = document.getElementById('documentsList');
        if (docs.length === 0) {
            docsList.innerHTML = '<p class="text-muted">No documents uploaded</p>';
        } else {
            docsList.innerHTML = docs.map(doc => `
                <div class="d-flex justify-content-between align-items-center mb-2">
                    <span>${Utils.escapeHtml(doc.document_type_display || doc.document_type)}</span>
                    <span class="badge badge-${doc.is_verified ? 'success' : 'warning'}">${doc.is_verified ? 'Verified' : 'Pending'}</span>
                </div>
            `).join('');
        }

        const viewBtn = document.getElementById('viewDetailBtn');
        if (viewBtn) {
            viewBtn.href = `/admissions/applications/${data.id}/detail/`;
        }
    },

    populateStatusOptions(currentStatus) {
        const statusSelect = document.getElementById('status');
        const statusHint = document.getElementById('statusHint');

        // Define valid transitions - allow forward movement and terminal statuses
        const statusOrder = ['applied', 'shortlisted', 'waitlisted', 'offered', 'accepted', 'enrolled'];
        const terminalStatuses = ['rejected', 'cancelled'];

        // Build valid transitions - can move to any forward status or terminal
        const validTransitions = {};
        statusOrder.forEach((status, index) => {
            validTransitions[status] = [
                ...statusOrder.slice(index + 1), // All forward statuses
                ...terminalStatuses // Can always go to terminal
            ];
        });

        // Terminal statuses cannot be changed
        terminalStatuses.forEach(status => {
            validTransitions[status] = [];
        });

        // All status options
        const allStatuses = [
            { value: 'applied', label: 'Applied' },
            { value: 'shortlisted', label: 'Shortlisted' },
            { value: 'waitlisted', label: 'Waitlisted' },
            { value: 'offered', label: 'Offered' },
            { value: 'accepted', label: 'Accepted' },
            { value: 'rejected', label: 'Rejected' },
            { value: 'cancelled', label: 'Cancelled' },
            { value: 'enrolled', label: 'Enrolled' }
        ];

        // Clear existing options
        statusSelect.innerHTML = '';

        // Get allowed statuses for current status
        const allowedStatuses = validTransitions[currentStatus] || [];

        // Add current status as first option
        const currentOption = document.createElement('option');
        currentOption.value = currentStatus;
        currentOption.textContent = `${allStatuses.find(s => s.value === currentStatus)?.label || currentStatus} (Current)`;
        currentOption.selected = true;
        statusSelect.appendChild(currentOption);

        // Add allowed transitions
        allowedStatuses.forEach(status => {
            const option = document.createElement('option');
            option.value = status;
            option.textContent = allStatuses.find(s => s.value === status)?.label || status;
            statusSelect.appendChild(option);
        });

        // Update hint text
        if (allowedStatuses.length === 0) {
            statusHint.textContent = `Application is ${currentStatus}. No further status changes are allowed.`;
            statusHint.className = 'text-warning';
        } else {
            const allowedLabels = allowedStatuses.map(s => allStatuses.find(opt => opt.value === s)?.label || s);
            statusHint.textContent = `Can transition to: ${allowedLabels.join(', ')}`;
            statusHint.className = 'text-muted';
        }
    },

    async saveChanges() {
        const btn = document.getElementById('saveBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';

        try {
            const newStatus = document.getElementById('status').value;
            const remarks = document.getElementById('remarks').value.trim();

            // Check if status is being changed - use update_status endpoint for proper state handling
            if (newStatus !== this.applicationData.status) {
                const response = await Api.post('/admissions/applications/update-status/', {
                    application_ids: [this.applicationId],
                    new_status: newStatus,
                    remarks: remarks
                });

                // Show centered popup for enrollment success
                if (newStatus === 'enrolled' && response.enrolled_count > 0) {
                    const studentName = [this.applicationData.first_name, this.applicationData.middle_name, this.applicationData.last_name].filter(Boolean).join(' ');
                    Utils.showEnrollmentSuccessModal(1, studentName, response.notification_ids);
                } else {
                    Utils.showToast('Application updated successfully', 'success');
                }

                // Also update merit score if changed
                const meritScore = document.getElementById('merit_score').value || null;
                if (meritScore != this.applicationData.merit_score) {
                    await Api.patch(`/admissions/applications/${this.applicationId}/`, {
                        merit_score: meritScore
                    });
                }
            } else {
                // Only updating merit score and remarks, not status
                const meritScore = document.getElementById('merit_score').value || null;
                if (meritScore != this.applicationData.merit_score || remarks !== (this.applicationData.remarks || '')) {
                    await Api.patch(`/admissions/applications/${this.applicationId}/`, {
                        merit_score: meritScore,
                        remarks: remarks
                    });
                    Utils.showToast('Application updated successfully', 'success');
                } else {
                    Utils.showToast('No changes to save', 'info');
                }
            }

            await this.loadApplication();
        } catch (error) {
            console.error('Failed to save:', error);
            const errorMsg = error.data?.errors?.join(', ') || error.data?.detail || error.message || '';
            Utils.showToast('Failed to save changes: ' + errorMsg, 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-save"></i> Save Changes';
        }
    },

    getStatusColor(status) {
        const colors = {
            applied: 'info',
            shortlisted: 'primary',
            waitlisted: 'warning',
            offered: 'success',
            accepted: 'success',
            rejected: 'danger',
            cancelled: 'secondary',
            enrolled: 'success'
        };
        return colors[status] || 'secondary';
    }
};
