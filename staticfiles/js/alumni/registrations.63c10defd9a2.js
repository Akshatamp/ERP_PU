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
            console.log('RESPONSE:', response);
            console.log('RESPONSE.DATA:', response.data);
            if (Array.isArray(response.data)) {
                registrations = response.data;
            } else if (response.data && Array.isArray(response.data.results)) {
                registrations = response.data.results;
            } else {
                registrations = [];
            }
            console.log('REG COUNT:', registrations.length);
            
            const container = document.getElementById('registrations-container');
            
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
                                <th>Student ID</th>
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
                                    <td>${reg.student_id}</td>
                                    <td>${reg.student_name}</td>
                                    <td>${reg.department}</td>
                                    <td>${reg.program}</td>
                                    <td>${reg.email}</td>
                                    <td>${reg.current_company || '-'}</td>
                                    <td>${new Date(reg.submitted_at).toLocaleDateString()}</td>
                                    <td>
                                        <span class="badge badge-${this.getStatusBadgeClass(reg.status)}">${reg.status}</span>
                                    </td>
                                    <td>
                                        <a href="/alumni/registrations/${reg.id}/" class="btn btn-sm btn-primary">View</a>
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="9" class="text-center">No registrations found</td></tr>'}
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

    setupFilters() {
        // Additional filter setup if needed
    }
};
