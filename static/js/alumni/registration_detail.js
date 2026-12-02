const AlumniRegistrationDetail = {
    init() {
        this.loadRegistrationDetail();
        this.setupActions();
    },

    async loadRegistrationDetail() {
        try {
            const pathParts = window.location.pathname.split('/').filter(Boolean);
            const registrationId = pathParts[pathParts.length - 1];
            
            const response = await Api.get(`/alumni/admin/registrations/${registrationId}/`);
            const registration = response;

            const escapeHtml = value => String(value ?? '-').replace(/[&<>"']/g, character => ({
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#39;',
            })[character]);
            const safeUrl = value => {
                try {
                    const url = new URL(value, window.location.origin);
                    return ['http:', 'https:'].includes(url.protocol) ? escapeHtml(url.href) : '';
                } catch {
                    return '';
                }
            };
            const photoUrl = safeUrl(registration.applicant_photo);
            const container = document.getElementById('registration-detail-container');
            
            container.innerHTML = `
                <div class="registration-detail">
                    <div class="detail-header">
                        <h2>Registration Request #${registration.id}</h2>
                        <span class="badge badge-${this.getStatusBadgeClass(registration.status)}">${escapeHtml(registration.status)}</span>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Applicant Information</h3>
                        ${photoUrl ? `<img src="${photoUrl}" alt="${escapeHtml(registration.student_name)}" style="width:120px;height:120px;object-fit:cover;border-radius:50%;margin-bottom:16px">` : ''}
                        <div class="detail-grid">
                            <div><strong>Student ID (if applicable):</strong> ${escapeHtml(registration.student_id || '-')}</div>
                            <div><strong>Name:</strong> ${escapeHtml(registration.student_name)}</div>
                            <div><strong>Department:</strong> ${escapeHtml(registration.department || '-')}</div>
                            <div><strong>Program:</strong> ${escapeHtml(registration.program || '-')}</div>
                            <div><strong>Academic Year:</strong> ${escapeHtml(registration.academic_year || '-')}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Contact Information</h3>
                        <div class="detail-grid">
                            <div><strong>Email:</strong> ${escapeHtml(registration.email)}</div>
                            <div><strong>Phone:</strong> ${escapeHtml(registration.phone)}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Professional Information</h3>
                        <div class="detail-grid">
                            <div><strong>Company:</strong> ${escapeHtml(registration.current_company)}</div>
                            <div><strong>Designation:</strong> ${escapeHtml(registration.designation)}</div>
                            <div><strong>City:</strong> ${escapeHtml(registration.current_city)}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Social Profiles</h3>
                        <div class="detail-grid">
                            <div><strong>LinkedIn:</strong> ${safeUrl(registration.linkedin_url) ? `<a href="${safeUrl(registration.linkedin_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(registration.linkedin_url)}</a>` : '-'}</div>
                            <div><strong>GitHub:</strong> ${safeUrl(registration.github_url) ? `<a href="${safeUrl(registration.github_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(registration.github_url)}</a>` : '-'}</div>
                            <div><strong>Portfolio:</strong> ${safeUrl(registration.portfolio_url) ? `<a href="${safeUrl(registration.portfolio_url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(registration.portfolio_url)}</a>` : '-'}</div>
                        </div>
                    </div>
                    
                    <div class="detail-section">
                        <h3>Registration Details</h3>
                        <div class="detail-grid">
                            <div><strong>Submitted:</strong> ${escapeHtml(new Date(registration.submitted_at).toLocaleString())}</div>
                            ${registration.reviewed_at ? `<div><strong>Reviewed:</strong> ${new Date(registration.reviewed_at).toLocaleString()}</div>` : ''}
                        </div>
                    </div>
                    
                    ${registration.rejection_reason ? `
                    <div class="detail-section">
                        <h3>Rejection Reason</h3>
                        <p>${escapeHtml(registration.rejection_reason)}</p>
                    </div>
                    ` : ''}
                    
                    ${['pending', 'rejected'].includes(registration.status) ? `
                    <div class="detail-actions">
                        <button id="approveBtn" class="btn btn-success">${registration.status === 'rejected' ? 'Approve Request' : 'Approve'}</button>
                        ${registration.status === 'pending' ? '<button id="rejectBtn" class="btn btn-danger">Reject</button>' : ''}
                        <a href="/alumni/registrations/" class="btn btn-secondary">Back</a>
                    </div>
                    ` : `
                    <div class="detail-actions">
                        <a href="/alumni/registrations/" class="btn btn-secondary">Back</a>
                    </div>
                    `}
                </div>
            `;
            
            if (['pending', 'rejected'].includes(registration.status)) {
                document.getElementById('approveBtn').addEventListener('click', () => this.approveRegistration(registration.id));
            }
            if (registration.status === 'pending') {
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
