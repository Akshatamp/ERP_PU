const AlumniPending = {
    init() {
        this.loadPendingAlumni();
    },

    async loadPendingAlumni() {
        try {
            const response = await Api.get('/alumni/admin/registrations/?status=pending');
            const registrations = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('pending-alumni-container');
            
            container.innerHTML = `
                <div class="table-container">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Student ID</th>
                                <th>Name</th>
                                <th>Department</th>
                                <th>Program</th>
                                <th>Email</th>
                                <th>Submitted</th>
                                <th>Company</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${registrations.length > 0 ? registrations.map(registration => `
                                <tr>
                                    <td>${registration.student_id}</td>
                                    <td>${registration.student_name}</td>
                                    <td>${registration.department || '-'}</td>
                                    <td>${registration.program || '-'}</td>
                                    <td>${registration.email}</td>
                                    <td>${registration.submitted_at ? new Date(registration.submitted_at).toLocaleDateString() : '-'}</td>
                                    <td>${registration.current_company || '-'}</td>
                                    <td>
                                        <a href="/alumni/registrations/${registration.id}/" class="btn btn-sm btn-primary">Review</a>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="8" class="text-center">No pending registrations found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;
        } catch (error) {
            console.error('Error loading pending alumni:', error);
            Utils.showToast('Failed to load pending alumni', 'danger');
        }
    }
};
