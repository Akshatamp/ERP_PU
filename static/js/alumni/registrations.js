const AlumniRegistrations = {
    init() {
        this.loadRegistrations();
        this.setupFilters();
    },

    extractArray(response) {
        if (Array.isArray(response)) return response;
        if (response && Array.isArray(response.results)) return response.results;
        if (response && response.data) {
            if (Array.isArray(response.data)) return response.data;
            if (Array.isArray(response.data.results)) return response.data.results;
        }
        return [];
    },

    getAcademicYear(registration) {
        const value = registration && registration.academic_year;
        return value ? String(value).trim() : '';
    },

    async loadRegistrations() {
        try {
            const params = new URLSearchParams(window.location.search);
            const status = params.get('status') || 'pending';
            const selectedAcademicYear = params.get('academic_year') || '';

            const response = await Api.get(`/alumni/admin/registrations/?status=${encodeURIComponent(status)}`);
            const registrations = this.extractArray(response);
            const academicYears = [...new Set(
                registrations.map(reg => this.getAcademicYear(reg)).filter(Boolean)
            )].sort((a, b) => b.localeCompare(a));
            const visibleRegistrations = selectedAcademicYear
                ? registrations.filter(reg => this.getAcademicYear(reg) === selectedAcademicYear)
                : registrations;

            const container = document.getElementById('registrations-container');
            if (!container) return;

            container.innerHTML = `
                <div class="filter-bar">
                    <select id="statusFilter" class="form-control">
                        <option value="pending" ${status === 'pending' ? 'selected' : ''}>Pending</option>
                        <option value="approved" ${status === 'approved' ? 'selected' : ''}>Approved</option>
                        <option value="rejected" ${status === 'rejected' ? 'selected' : ''}>Rejected</option>
                    </select>
                    <select id="academicYearFilter" class="form-control">
                        <option value="">All Academic Years</option>
                        ${academicYears.map(year => `
                            <option value="${this.escapeHtml(year)}" ${year === selectedAcademicYear ? 'selected' : ''}>${this.escapeHtml(year)}</option>
                        `).join('')}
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
                                <th>Academic Year</th>
                                <th>Email</th>
                                <th>Company</th>
                                <th>Submitted</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${visibleRegistrations.length > 0 ? visibleRegistrations.map(reg => `
                                <tr>
                                <td>${this.getPhotoMarkup(reg.applicant_photo, reg.student_name)}</td>
                                <td>${this.escapeHtml(reg.student_id || '-')}</td>
                                    <td>${this.escapeHtml(reg.student_name || '-')}</td>
                                    <td>${this.escapeHtml(reg.department || '-')}</td>
                                    <td>${this.escapeHtml(reg.program || '-')}</td>
                                    <td>${this.escapeHtml(this.getAcademicYear(reg) || '-')}</td>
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
                            `).join('') : '<tr><td colspan="11" class="text-center">No registrations found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;

            document.getElementById('statusFilter').addEventListener('change', (e) => {
                this.navigate({ status: e.target.value, academic_year: '' });
            });
            document.getElementById('academicYearFilter').addEventListener('change', (e) => {
                this.navigate({ academic_year: e.target.value });
            });
        } catch (error) {
            console.error('Error loading registrations:', error);
            Utils.showToast('Failed to load registrations', 'danger');
        }
    },

    navigate(values) {
        const url = new URL(window.location.href);
        Object.entries(values).forEach(([key, value]) => {
            if (value) {
                url.searchParams.set(key, value);
            } else {
                url.searchParams.delete(key);
            }
        });
        window.location.href = url.toString();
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
