const AuditLogs = {
    state: {
        logs: [],
        currentPage: 1,
        totalPages: 1,
        filters: {
            user: '',
            action: '',
            module: '',
            date_from: '',
            date_to: ''
        }
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Access check - only super_admin can view audit logs
        const role = Auth.getRole();
        if (role !== 'super_admin') {
            this.showAccessDenied();
            return;
        }

        this.bindEvents();
        this.loadAuditLogs();
    },

    bindEvents() {
        document.getElementById('applyFiltersBtn').addEventListener('click', () => this.applyFilters());
        document.getElementById('userFilter').addEventListener('keyup', (e) => {
            if (e.key === 'Enter') this.applyFilters();
        });
    },

    showAccessDenied() {
        document.getElementById('auditLogsContent').style.display = 'none';
        document.getElementById('accessDenied').style.display = 'block';
    },

    async loadAuditLogs(page = 1) {
        const timeline = document.getElementById('auditTimeline');
        timeline.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>Loading audit logs...</p></div>';

        try {
            const params = { page, ordering: '-timestamp' };

            // Apply filters
            if (this.state.filters.user) params.user = this.state.filters.user;
            if (this.state.filters.action) params.action = this.state.filters.action;
            if (this.state.filters.module) params.module = this.state.filters.module;
            if (this.state.filters.date_from) params.start_date = this.state.filters.date_from;
            if (this.state.filters.date_to) params.end_date = this.state.filters.date_to;

            const response = await Api.get('/audit/audit-logs/', params);
            this.state.logs = response.results || response;

            // Handle both paginated and non-paginated responses
            if (response.count !== undefined) {
                this.state.totalPages = Math.ceil(response.count / (response.results?.length || 10));
            } else {
                this.state.totalPages = 1;
            }

            this.state.currentPage = page;
            this.renderAuditLogs();
            this.renderPagination();
        } catch (error) {
            console.error('Failed to load audit logs:', error);
            timeline.innerHTML = `
                <div class="error-container">
                    <div class="error-icon">⚠️</div>
                    <p class="error-message">Failed to load audit logs</p>
                    <button class="btn btn-primary" onclick="AuditLogs.loadAuditLogs()">Retry</button>
                </div>
            `;
        }
    },

    renderAuditLogs() {
        const timeline = document.getElementById('auditTimeline');

        if (!this.state.logs || this.state.logs.length === 0) {
            timeline.innerHTML = `
                <div class="empty-state">
                    <div class="empty-state-icon"><i class="fas fa-clipboard-list"></i></div>
                    <div class="empty-state-text">No audit logs found</div>
                </div>
            `;
            return;
        }

        timeline.innerHTML = this.state.logs.map(log => {
            const actionClass = log.action?.toLowerCase() || '';
            return `
                <div class="audit-item ${actionClass}">
                    <div class="audit-header">
                        <div class="audit-user">
                            <i class="fas fa-user-circle"></i>
                            ${Utils.escapeHtml(log.user_name || 'System')}
                        </div>
                        <span class="audit-action ${actionClass}">${Utils.escapeHtml(log.action || 'ACTION')}</span>
                    </div>
                    <div class="audit-desc">${Utils.escapeHtml(log.description || '')}</div>
                    <div class="audit-footer">
                        <span><i class="fas fa-cube"></i> ${this.formatModule(log.module)}</span>
                        <span><i class="fas fa-globe"></i> ${Utils.escapeHtml(log.ip_address || 'N/A')}</span>
                        <span><i class="fas fa-clock"></i> ${log.timestamp ? Utils.formatDateTime(log.timestamp) : 'N/A'}</span>
                    </div>
                </div>
            `;
        }).join('');
    },

    formatModule(module) {
        const modules = {
            'academic': 'Academic',
            'student': 'Student',
            'timetable': 'Timetable',
            'attendance': 'Attendance',
            'exam': 'Examination',
            'result': 'Result',
            'fee': 'Fee Management',
            'hr': 'HR & Payroll',
            'payroll': 'Payroll',
            'user': 'User Management',
            'system': 'System'
        };
        return modules[module] || (module ? module.charAt(0).toUpperCase() + module.slice(1) : 'Unknown');
    },

    renderPagination() {
        if (this.state.totalPages <= 1) {
            document.getElementById('pagination').innerHTML = '';
            return;
        }
        Utils.renderPagination('pagination', this.state.currentPage, this.state.totalPages, 'AuditLogs.loadAuditLogs');
    },

    applyFilters() {
        this.state.filters = {
            user: document.getElementById('userFilter').value.trim(),
            action: document.getElementById('actionFilter').value,
            module: document.getElementById('moduleFilter').value,
            date_from: document.getElementById('dateFromFilter').value,
            date_to: document.getElementById('dateToFilter').value
        };
        this.loadAuditLogs(1);
    }
};
