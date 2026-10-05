const AlumniReports = {
    metrics: [
        ['total_alumni', 'Total alumni', 'Registered alumni profiles'],
        ['approved_alumni', 'Approved alumni', 'Active alumni community'],
        ['pending_registrations', 'Pending registrations', 'Awaiting a decision'],
        ['rejected_registrations', 'Rejected registrations', 'Registration requests'],
        ['suspended_alumni', 'Suspended alumni', 'Profiles needing review'],
        ['pending_jobs', 'Jobs awaiting review', 'Unpublished job posts'],
        ['approved_jobs', 'Approved jobs', 'Visible opportunities']
    ],

    init() {
        document.getElementById('reports-container').addEventListener('click', (event) => {
            if (event.target.closest('[data-reload-reports]')) this.loadReports();
        });
        this.loadReports();
    },

    async loadReports() {
        const container = document.getElementById('reports-container');
        container.innerHTML = '<p class="text-secondary">Loading alumni reports…</p>';

        try {
            const stats = await Api.get('/alumni/admin/dashboard-stats/');
            this.render(stats || {});
        } catch (error) {
            container.innerHTML = `
                <div class="reports-error" role="alert">
                    <p>${Utils.escapeHtml(error.data?.detail || 'Could not load alumni reports.')}</p>
                    <button class="btn btn-primary" type="button" data-reload-reports>Try again</button>
                </div>
            `;
        }
    },

    render(stats) {
        const container = document.getElementById('reports-container');
        const departments = Array.isArray(stats.alumni_by_department)
            ? stats.alumni_by_department
                .map((entry) => ({
                    name: entry['student__department__name'] || 'Unassigned',
                    count: this.number(entry.count)
                }))
                .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
            : [];
        const maxDepartmentCount = Math.max(1, ...departments.map((department) => department.count));

        container.innerHTML = `
            <div class="reports-dashboard">
                <section class="reports-kpis" aria-label="Alumni summary">
                    ${this.metrics.map(([key, label, hint], index) => `
                        <article class="reports-kpi reports-kpi-${index % 4}">
                            <span class="reports-kpi-label">${Utils.escapeHtml(label)}</span>
                            <strong class="reports-kpi-value">${this.number(stats[key])}</strong>
                            <span class="reports-kpi-hint">${Utils.escapeHtml(hint)}</span>
                        </article>
                    `).join('')}
                </section>

                <section class="reports-panel">
                    <div class="reports-panel-heading">
                        <div>
                            <h2>Alumni by department</h2>
                            <p>Approved alumni grouped by their recorded department.</p>
                        </div>
                        <span class="reports-total">${departments.length} departments</span>
                    </div>
                    ${departments.length ? `
                        <div class="department-report-list">
                            ${departments.map((department) => {
                                const percent = Math.round((department.count / maxDepartmentCount) * 100);
                                return `
                                    <div class="department-report-row">
                                        <div class="department-report-label">
                                            <span>${Utils.escapeHtml(department.name)}</span>
                                            <strong>${department.count}</strong>
                                        </div>
                                        <div class="department-report-track" role="meter"
                                            aria-label="${Utils.escapeHtml(department.name)} alumni"
                                            aria-valuemin="0" aria-valuemax="${maxDepartmentCount}"
                                            aria-valuenow="${department.count}">
                                            <span style="width: ${percent}%"></span>
                                        </div>
                                    </div>
                                `;
                            }).join('')}
                        </div>
                    ` : '<div class="reports-empty">No approved alumni department data is available yet.</div>'}
                </section>
            </div>
        `;
    },

    number(value) {
        const parsed = Number(value);
        return Number.isFinite(parsed) ? parsed.toLocaleString() : '0';
    }
};
