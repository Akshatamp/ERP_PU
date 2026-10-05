const AlumniRegistrations = {
    init() {
        this.loadRegistrations();
        this.setupFilters();
    },

    async loadRegistrations() {
        try {
            const status = new URLSearchParams(window.location.search).get('status') || 'pending';
            const response = await Api.get(`/alumni/admin/registrations/?status=${status}`);
            let registrations = [];
            // Try multiple possible structures
            if (Array.isArray(response)) {
                registrations = response;
            } else if (Array.isArray(response.results)) {
                registrations = response.results;
            } else {
                registrations = [];
            }
            
            const container = document.getElementById('registrations-container');
            if (!container) return;
            
            container.innerHTML = `
                <div class="filter-bar">
                    <select id="statusFilter" class="form-control">
                        <option value="pending" ${status === 'pending' ? 'selected' : ''}>Pending</option>
                        <option value="approved" ${status === 'approved' ? 'selected' : ''}>Approved</option>
                        <option value="rejected" ${status === 'rejected' ? 'selected' : ''}>Rejected</option>
                    </select>
                </div>
                
                <div class="table-container">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Photo</th>
                                <th>Student ID (if applicable)</th>
                                <th>Name</th>
                                <th>Department</th>
                                <th>Program</th>
                                <th>Email</th>
                                <th>Company</th>
                                <th>Submitted</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${registrations.length > 0 ? registrations.map(reg => `
                                <tr>
                                <td>${this.getPhotoMarkup(reg.applicant_photo, reg.student_name)}</td>
                                <td>${this.escapeHtml(reg.student_id || '-')}</td>
                                    <td>${this.escapeHtml(reg.student_name || '-')}</td>
                                    <td>${this.escapeHtml(reg.department || '-')}</td>
                                    <td>${this.escapeHtml(reg.program || '-')}</td>
                                    <td>${this.escapeHtml(reg.email || '-')}</td>
                                    <td>${this.escapeHtml(reg.current_company || '-')}</td>
                                    <td>${this.escapeHtml(new Date(reg.submitted_at).toLocaleDateString())}</td>
                                    <td>
                                        <span class="badge badge-${this.getStatusBadgeClass(reg.status)}">${this.escapeHtml(reg.status)}</span>
                                    </td>
                                    <td>
                                        <a href="/alumni/registrations/${reg.id}/" class="btn btn-sm btn-primary">View</a>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="10" class="text-center">No registrations found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;
            
            document.getElementById('statusFilter').addEventListener('change', (e) => {
                window.location.href = `/alumni/registrations/?status=${e.target.value}`;
            });
        } catch (error) {
            console.error('Error loading registrations:', error);
            Utils.showToast('Failed to load registrations', 'danger');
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

    escapeHtml(value) {
        return String(value).replace(/[&<>"']/g, character => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
        })[character]);
    },

    getPhotoMarkup(photoUrl, applicantName) {
        if (!photoUrl) return '-';
        try {
            const url = new URL(photoUrl, window.location.origin);
            if (!['http:', 'https:'].includes(url.protocol)) return '-';
            return `<img src="${this.escapeHtml(url.href)}" alt="${this.escapeHtml(applicantName || 'Applicant')}" style="width:40px;height:40px;object-fit:cover;border-radius:50%">`;
        } catch {
            return '-';
        }
    },

    setupFilters() {
        // Additional filter setup if needed
    }
};
