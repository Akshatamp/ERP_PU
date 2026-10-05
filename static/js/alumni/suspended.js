const AlumniSuspended = {
    init() {
        this.loadSuspendedAlumni();
    },

    async loadSuspendedAlumni() {
        try {
            const response = await Api.get('/alumni/admin/alumni/?status=suspended');
            const alumni = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('suspended-alumni-container');
            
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
                                        <button class="btn btn-sm btn-success restore-btn" data-id="${alum.alumni_id}">Restore</button>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="5" class="text-center">No suspended alumni found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;
            
            // Add event listeners for restore buttons
            document.querySelectorAll('.restore-btn').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const alumniId = e.target.dataset.id;
                    this.restoreAlumni(alumniId);
                });
            });
        } catch (error) {
            console.error('Error loading suspended alumni:', error);
            Utils.showToast('Failed to load suspended alumni', 'danger');
        }
    },

    async restoreAlumni(alumniId) {
        const confirmed = confirm('Are you sure you want to restore this alumni?');
        if (!confirmed) return;
        
        try {
            const response = await Api.post(`/alumni/admin/alumni/${alumniId}/restore/`);
            if (response.success) {
                Utils.showToast(response.message || 'Alumni restored successfully', 'success');
                this.loadSuspendedAlumni();
            }
        } catch (error) {
            console.error('Error restoring alumni:', error);
            Utils.showToast(error.data?.message || error.data?.detail || 'Failed to restore alumni', 'danger');
        }
    }
};
