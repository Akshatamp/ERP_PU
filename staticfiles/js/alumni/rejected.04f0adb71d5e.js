const AlumniRejected = {
    init() {
        this.loadRejectedAlumni();
    },

    async loadRejectedAlumni() {
        try {
            const response = await Api.get('/alumni/admin/alumni/?status=rejected');
            const alumni = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('rejected-alumni-container');
            
            container.innerHTML = `
                <div class="table-container">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Alumni ID</th>
                                <th>Name</th>
                                <th>Department</th>
                                <th>Rejection Reason</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${alumni.length > 0 ? alumni.map(alum => `
                                <tr>
                                    <td>${alum.alumni_id}</td>
                                    <td>${alum.user?.first_name} ${alum.user?.last_name}</td>
                                    <td>${alum.student?.department || '-'}</td>
                                    <td>${alum.rejection_reason || '-'}</td>
                                    <td>
                                        <a href="/alumni/directory/${alum.alumni_id}/" class="btn btn-sm btn-primary">View</a>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="5" class="text-center">No rejected alumni found</td></tr>'}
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
