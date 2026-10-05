const AlumniRejected = {
    init() {
        this.loadRejectedAlumni();
    },

    async loadRejectedAlumni() {
        try {
            const response = await Api.get('/alumni/admin/registrations/?status=rejected');
            const registrations = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('rejected-alumni-container');
            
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
                                <th>Rejection Reason</th>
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
                                    <td>${registration.rejection_reason || '-'}</td>
                                    <td>
                                        <a href="/alumni/registrations/${registration.id}/" class="btn btn-sm btn-primary">View</a>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="8" class="text-center">No rejected registrations found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;
        } catch (error) {
            console.error('Error loading rejected alumni:', error);
            Utils.showToast('Failed to load rejected alumni', 'danger');
        }
    }
};
