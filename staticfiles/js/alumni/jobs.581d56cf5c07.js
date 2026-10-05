const AlumniJobs = {
    init() {
        this.loadJobs();
    },

    async loadJobs() {
        try {
            const response = await Api.get('/alumni/admin/jobs/pending/');
            const jobs = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('jobs-container');
            
            container.innerHTML = `
                <div class="table-container">
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Title</th>
                                <th>Company</th>
                                <th>Location</th>
                                <th>Posted By</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${jobs.length > 0 ? jobs.map(job => `
                                <tr>
                                    <td>${job.title}</td>
                                    <td>${job.company}</td>
                                    <td>${job.location}</td>
                                    <td>${job.posted_by_name || '-'}</td>
                                    <td>
                                        <span class="badge badge-${this.getStatusBadgeClass(job.status)}">${job.status}</span>
                                    </td>
                                    <td>
                                        ${job.status === 'pending' ? `
                                            <button class="btn btn-sm btn-success approve-btn" data-id="${job.id}">Approve</button>
                                            <button class="btn btn-sm btn-danger reject-btn" data-id="${job.id}">Reject</button>
                                        ` : '-'}
                                    </td>
                                </tr>
                            `).join('') : '<tr><td colspan="6" class="text-center">No pending jobs found</td></tr>'}
                        </tbody>
                    </table>
                </div>
            `;
            
            // Add event listeners for approve/reject buttons
            document.querySelectorAll('.approve-btn').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const jobId = e.target.dataset.id;
                    this.approveJob(jobId);
                });
            });
            
            document.querySelectorAll('.reject-btn').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const jobId = e.target.dataset.id;
                    this.rejectJob(jobId);
                });
            });
        } catch (error) {
            console.error('Error loading jobs:', error);
            Utils.showToast('Failed to load jobs', 'danger');
        }
    },

    async approveJob(jobId) {
        try {
            const response = await Api.post(`/alumni/admin/jobs/${jobId}/approve/`);
            if (response.success) {
                Utils.showToast(response.message || 'Job approved successfully', 'success');
                this.loadJobs();
            }
        } catch (error) {
            console.error('Error approving job:', error);
            Utils.showToast(error.data?.message || error.data?.detail || 'Failed to approve job', 'danger');
        }
    },

    async rejectJob(jobId) {
        try {
            const response = await Api.post(`/alumni/admin/jobs/${jobId}/reject/`);
            if (response.success) {
                Utils.showToast(response.message || 'Job rejected successfully', 'success');
                this.loadJobs();
            }
        } catch (error) {
            console.error('Error rejecting job:', error);
            Utils.showToast(error.data?.message || error.data?.detail || 'Failed to reject job', 'danger');
        }
    },

    getStatusBadgeClass(status) {
        const classes = {
            'pending': 'warning',
            'approved': 'success',
            'rejected': 'danger'
        };
        return classes[status] || 'secondary';
    }
};
