const AdmissionStatistics = {
    state: {
        stats: {},
        recentAdmissions: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        this.loadStats();
        this.loadRecentAdmissions();
    },

    async loadStats() {
        try {
            const response = await Api.get('/reports/admissions/statistics/');
            this.state.stats = response || {};

            // Update stat cards
            document.getElementById('this-month-count').textContent = this.state.stats.this_month || 0;
            document.getElementById('total-count').textContent = this.state.stats.total || 0;

            // Render charts
            this.renderStatusChart();
            this.renderProgramChart();
        } catch (error) {
            console.error('Failed to load admission statistics:', error);
            document.getElementById('this-month-count').textContent = '-';
            document.getElementById('total-count').textContent = '-';
        }
    },

    async loadRecentAdmissions() {
        try {
            Utils.showLoading('recent-table-body');

            const response = await Api.get('/reports/admissions/recent/', { days: 30 });
            this.state.recentAdmissions = response.results || response || [];

            this.renderRecentTable();
        } catch (error) {
            console.error('Failed to load recent admissions:', error);
            Utils.showError('recent-table-body', 'Failed to load recent admissions. Please try again.');
        }
    },

    renderRecentTable() {
        const tbody = document.getElementById('recent-table-body');

        if (!this.state.recentAdmissions || this.state.recentAdmissions.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center">No recent admissions found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.recentAdmissions.map(item => `
            <tr>
                <td>${Utils.escapeHtml(item.student_id || 'N/A')}</td>
                <td>${Utils.escapeHtml(item.full_name || item.user?.full_name || 'N/A')}</td>
                <td>${Utils.escapeHtml(item.program_short_name || item.program_name || 'N/A')}</td>
                <td>${Utils.formatDate(item.admission_date)}</td>
                <td>${Utils.getStatusBadge(item.status)}</td>
            </tr>
        `).join('');
    },

    renderStatusChart() {
        const canvas = document.getElementById('chart-status');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        if (!ctx) return;

        const statusData = this.state.stats.by_status || {};

        const labels = Object.keys(statusData);
        const data = Object.values(statusData);

        // Define colors for different statuses
        const colorMap = {
            'pending': 'rgba(255, 206, 86, 0.8)',
            'approved': 'rgba(75, 192, 192, 0.8)',
            'rejected': 'rgba(255, 99, 132, 0.8)',
            'enrolled': 'rgba(54, 162, 235, 0.8)'
        };

        const backgroundColors = labels.map(label => colorMap[label] || 'rgba(201, 203, 207, 0.8)');

        if (this.statusChart) {
            this.statusChart.destroy();
        }

        this.statusChart = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: labels.map(l => Utils.capitalize(l)),
                datasets: [{
                    data: data,
                    backgroundColor: backgroundColors,
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    },

    renderProgramChart() {
        const canvas = document.getElementById('chart-program');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        if (!ctx) return;

        const programData = this.state.stats.by_program || [];

        const labels = programData.map(item => item.program_name || 'Unknown');
        const data = programData.map(item => item.count || 0);

        if (this.programChart) {
            this.programChart.destroy();
        }

        this.programChart = new Chart(ctx, {
            type: 'pie',
            data: {
                labels: labels,
                datasets: [{
                    data: data,
                    backgroundColor: [
                        'rgba(54, 162, 235, 0.8)',
                        'rgba(255, 99, 132, 0.8)',
                        'rgba(255, 206, 86, 0.8)',
                        'rgba(75, 192, 192, 0.8)',
                        'rgba(153, 102, 255, 0.8)',
                        'rgba(255, 159, 64, 0.8)'
                    ],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }
};

document.addEventListener('DOMContentLoaded', () => AdmissionStatistics.init());
