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

    async loadApprovedAlumni() {
        try {
            const response = await Api.get('/alumni/admin/alumni/?status=approved');
            const alumni = Array.isArray(response) ? response : (response.results || []);

            const container = document.getElementById('approved-alumni-container');

            container.innerHTML = `
                <div class="table-container">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Alumni ID</th>
                                <th>Name</th>
                                <th>Department</th>
                                <th>Company</th>
                                <th>Designation</th>
                                <th>Location</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${alumni.length > 0 ? alumni.map(alum => `
                                <tr>
                                    <td>${this.escapeHtml(alum.alumni_id)}</td>
                                    <td>${this.escapeHtml(`${alum.user?.first_name || ''} ${alum.user?.last_name || ''}`.trim())}</td>
                                    <td>${this.escapeHtml(alum.student?.department || alum.submitted_department || '-')}</td>
                                    <td>${this.escapeHtml(alum.current_company || '-')}</td>
                                    <td>${this.escapeHtml(alum.designation || '-')}</td>
                                    <td>${this.escapeHtml(alum.current_city || '-')}</td>
                                    <td>
                                        <a href="/alumni/directory/${this.escapeHtml(alum.alumni_id)}/" class="btn btn-sm btn-primary">View</a>
                                        <button class="btn btn-sm btn-warning suspend-btn" data-id="${this.escapeHtml(alum.alumni_id)}">Suspend</button>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="7" class="text-center">No approved alumni found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;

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
