const AlumniRegistrationDetail = {
    init() {
        this.loadRegistrationDetail();
        this.setupActions();
    },

    async loadRegistrationDetail() {
        try {
            const pathParts = window.location.pathname.split('/');
            const registrationId = pathParts[pathParts.length - 1];
            
            const response = await Api.get(`/alumni/admin/registrations/${registrationId}/`);
            const registration = response;
            
            const container = document.getElementById('registration-detail-container');
            
            container.innerHTML = `
                <div class="registration-detail">
                    <div class="detail-header">
                        <h2>Registration Request #${registration.id}</h2>
                        <span class="badge badge-${this.getStatusBadgeClass(registration.status)}">${registration.status}</span>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Student Information</h3>
                        <div class="detail-grid">
                            <div><strong>Student ID:</strong> ${registration.student_id}</div>
                            <div><strong>Name:</strong> ${registration.student_name}</div>
                            <div><strong>Department:</strong> ${registration.department}</div>
                            <div><strong>Program:</strong> ${registration.program}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Contact Information</h3>
                        <div class="detail-grid">
                            <div><strong>Email:</strong> ${registration.email}</div>
                            <div><strong>Phone:</strong> ${registration.phone || '-'}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Professional Information</h3>
                        <div class="detail-grid">
                            <div><strong>Company:</strong> ${registration.current_company || '-'}</div>
                            <div><strong>Designation:</strong> ${registration.designation || '-'}</div>
                            <div><strong>City:</strong> ${registration.current_city || '-'}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Social Profiles</h3>
                        <div class="detail-grid">
                            <div><strong>LinkedIn:</strong> ${registration.linkedin_url ? `<a href="${registration.linkedin_url}" target="_blank">${registration.linkedin_url}</a>` : '-'}</div>
                            <div><strong>GitHub:</strong> ${registration.github_url ? `<a href="${registration.github_url}" target="_blank">${registration.github_url}</a>` : '-'}</div>
                            <div><strong>Portfolio:</strong> ${registration.portfolio_url ? `<a href="${registration.portfolio_url}" target="_blank">${registration.portfolio_url}</a>` : '-'}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Registration Details</h3>
                        <div class="detail-grid">
                            <div><strong>Submitted:</strong> ${new Date(registration.submitted_at).toLocaleString()}</div>
                            ${registration.reviewed_at ? `<div><strong>Reviewed:</strong> ${new Date(registration.reviewed_at).toLocaleString()}</div>` : ''}
                        </div>
                    </div>
                    
                    ${registration.rejection_reason ? `
                    <div class="detail-section">
                        <h3>Rejection Reason</h3>
                        <p>${registration.rejection_reason}</p>
                    </div>
                    ` : ''}
                    
                    ${registration.status === 'pending' ? `
                    <div class="detail-actions">
                        <button id="approveBtn" class="btn btn-success">Approve</button>
                        <button id="rejectBtn" class="btn btn-danger">Reject</button>
                        <a href="/alumni/registrations/" class="btn btn-secondary">Back</a>
                    </div>
                    ` : `
                    <div class="detail-actions">
                        <a href="/alumni/registrations/" class="btn btn-secondary">Back</a>
                    </div>
                    `}
                </div>
            `;
            
            if (registration.status === 'pending') {
                document.getElementById('approveBtn').addEventListener('click', () => this.approveRegistration(registration.id));
                document.getElementById('rejectBtn').addEventListener('click', () => this.rejectRegistration(registration.id));
            }
        } catch (error) {
            console.error('Error loading registration detail:', error);
            Utils.showToast('Failed to load registration detail', 'danger');
        }
    },

    async approveRegistration(registrationId) {
        const confirmed = confirm('Are you sure you want to approve this registration?');
        if (!confirmed) return;
        
        try {
            const response = await Api.post(`/alumni/admin/registrations/${registrationId}/approve/`);
            if (response.success) {
                Utils.showToast(response.message || 'Registration approved successfully', 'success');
                window.location.href = '/alumni/registrations/';
            }
        } catch (error) {
            console.error('Error approving registration:', error);
            Utils.showToast(error.data?.message || error.data?.detail || 'Failed to approve registration', 'danger');
        }
    },

    async rejectRegistration(registrationId) {
        const reason = prompt('Please enter rejection reason:');
        if (!reason) return;
        
        try {
            const response = await Api.post(`/alumni/admin/registrations/${registrationId}/reject/`, { rejection_reason: reason });
            if (response.success) {
                Utils.showToast(response.message || 'Registration rejected successfully', 'success');
                window.location.href = '/alumni/registrations/';
            }
        } catch (error) {
            console.error('Error rejecting registration:', error);
            Utils.showToast(error.data?.message || error.data?.detail || 'Failed to reject registration', 'danger');
        }
    },

    getStatusBadgeClass(status) {
        const classes = {
            'pending': 'warning',
            'approved': 'success',
            'rejected': 'danger'
        };
        return classes[status] || 'secondary';
    },

    setupActions() {
        // Additional action setup if needed
    }
};
