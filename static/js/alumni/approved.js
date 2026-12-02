const AlumniApproved = {
    init() {
        ImportHelper.init({
            importUrl: '/alumni/admin/alumni/import/',
            templateUrl: '/alumni/admin/alumni/import/template/',
            filename: 'alumni_approved_import_template.xlsx',
            roles: ['platform_admin', 'super_admin', 'alumni_admin'],
            onComplete: () => this.loadApprovedAlumni(),
        });
        this.loadApprovedAlumni();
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

    getAcademicYear(alumnus) {
        const value = (alumnus && (alumnus.academic_year || alumnus.student?.academic_year)) || '';
        return String(value).trim();
    },

    async loadApprovedAlumni() {
        try {
            const params = new URLSearchParams(window.location.search);
            const selectedAcademicYear = params.get('academic_year') || '';

            const response = await Api.get('/alumni/admin/alumni/?status=approved');
            const alumni = this.extractArray(response);
            const academicYears = [...new Set(
                alumni.map(alum => this.getAcademicYear(alum)).filter(Boolean)
            )].sort((a, b) => b.localeCompare(a));
            const visibleAlumni = selectedAcademicYear
                ? alumni.filter(alum => this.getAcademicYear(alum) === selectedAcademicYear)
                : alumni;

            const container = document.getElementById('approved-alumni-container');
            if (!container) return;

            container.innerHTML = `
                <div class="filter-bar">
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
                                <th>Alumni ID</th>
                                <th>Name</th>
                                <th>Department</th>
                                <th>Academic Year</th>
                                <th>Company</th>
                                <th>Designation</th>
                                <th>Location</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${visibleAlumni.length > 0 ? visibleAlumni.map(alum => `
                                <tr>
                                    <td>${this.escapeHtml(alum.alumni_id)}</td>
                                    <td>${this.escapeHtml(`${alum.user?.first_name || ''} ${alum.user?.last_name || ''}`.trim())}</td>
                                    <td>${this.escapeHtml(alum.student?.department || alum.submitted_department || '-')}</td>
                                    <td>${this.escapeHtml(this.getAcademicYear(alum) || '-')}</td>
                                    <td>${this.escapeHtml(alum.current_company || '-')}</td>
                                    <td>${this.escapeHtml(alum.designation || '-')}</td>
                                    <td>${this.escapeHtml(alum.current_city || '-')}</td>
                                    <td>
                                        <a href="/alumni/directory/${this.escapeHtml(alum.alumni_id)}/" class="btn btn-sm btn-primary">View</a>
                                        <button class="btn btn-sm btn-warning suspend-btn" data-id="${this.escapeHtml(alum.alumni_id)}">Suspend</button>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="8" class="text-center">No approved alumni found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;

            document.getElementById('academicYearFilter').addEventListener('change', (e) => {
                this.navigate({ academic_year: e.target.value });
            });

            // Add event listeners for suspend buttons
            document.querySelectorAll('.suspend-btn').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const alumniId = e.target.dataset.id;
                    this.suspendAlumni(alumniId);
                });
            });
        } catch (error) {
            console.error('Error loading approved alumni:', error);
            Utils.showToast('Failed to load approved alumni', 'danger');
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

    escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, character => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
        })[character]);
    },

    async suspendAlumni(alumniId) {
        const reason = prompt('Please enter suspension reason:');
        if (!reason) return;

        try {
            const response = await Api.post(`/alumni/admin/alumni/${alumniId}/suspend/`, { reason });
            if (response.success) {
                Utils.showToast(response.message || 'Alumni suspended successfully', 'success');
                this.loadApprovedAlumni();
            }
        } catch (error) {
            console.error('Error suspending alumni:', error);
            Utils.showToast(error.data?.message || error.data?.detail || 'Failed to suspend alumni', 'danger');
        }
    }
};
