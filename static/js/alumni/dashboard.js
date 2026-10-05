const AlumniDashboard = {
    init() {
        this.loadStats();
        this.loadCharts();
        this.loadRecentRegistrations();
    },

    async loadStats() {
        try {
            const response = await Api.get('/alumni/admin/dashboard-stats/');
            const stats = response || {};
            
            // Handle missing stats gracefully
            const safeStats = {
                total_alumni: stats.total_alumni || 0,
                approved_alumni: stats.approved_alumni || 0,
                pending_registrations: stats.pending_registrations || 0,
                rejected_registrations: stats.rejected_registrations || 0,
                suspended_alumni: stats.suspended_alumni || 0,
                pending_jobs: stats.pending_jobs || 0,
                approved_jobs: stats.approved_jobs || 0,
                alumni_by_department: stats.alumni_by_department || []
            };
            
            const statsContainer = document.getElementById('stats-container');
            statsContainer.innerHTML = `
                <div class="stat-card">
                    <div class="stat-icon">
                        <i class="fas fa-user-graduate"></i>
                    </div>
                    <div class="stat-content">
                        <div class="stat-value">${safeStats.total_alumni}</div>
                        <div class="stat-label">Total Alumni</div>
                    </div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">
                        <i class="fas fa-user-check"></i>
                    </div>
                    <div class="stat-content">
                        <div class="stat-value">${safeStats.approved_alumni}</div>
                        <div class="stat-label">Approved Alumni</div>
                    </div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">
                        <i class="fas fa-user-plus"></i>
                    </div>
                    <div class="stat-content">
                        <div class="stat-value">${safeStats.pending_registrations}</div>
                        <div class="stat-label">Pending Registrations</div>
                    </div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">
                        <i class="fas fa-user-times"></i>
                    </div>
                    <div class="stat-content">
                        <div class="stat-value">${safeStats.rejected_registrations}</div>
                        <div class="stat-label">Rejected Registrations</div>
                    </div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">
                        <i class="fas fa-user-slash"></i>
                    </div>
                    <div class="stat-content">
                        <div class="stat-value">${safeStats.suspended_alumni}</div>
                        <div class="stat-label">Suspended Alumni</div>
                    </div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">
                        <i class="fas fa-briefcase"></i>
                    </div>
                    <div class="stat-content">
                        <div class="stat-value">${safeStats.pending_jobs}</div>
                        <div class="stat-label">Pending Jobs</div>
                    </div>
                </div>
            `;
            
            // Update badge for pending registrations
            Sidebar.updateBadge('pending_registrations', safeStats.pending_registrations);
        } catch (error) {
            console.error('Error loading alumni stats:', error);
            Utils.showToast('Failed to load alumni statistics', 'danger');
        }
    },

    async loadCharts() {
        try {
            const response = await Api.get('/alumni/admin/dashboard-stats/');
            const stats = response || {};
            
            const chartsContainer = document.getElementById('charts-container');
            
            // Alumni by Department Chart
            if (stats.alumni_by_department && stats.alumni_by_department.length > 0) {
                const deptLabels = stats.alumni_by_department.map(item => item.student__department__name || 'Unknown');
                const deptData = stats.alumni_by_department.map(item => item.count);
                
                chartsContainer.innerHTML += `
                    <div class="chart-card">
                        <h3>Alumni by Department</h3>
                        <canvas id="alumniByDeptChart"></canvas>
                    </div>
                `;
                
                setTimeout(() => {
                    const ctx = document.getElementById('alumniByDeptChart').getContext('2d');
                    new Chart(ctx, {
                        type: 'bar',
                        data: {
                            labels: deptLabels,
                            datasets: [{
                                label: 'Number of Alumni',
                                data: deptData,
                                backgroundColor: 'rgba(54, 162, 235, 0.8)',
                                borderColor: 'rgba(54, 162, 235, 1)',
                                borderWidth: 1
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: false,
                            scales: {
                                y: {
                                    beginAtZero: true
                                }
                            }
                        }
                    });
                }, 100);
            } else {
                // Show empty state if no data
                chartsContainer.innerHTML = `
                    <div class="chart-card">
                        <h3>Alumni by Department</h3>
                        <p class="text-secondary">No alumni data available</p>
                    </div>
                `;
            }
        } catch (error) {
            console.error('Error loading alumni charts:', error);
            const chartsContainer = document.getElementById('charts-container');
            if (chartsContainer) {
                chartsContainer.innerHTML = `
                    <div class="chart-card">
                        <h3>Alumni by Department</h3>
                        <p class="text-danger">Failed to load chart data</p>
                    </div>
                `;
            }
        }
    },

    async loadRecentRegistrations() {
        try {
            const response = await Api.get('/alumni/admin/registrations/?status=pending');
            const registrations = Array.isArray(response) ? response.slice(0, 5) : (response.results || []).slice(0, 5);
            
            const listsContainer = document.getElementById('lists-container');
            
            if (registrations.length > 0) {
                listsContainer.innerHTML += `
                    <div class="list-card">
                        <h3>Recent Registration Requests</h3>
                        <div class="alumni-dashboard-table-wrap">
                        <table class="data-table">
                            <thead>
                                <tr>
                                    <th>Student ID</th>
                                    <th>Name</th>
                                    <th>Department</th>
                                    <th>Submitted</th>
                                    <th>Actions</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${registrations.map(reg => `
                                    <tr>
                                        <td>${reg.student_id}</td>
                                        <td>${reg.student_name}</td>
                                        <td>${reg.department || '-'}</td>
                                        <td>${new Date(reg.submitted_at).toLocaleDateString()}</td>
                                        <td>
                                            <a href="/alumni/registrations/${reg.id}/" class="btn btn-sm btn-primary">View</a>
                                        </td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                        </div>
                        <div class="list-footer">
                            <a href="/alumni/registrations/" class="btn btn-secondary">View All</a>
                        </div>
                    </div>
                `;
            }
        } catch (error) {
            console.error('Error loading recent registrations:', error);
        }
    }
};
