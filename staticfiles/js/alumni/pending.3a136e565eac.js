const AlumniPending = {
    init() {
        this.loadPendingAlumni();
    },

    async loadPendingAlumni() {
        try {
            const response = await Api.get('/alumni/admin/alumni/?status=pending');
            const alumni = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('pending-alumni-container');
            
            container.innerHTML = `
                <div class="table-container">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Alumni ID</th>
                                <th>Name</th>
                                <th>Department</th>
                                <th>Company</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${alumni.length > 0 ? alumni.map(alum => `
                                <tr>
                                    <td>${alum.alumni_id}</td>
                                    <td>${alum.user?.first_name} ${alum.user?.last_name}</td>
                                    <td>${alum.student?.department || '-'}</td>
                                    <td>${alum.current_company || '-'}</td>
                                    <td>
                                        <a href="/alumni/directory/${alum.alumni_id}/" class="btn btn-sm btn-primary">View</a>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="5" class="text-center">No pending alumni found</td></tr>'}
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
