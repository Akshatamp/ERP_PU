const EnrollmentStatus = {
    state: {
        programData: [],
        semesterData: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        this.loadProgramEnrollment();
        this.loadSemesterEnrollment();
    },

    async loadProgramEnrollment() {
        try {
            Utils.showLoading('program-table-body');

            const response = await Api.get('/reports/enrollment/by-program/');
            this.state.programData = response.results || response || [];

            this.renderProgramTable();
            this.renderProgramChart();
        } catch (error) {
            console.error('Failed to load program enrollment:', error);
            Utils.showError('program-table-body', 'Failed to load enrollment data. Please try again.');
        }
    },

    async loadSemesterEnrollment() {
        try {
            Utils.showLoading('semester-table-body');

            const response = await Api.get('/reports/enrollment/by-semester/');
            this.state.semesterData = response.results || response || [];

            this.renderSemesterTable();
            this.renderSemesterChart();
        } catch (error) {
            console.error('Failed to load year enrollment:', error);
            Utils.showError('semester-table-body', 'Failed to load year data. Please try again.');
        }
    },

    renderProgramTable() {
        const tbody = document.getElementById('program-table-body');

        if (!this.state.programData || this.state.programData.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center">No data available</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.programData.map(item => `
            <tr>
                <td>${Utils.escapeHtml(item.program_name || '-')}</td>
                <td>${item.total || 0}</td>
                <td>${item.admitted || 0}</td>
                <td>${item.enrolled || 0}</td>
                <td>${item.active || 0}</td>
            </tr>
        `).join('');
    },

    renderSemesterTable() {
        const tbody = document.getElementById('semester-table-body');

        if (!this.state.semesterData || this.state.semesterData.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="text-center">No data available</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.semesterData.map(item => `
            <tr>
                <td>${Utils.escapeHtml(item.program_name || '-')}</td>
                <td>${Utils.escapeHtml(item.semester_name || '-')}</td>
                <td>${item.total_students || 0}</td>
                <td>${item.active_students || 0}</td>
            </tr>
        `).join('');
    },

    renderProgramChart() {
        const canvas = document.getElementById('chart-program-enrollment');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        if (!ctx) return;

        const labels = this.state.programData.map(item => item.program_name || 'Unknown');
        const data = this.state.programData.map(item => item.enrolled || 0);

        if (this.programChart) {
            this.programChart.destroy();
        }

        this.programChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Enrolled Students',
                    data: data,
                    backgroundColor: 'rgba(54, 162, 235, 0.8)',
                    borderColor: 'rgba(54, 162, 235, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0
                        }
                    }
                }
            }
        });
    },

    renderSemesterChart() {
        const canvas = document.getElementById('chart-semester-enrollment');
        if (!canvas) return;

        const ctx = canvas.getContext('2d');
        if (!ctx) return;

        const labels = [...new Set(this.state.semesterData.map(item => item.semester_name || 'Unknown'))];
        const data = labels.map(label => {
            return this.state.semesterData
                .filter(item => (item.semester_name || 'Unknown') === label)
                .reduce((sum, item) => sum + (item.active_students || 0), 0);
        });

        if (this.semesterChart) {
            this.semesterChart.destroy();
        }

        this.semesterChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Active Students',
                    data: data,
                    borderColor: 'rgba(75, 192, 192, 1)',
                    backgroundColor: 'rgba(75, 192, 192, 0.2)',
                    tension: 0.1,
                    fill: true
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0
                        }
                    }
                }
            }
        });
    }
};

document.addEventListener('DOMContentLoaded', () => EnrollmentStatus.init());
