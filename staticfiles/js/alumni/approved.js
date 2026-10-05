const AlumniApproved = {
    init() {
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
                                    <td>${alum.alumni_id}</td>
                                    <td>${alum.user?.first_name} ${alum.user?.last_name}</td>
                                    <td>${alum.student?.department?.name || '-'}</td>
                                    <td>${alum.current_company || '-'}</td>
                                    <td>${alum.designation || '-'}</td>
                                    <td>${alum.current_city || '-'}</td>
                                    <td>
                                        <a href="/alumni/directory/${alum.alumni_id}/" class="btn btn-sm btn-primary">View</a>
                                        <button class="btn btn-sm btn-warning suspend-btn" data-id="${alum.alumni_id}">Suspend</button>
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
