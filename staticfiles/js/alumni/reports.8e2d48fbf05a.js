const AlumniReports = {
    init() {
        this.loadReports();
    },

    async loadReports() {
        try {
            const response = await Api.get('/alumni/admin/dashboard-stats/');
            const stats = response.data || {};
            
            const container = document.getElementById('reports-container');
            
            container.innerHTML = `
                <div class="reports-summary">
                    <h3>Alumni Statistics</h3>
                    <div class="stats-grid">
                        <div class="stat-card">
                            <div class="stat-value">${stats.total_alumni}</div>
                            <div class="stat-label">Total Alumni</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">${stats.approved_alumni}</div>
                            <div class="stat-label">Approved</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">${stats.pending_registrations}</div>
                            <div class="stat-label">Pending Registrations</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">${stats.rejected_registrations}</div>
                            <div class="stat-label">Rejected Registrations</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">${stats.suspended_alumni}</div>
                            <div class="stat-label">Suspended</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">${stats.pending_jobs}</div>
                            <div class="stat-label">Pending Jobs</div>
                        </div>
                    </div>
                </div>
                
                <div class="alumni-by-department">
                    <h3>Alumni by Department</h3>
                    <table class="data-table">
                        <thead>
                            <tr>
                                <th>Department</th>
                                <th>Count</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${stats.alumni_by_department && stats.alumni_by_department.length > 0 ? 
                                stats.alumni_by_department.map(dept => `
                                    <tr>
                                        <td>${dept.student__department__name || 'Unknown'}</td>
                                        <td>${dept.count}</td>
                                    </tr>
                                `).join('') : 
                                '<tr><td colspan="2" class="text-center">No data available</td></tr>'
                            }
                        </tbody>
                    </table>
                </div>
            `;
        } catch (error) {
            console.error('Error loading reports:', error);
            Utils.showToast('Failed to load reports', 'danger');
        }
    }
};
