const Dashboard = {
    chartInstances: {},
    currentRole: null,

    init() {
        if (!Auth.requireAuth()) return;
        this.currentRole = Auth.getRole();
        if (this.currentRole === 'alumni_admin') {
            window.location.replace('/alumni/dashboard/');
            return;
        }
        if (this.currentRole === 'alumni') {
            window.location.replace('/alumni/home/');
            return;
        }
        this.setPageHeader();
        this.loadDashboard();
    },

    setPageHeader() {
        const titles = {
            super_admin: 'Super Admin Dashboard',
            principal: 'Principal Dashboard',
            hod: 'HOD Dashboard',
            faculty: 'Faculty Dashboard',
            student: 'Student Dashboard',
            admin_staff: 'Admin Dashboard',
            accountant: 'Accountant Dashboard',
            hr_manager: 'HR Manager Dashboard'
        };
        document.getElementById('dashboard-title').textContent = titles[this.currentRole] || 'Dashboard';
        document.getElementById('dashboard-subtitle').textContent = `Welcome back, ${Api.getUser()?.first_name || 'User'}`;
    },

    async loadDashboard() {
        Utils.showLoading('stats-container');
        Utils.showLoading('charts-container');
        Utils.showLoading('lists-container');

        try {
            const endpoints = {
                platform_admin: '/reports/dashboard/platform-admin/',
                super_admin: '/reports/dashboard/super-admin/',
                principal: '/reports/dashboard/principal/',
                hod: '/reports/dashboard/hod/',
                faculty: '/reports/dashboard/faculty/',
                student: '/reports/dashboard/student/',
                admin_staff: '/reports/dashboard/admin/',
                accountant: '/reports/dashboard/accountant/',
                hr_manager: '/reports/dashboard/hr/'
            };

            console.log("Current Role:", this.currentRole);
            console.log("Available Endpoints:", endpoints);
            const endpoint = endpoints[this.currentRole];
            console.log("Selected Endpoint:", endpoint);

            if (!endpoint) {
                throw new Error(`No dashboard is configured for role "${this.currentRole || 'unknown'}".`);
            }

            const data = await Api.get(endpoint);
            console.log("Dashboard Data:", data);

            // Clear containers
            document.getElementById('stats-container').innerHTML = '';
            document.getElementById('charts-container').innerHTML = '';
            document.getElementById('lists-container').innerHTML = '';

            // Route to specific renderer
            switch (this.currentRole) {
                case 'platform_admin': this.renderPlatformAdmin(data); break;
                case 'super_admin': this.renderSuperAdmin(data); break;
                case 'principal': this.renderPrincipal(data); break;
                case 'hod': this.renderHod(data); break;
                case 'faculty': this.renderFaculty(data); break;
                case 'student': this.renderStudent(data); break;
                case 'admin_staff': this.renderAdmin(data); break;
                case 'accountant': this.renderAccountant(data); break;
                case 'hr_manager': this.renderHr(data); break;
            }
        } catch (error) {
            console.error('Dashboard load error:', error);
            console.error('Error details:', error.response || error.data || error.message);

            let errorMsg = 'Failed to load dashboard data.';
            if (error.data?.error) {
                errorMsg = error.data.error;
            } else if (error.data?.detail) {
                errorMsg = error.data.detail;
            } else if (error.message) {
                errorMsg = error.message;
            }

            // Don't show retry button for permission errors
            const isPermissionError = error.status === 403 || errorMsg.includes('Access denied') || errorMsg.includes('not found') || errorMsg.includes('profile');

            Utils.showError('stats-container', errorMsg, isPermissionError ? null : () => this.loadDashboard());

            // Safely clear other containers
            const chartsContainer = document.getElementById('charts-container');
            const listsContainer = document.getElementById('lists-container');
            if (chartsContainer) chartsContainer.innerHTML = '';
            if (listsContainer) listsContainer.innerHTML = '';
        }
    },

    // --- Helper Methods ---

    createStatCard(label, value, icon, colorClass, sub = '', url = null, clickable = false, id = null) {
        const idAttr = id ? `id="${id}"` : '';
        const clickableAttr = clickable ? 'data-clickable="true"' : '';
        const cardHtml = `
            <div class="stat-card ${colorClass}" ${idAttr} ${clickableAttr}>
                <div class="stat-card-content">
                    <span class="stat-card-label">${label}</span>
                    <span class="stat-card-value">${value}</span>
                    ${sub ? `<span class="stat-card-sub">${sub}</span>` : ''}
                </div>
                <div class="stat-card-icon bg-${colorClass}">
                    <i class="${icon}"></i>
                </div>
            </div>
        `;

        if (url) {
            return `<a class="stat-card-link" href="${url}" role="link">${cardHtml}</a>`;
        }
        return cardHtml;
    },

    createChartCard(id, title) {
        return `
            <div class="chart-card">
                <div class="chart-header">
                    <h3 class="chart-title">${title}</h3>
                </div>
                <div class="chart-canvas-container">
                    <canvas id="${id}"></canvas>
                </div>
            </div>
        `;
    },

    createListCard(id, title) {
        return `
            <div class="list-card">
                <div class="list-header">
                    <h3 class="list-title">${title}</h3>
                </div>
                <ul class="custom-list" id="${id}">
                    <li class="custom-list-item"><span class="text-secondary">Loading...</span></li>
                </ul>
            </div>
        `;
    },

    renderList(listId, items, mapFn) {
        const el = document.getElementById(listId);
        if (!el) return;
        if (!items || items.length === 0) {
            el.innerHTML = '<li class="custom-list-item text-secondary">No data found</li>';
            return;
        }
        el.innerHTML = items.map(mapFn).join('');
    },

    // --- Chart Creation Helpers ---

    buildDoughnutChart(canvasId, labels, data, colors) {
        if (this.chartInstances[canvasId]) this.chartInstances[canvasId].destroy();
        const ctx = document.getElementById(canvasId)?.getContext('2d');
        if (!ctx) return;

        const isMobile = window.innerWidth < 768;

        this.chartInstances[canvasId] = new Chart(ctx, {
            type: 'doughnut',
            data: { labels, datasets: [{ data, backgroundColor: colors, borderWidth: 0 }] },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            padding: isMobile ? 10 : 20,
                            usePointStyle: true,
                            font: {
                                size: isMobile ? 10 : 12
                            },
                            boxWidth: isMobile ? 10 : 12
                        }
                    },
                    tooltip: {
                        titleFont: { size: isMobile ? 12 : 14 },
                        bodyFont: { size: isMobile ? 11 : 13 },
                        padding: isMobile ? 8 : 12
                    }
                },
                cutout: '65%'
            }
        });
    },

    buildBarChart(canvasId, labels, data, label='Count', color='#2563EB') {
        const canvas = document.getElementById(canvasId);
        if (!canvas) {
            console.error(`Canvas not found: ${canvasId}`);
            return;
        }

        const ctx = canvas.getContext('2d');
        if (!ctx) {
            console.error(`Could not get 2d context for: ${canvasId}`);
            return;
        }

        if (this.chartInstances[canvasId]) {
            this.chartInstances[canvasId].destroy();
        }

        const isMobile = window.innerWidth < 768;
        const isTablet = window.innerWidth < 1024;
        const hasManyLabels = labels.length > 8;

        try {
            requestAnimationFrame(() => {
                this.chartInstances[canvasId] = new Chart(ctx, {
                    type: 'bar',
                    data: {
                        labels,
                        datasets: [{
                            label,
                            data,
                            backgroundColor: color,
                            borderRadius: 6,
                            borderSkipped: false
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {
                            legend: {
                                display: false
                            },
                            tooltip: {
                                enabled: true,
                                titleFont: { size: isMobile ? 12 : 14 },
                                bodyFont: { size: isMobile ? 11 : 13 },
                                padding: isMobile ? 8 : 12,
                                callbacks: {
                                    label: function(context) {
                                        return `${context.dataset.label || ''}: ${context.raw || 0}`;
                                    }
                                }
                            }
                        },
                        scales: {
                            x: {
                                grid: {
                                    display: false
                                },
                                ticks: {
                                    font: {
                                        size: isMobile ? 9 : (isTablet ? 10 : 11),
                                        family: "'Inter', sans-serif"
                                    },
                                    // Allow rotation to prevent overlapping
                                    maxRotation: isMobile ? 45 : (hasManyLabels ? 35 : 0),
                                    minRotation: isMobile ? 45 : (hasManyLabels ? 35 : 0),
                                    // Enable autoSkip to skip labels when there are too many
                                    autoSkip: true,
                                    autoSkipPadding: 15,
                                    // Truncate long labels
                                    callback: function(value, index, values) {
                                        const label = this.getLabelForValue(value);
                                        if (label.length > 15 && !isMobile) {
                                            return label.substring(0, 12) + '...';
                                        }
                                        if (label.length > 10 && isMobile) {
                                            return label.substring(0, 8) + '...';
                                        }
                                        return label;
                                    }
                                }
                            },
                            y: {
                                beginAtZero: true,
                                grid: {
                                    color: '#f0f0f0',
                                    drawBorder: false
                                },
                                ticks: {
                                    font: {
                                        size: isMobile ? 10 : 11,
                                        family: "'Inter', sans-serif"
                                    },
                                    padding: 8
                                }
                            }
                        }
                    }
                });
            });
        } catch (e) {
            console.error(`Chart creation error for ${canvasId}:`, e);
        }
    },

    buildLineChart(canvasId, labels, data, label = 'Trend', color = '#14B8A6') {
        if (this.chartInstances[canvasId]) this.chartInstances[canvasId].destroy();
        const ctx = document.getElementById(canvasId)?.getContext('2d');
        if (!ctx) return;

        const isMobile = window.innerWidth < 768;
        const isTablet = window.innerWidth < 1024;
        const hasManyLabels = labels.length > 8;

        this.chartInstances[canvasId] = new Chart(ctx, {
            type: 'line',
            data: {
                labels,
                datasets: [{
                    label,
                    data,
                    borderColor: color,
                    backgroundColor: color + '20',
                    fill: true,
                    tension: 0.4,
                    borderWidth: isMobile ? 1.5 : 2,
                    pointRadius: isMobile ? 2 : 4,
                    pointBackgroundColor: color
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true,
                        grid: { color: '#f0f0f0', drawBorder: false },
                        ticks: {
                            font: { size: isMobile ? 10 : 11, family: "'Inter', sans-serif" },
                            padding: 8
                        }
                    },
                    x: {
                        grid: { display: false },
                        ticks: {
                            font: { size: isMobile ? 9 : (isTablet ? 10 : 11), family: "'Inter', sans-serif" },
                            maxRotation: isMobile ? 45 : (hasManyLabels ? 35 : 0),
                            minRotation: isMobile ? 45 : (hasManyLabels ? 35 : 0),
                            autoSkip: true,
                            autoSkipPadding: 15,
                            callback: function(value, index, values) {
                                const label = this.getLabelForValue(value);
                                if (label.length > 12 && !isMobile) {
                                    return label.substring(0, 9) + '...';
                                }
                                if (label.length > 8 && isMobile) {
                                    return label.substring(0, 6) + '...';
                                }
                                return label;
                            }
                        }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        titleFont: { size: isMobile ? 12 : 14 },
                        bodyFont: { size: isMobile ? 11 : 13 },
                        padding: isMobile ? 8 : 12,
                        callbacks: {
                            label: function(context) {
                                return `${context.dataset.label || ''}: ${context.raw || 0}`;
                            }
                        }
                    }
                }
            }
        });
    },

    // ==========================================
    // ROLE-SPECIFIC DASHBOARD RENDERERS
    // ==========================================

    renderSuperAdmin(d) {
        // SECTION 1 - KPI Cards (20+ metrics)
        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard('Total Students', Utils.formatNumber(d.total_students || 0), 'fas fa-user-graduate', 'primary', '', '/students/')}
            ${this.createStatCard('Total Faculty', Utils.formatNumber(d.total_faculty || 0), 'fas fa-chalkboard-teacher', 'success', '', '/hr/employees/?user_role=faculty')}
            ${this.createStatCard('Total Revenue', Utils.formatCurrency(d.total_revenue || 0), 'fas fa-rupee-sign', 'info', '', '/fees/reports/')}
            ${this.createStatCard('Departments', d.total_departments || 0, 'fas fa-building', 'warning', '', '/departments/')}
            ${this.createStatCard('Programs', d.total_programs || 0, 'fas fa-book', 'secondary', '', '/programs/')}
            ${this.createStatCard('Admissions This Year', d.admissions_this_year || 0, 'fas fa-user-plus', 'danger', '', '/students/')}
            ${this.createStatCard('Active Academic Year', d.active_academic_year || 'N/A', 'fas fa-calendar', 'info')}
            ${this.createStatCard('Total Subjects', d.total_subjects || 0, 'fas fa-book-open', 'primary', '', '/subjects/')}
            ${this.createStatCard('Total Sections', d.total_sections || 0, 'fas fa-layer-group', 'success', '', '/sections/')}
            ${this.createStatCard("Today's Attendance %", Utils.formatPercentage(d.today_attendance_percentage || 0), 'fas fa-clipboard-check', d.today_attendance_percentage >= 75 ? 'success' : 'danger', '', '/attendance/summary/')}
            ${this.createStatCard("Today's Present", d.today_present_students || 0, 'fas fa-user-check', 'success')}
            ${this.createStatCard("Today's Absent", d.today_absent_students || 0, 'fas fa-user-times', 'danger')}
            ${this.createStatCard('Upcoming Exams', d.upcoming_exams || 0, 'fas fa-clipboard-list', 'warning', '', '/exams/')}
            ${this.createStatCard('Pending Leave Requests', d.pending_leave_requests || 0, 'fas fa-calendar-minus', 'danger', '', '/hr/leaves/')}
            ${this.createStatCard('Documents', d.pending_document_verifications || 0, 'fas fa-file-alt', 'warning', '', '/documents/')}
            ${this.createStatCard('Pending Fee Collections', d.pending_fee_collections || 0, 'fas fa-rupee-sign', 'danger', '', '/fees/collect/')}
            ${this.createStatCard('Total Notifications', d.total_notifications || 0, 'fas fa-bell', 'info', '', '/notifications/')}
            ${this.createStatCard('Active Sections', d.active_sections || 0, 'fas fa-layer-group', 'success', '', '/sections/')}
            ${this.createStatCard('Running Recruitments', d.running_recruitments || 0, 'fas fa-briefcase', 'primary', '', '/hr/recruitments/')}
            ${this.createStatCard('Payroll Processed This Month', d.payroll_processed_this_month || 0, 'fas fa-wallet', 'success', '', '/hr/payroll/')}
            ${this.createStatCard('Assignments Pending', d.assignments_pending || 0, 'fas fa-tasks', 'warning', '', '/assignments/')}
        `;

        // Build ALL chart HTML first, then set once (avoid innerHTML += which destroys canvases)
        const chartsHtml = `
            ${this.createChartCard('chart-students-faculty', 'Students vs Faculty Distribution')}
            ${this.createChartCard('chart-departments', 'Students by Department')}
            ${this.createChartCard('chart-programs', 'Students by Program')}
            ${this.createChartCard('chart-gender', 'Gender Distribution')}
            ${this.createChartCard('chart-category', 'Category Distribution')}
            ${this.createChartCard('chart-admission-type', 'Admission Type Distribution')}
            ${this.createChartCard('chart-admissions-trend', 'Admissions Trend (6 Months)')}
            ${this.createChartCard('chart-dept-attendance', 'Department Attendance Today')}
            ${this.createChartCard('chart-monthly-attendance', 'Monthly Attendance Trend')}
            ${this.createChartCard('chart-revenue-month', 'Revenue by Month')}
            ${this.createChartCard('chart-fee-status', 'Fee Collected vs Pending')}
            ${this.createChartCard('chart-outstanding-dept', 'Outstanding Fees by Department')}
            ${this.createChartCard('chart-academic-stats', 'Academic Statistics')}
            ${this.createChartCard('chart-pass-percentage', 'Pass Percentage')}
            ${this.createChartCard('chart-grade-distribution', 'Grade Distribution')}
            ${this.createChartCard('chart-emp-by-dept', 'Employees by Department')}
            ${this.createChartCard('chart-leave-status', 'Leave Status')}
        `;
        document.getElementById('charts-container').innerHTML = chartsHtml;

        // Now build all charts after DOM is ready
        this.buildDoughnutChart('chart-students-faculty', ['Students', 'Faculty'], [d.total_students || 0, d.total_faculty || 0], ['#2563EB', '#14B8A6']);

        const deptData = d.department_stats || [];
        this.buildBarChart(
            'chart-departments',
            deptData.map(x => x.department_name || x.department || 'Unknown'),
            deptData.map(x => x.student_count || x.students || 0),
            'Students',
            '#F59E0B'
        );

        const progData = d.students_by_program || [];
        this.buildBarChart('chart-programs',
            progData.map(x => x.program || 'Unknown'),
            progData.map(x => x.count || 0),
            'Students',
            '#2563EB'
        );

        const genderData = d.gender_distribution || [];
        this.buildDoughnutChart('chart-gender',
            genderData.map(x => x.gender || 'Unknown'),
            genderData.map(x => x.count || 0),
            ['#2563EB', '#EF4444', '#14B8A6']
        );

        const categoryData = d.category_distribution || [];
        this.buildDoughnutChart('chart-category',
            categoryData.map(x => x.category || 'Unknown'),
            categoryData.map(x => x.count || 0),
            ['#2563EB', '#14B8A6', '#F59E0B', '#EF4444', '#1D4ED8']
        );

        const admissionTypeData = d.admission_type_distribution || [];
        this.buildDoughnutChart('chart-admission-type',
            admissionTypeData.map(x => x.admission_type || 'Unknown'),
            admissionTypeData.map(x => x.count || 0),
            ['#2563EB', '#14B8A6', '#F59E0B', '#EF4444']
        );

        const admissionsTrend = d.admissions_trend || [];
        this.buildLineChart('chart-admissions-trend', ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'], admissionsTrend, 'Admissions', '#14B8A6');

        const deptAttendance = d.department_attendance || [];
        this.buildBarChart('chart-dept-attendance',
            deptAttendance.map(x => x.department || 'Unknown'),
            deptAttendance.map(x => x.percentage || 0),
            'Attendance %',
            '#2563EB'
        );

        const monthlyAttendance = d.monthly_attendance_trend || [];
        this.buildLineChart('chart-monthly-attendance', ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'], monthlyAttendance, 'Attendance %', '#14B8A6');

        const revenueByMonth = d.revenue_by_month || [];
        this.buildLineChart('chart-revenue-month', ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'], revenueByMonth, 'Revenue', '#2563EB');

        this.buildDoughnutChart('chart-fee-status', ['Collected', 'Pending'], [d.fee_collected || 0, d.fee_pending || 0], ['#14B8A6', '#EF4444']);

        const outstandingByDept = d.outstanding_by_department || [];
        this.buildBarChart('chart-outstanding-dept',
            outstandingByDept.map(x => x.department || 'Unknown'),
            outstandingByDept.map(x => x.outstanding || 0),
            'Outstanding',
            '#EF4444'
        );

        const academicStats = d.academic_stats || {};
        this.buildBarChart('chart-academic-stats',
            ['Departments', 'Programs', 'Subjects', 'Sections', 'Faculty Allocated'],
            [academicStats.departments || 0, academicStats.programs || 0, academicStats.subjects || 0, academicStats.sections || 0, academicStats.faculty_allocated || 0],
            'Count',
            '#2563EB'
        );

        const passPercentage = d.pass_percentage || 0;
        this.buildDoughnutChart('chart-pass-percentage', ['Pass', 'Fail'], [passPercentage, 100 - passPercentage], ['#14B8A6', '#EF4444']);

        const gradeDistribution = d.grade_distribution || [];
        this.buildBarChart('chart-grade-distribution',
            gradeDistribution.map(x => x.grade || 'Unknown'),
            gradeDistribution.map(x => x.count || 0),
            'Count',
            '#2563EB'
        );

        const empByDept = d.employees_by_department || [];
        this.buildBarChart('chart-emp-by-dept',
            empByDept.map(x => x.department || 'Unknown'),
            empByDept.map(x => x.count || 0),
            'Employees',
            '#2563EB'
        );

        const leaveStatus = d.leave_status || [];
        this.buildDoughnutChart('chart-leave-status',
            leaveStatus.map(x => x.status || 'Unknown'),
            leaveStatus.map(x => x.count || 0),
            ['#2563EB', '#14B8A6', '#F59E0B', '#EF4444']
        );

        // SECTION 9 - Notifications & Lists
        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-upcoming-exams', 'Upcoming Exams')}
            ${this.createListCard('list-attendance-defaulters', 'Attendance Defaulters')}
            ${this.createListCard('list-top-pending-students', 'Top Pending Students')}
            ${this.createListCard('list-recent-admissions', 'Recent Admissions')}
            ${this.createListCard('list-recent-payments', 'Recent Fee Payments')}
            ${this.createListCard('list-recent-employees', 'Recent Employees')}
            ${this.createListCard('list-recent-notifications', 'Recent Notifications')}
        `;

        this.renderList('list-upcoming-exams', d.upcoming_exams_list || [], e => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(e.subject || 'Subject')}</span>
                    <span class="custom-list-item-sub">${e.date || 'N/A'} | ${e.time || 'N/A'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.escapeHtml(e.department || '')}</div>
            </li>
        `);

        this.renderList('list-attendance-defaulters', d.attendance_defaulters || [], a => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(a.student || 'Student')}</span>
                    <span class="custom-list-item-sub">Year: ${a.year || 'N/A'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatPercentage(a.attendance_percentage || 0)}</div>
            </li>
        `);

        this.renderList('list-top-pending-students', d.top_pending_students || [], s => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(s.student || 'Student')}</span>
                    <span class="custom-list-item-sub">Status: ${s.status || 'Pending'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatCurrency(s.amount || 0)}</div>
            </li>
        `);

        this.renderList('list-recent-admissions', d.recent_admissions || [], a => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(a.user__first_name + ' ' + a.user__last_name || 'Student')}</span>
                    <span class="custom-list-item-sub">${a.program__name || 'N/A'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatDate(a.created_at)}</div>
            </li>
        `);

        this.renderList('list-recent-payments', d.recent_payments || [], p => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(p.student__user__first_name + ' ' + p.student__user__last_name || 'Student')}</span>
                    <span class="custom-list-item-sub">${Utils.formatDate(p.created_at)}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatCurrency(p.amount_paid || 0)}</div>
            </li>
        `);

        this.renderList('list-recent-employees', d.recent_employees || [], e => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(e.user__first_name + ' ' + e.user__last_name || 'Employee')}</span>
                    <span class="custom-list-item-sub">${e.department__name || 'N/A'} | ${e.designation__title || 'N/A'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatDate(e.created_at)}</div>
            </li>
        `);

        this.renderList('list-recent-notifications', d.recent_notifications || [], n => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(n.title || 'Notification')}</span>
                    <span class="custom-list-item-sub">${Utils.formatDate(n.created_at)}</span>
                </div>
            </li>
        `);

        // SECTION 10 - Quick Actions
        const quickActions = d.quick_actions || [];
        if (quickActions.length > 0) {
            const quickActionsHtml = `
                <div class="chart-card">
                    <div class="chart-header">
                        <h3 class="chart-title">Quick Actions</h3>
                    </div>
                    <div class="quick-actions-grid">
                        ${quickActions.map(action => `
                            <button class="btn btn-primary quick-action-btn" onclick="window.location.href='${action.url}'">
                                <i class="fas fa-arrow-right"></i>
                                ${action.label}
                            </button>
                        `).join('')}
                    </div>
                </div>
            `;
            document.getElementById('lists-container').innerHTML += quickActionsHtml;
        }
    },

    renderPrincipal(d) {
        const totalStudents = d.total_students || (d.department_stats || d.department_statistics || []).reduce((sum, dept) => sum + (dept.students || dept.student_count || dept.count || 0), 0);
        const approvalsCount = d.recent_approvals_count || (d.recent_approvals?.length || 0);
        const deptStats = d.department_stats || d.department_statistics || [];
        const totalFaculty = d.total_faculty || deptStats.reduce((sum, dept) => sum + (dept.faculty || dept.faculty_count || 0), 0);

        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard('Total Students', Utils.formatNumber(totalStudents), 'fas fa-user-graduate', 'primary', '', '/students/')}
            ${this.createStatCard('Total Faculty', Utils.formatNumber(totalFaculty), 'fas fa-chalkboard-teacher', 'success', '', '/hr/employees/?user_role=faculty')}
            ${this.createStatCard('Pass Percentage', Utils.formatPercentage(d.pass_percentage || d.result_stats?.pass_percentage || 0), 'fas fa-trophy', 'info', '', '/results/analysis/')}
            ${this.createStatCard('Distinctions', d.distinction_count || d.result_stats?.distinction_count || 0, 'fas fa-star', 'warning', '', '/results/analysis/')}
            ${this.createStatCard('Recent Approvals', approvalsCount, 'fas fa-check-double', 'secondary', '', '/enrollment/status/')}
        `;

        document.getElementById('charts-container').innerHTML = `
            ${this.createChartCard('chart-dept-students', 'Students by Department')}
            ${this.createChartCard('chart-result-stats', 'Result Analysis')}
        `;

        this.buildBarChart('chart-dept-students',
            deptStats.map(x => x.department || x.department_name || x.name || 'Unknown'),
            deptStats.map(x => x.students || x.student_count || x.count || 0),
            'Students',
            '#2563EB'
        );

        const passPct = d.pass_percentage || d.result_stats?.pass_percentage || 0;
        this.buildDoughnutChart('chart-result-stats', ['Pass', 'Fail'], [passPct, 100 - passPct], ['#14B8A6', '#EF4444']);

        // Lists
        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-faculty-perf', 'Top Faculty Performance')}
            ${this.createListCard('list-dept-approvals', 'Department Approvals')}
        `;

        this.renderList('list-faculty-perf', d.faculty_performance || d.top_faculty || [], f => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(f.name || f.faculty_name || 'Faculty')}</span>
                    <span class="custom-list-item-sub">${Utils.escapeHtml(f.department || f.dept_name || '')}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatPercentage(f.performance || f.rating || f.completion || 0)}</div>
            </li>
        `);

        const approvalsList = d.recent_approvals || d.pending_items || [];
        if (approvalsList.length === 0 && approvalsCount) {
            document.getElementById('list-dept-approvals').innerHTML = `
                <li class="custom-list-item">
                    <div class="custom-list-item-left">
                        <span class="custom-list-item-title">${approvalsCount} approvals recorded</span>
                        <span class="custom-list-item-sub">No details available</span>
                    </div>
                </li>
            `;
        } else {
            this.renderList('list-dept-approvals', approvalsList, a => `
                <li class="custom-list-item">
                    <div class="custom-list-item-left">
                        <span class="custom-list-item-title">${Utils.escapeHtml(a.type || a.item || 'Request')}</span>
                        <span class="custom-list-item-sub">${Utils.formatDateTime(a.date || a.created_at)}</span>
                    </div>
                    <div class="custom-list-item-right">${Utils.getStatusBadge(a.status || 'pending')}</div>
                </li>
            `);
        }
    },

    renderHod(d) {
        const departmentName = d.department?.short_name || d.department?.name || 'Department';
        const overview = d.overview || {};
        const attendance = d.attendance || {};
        const studentPerf = d.student_performance || {};
        const avgAttendance = attendance.avg_attendance || d.avg_attendance || d.attendance_summary?.avg_percentage || d.attendance_percentage || 0;
        const avgSgpa = studentPerf.avg_sgpa || d.avg_sgpa || '0.00';
        const defaultersCount = attendance.defaulters_count || d.defaulters_count || d.attendance_summary?.defaulters_count || 0;
        const pendingTasks = d.pending_tasks || d.tasks || {};

        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard('Department Students', Utils.formatNumber(overview.students_count || d.department_students_count || d.students_count || 0), 'fas fa-user-graduate', 'primary', '', '/students/')}
            ${this.createStatCard('Department Faculty', Utils.formatNumber(overview.faculty_count || d.department_faculty_count || d.faculty_count || 0), 'fas fa-chalkboard-teacher', 'success', '', '/hr/employees/?user_role=faculty')}
            ${this.createStatCard('Years', Utils.formatNumber(overview.years_count || 0), 'fas fa-layer-group', 'info', departmentName, '/academic/course-years/')}
            ${this.createStatCard('Sections', Utils.formatNumber(overview.sections_count || 0), 'fas fa-object-group', 'warning', departmentName, '/academic/sections/')}
            ${this.createStatCard('Subjects', Utils.formatNumber(overview.subjects_count || d.subjects_count || 0), 'fas fa-book-open', 'secondary', departmentName, '/subjects/')}
            ${this.createStatCard('Avg Attendance', Utils.formatPercentage(avgAttendance), 'fas fa-clipboard-check', avgAttendance >= 75 ? 'success' : 'danger', '', '/attendance/summary/')}
            ${this.createStatCard('Average Percentage', avgSgpa.toString(), 'fas fa-chart-line', 'info', '', '/results/analysis/')}
            ${this.createStatCard('Defaulters', defaultersCount, 'fas fa-exclamation-triangle', 'danger', '', '/attendance/defaulters/')}
        `;

        document.getElementById('charts-container').innerHTML = `
            ${this.createChartCard('chart-faculty-workload', 'Faculty Workload (Hours/Week)')}
            ${this.createChartCard('chart-hod-attendance', 'Attendance Overview')}
        `;

        const workload = d.faculty_workload || d.faculty_load || [];
        this.buildBarChart('chart-faculty-workload',
            workload.map(f => Utils.escapeHtml(f.faculty_name || f.name || 'Unknown')),
            workload.map(f => f.hours_per_week || f.load || f.hours || 0),
            'Hours',
            '#F59E0B'
        );

        // Use actual attendance records for the chart if available
        const presentRecords = attendance.present_records || 0;
        const totalRecords = attendance.total_records || 0;
        const absentRecords = totalRecords - presentRecords;
        this.buildDoughnutChart('chart-hod-attendance', ['Present', 'Absent'], [presentRecords, absentRecords], ['#14B8A6', '#EF4444']);

        // Lists
        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-hod-pending', 'Pending Tasks')}
            ${this.createListCard('list-hod-classes', "Today's Classes")}
        `;

        const tasks = d.pending_tasks || d.tasks || {};
        const taskItems = [
            { title: 'Pending Attendances', sub: 'To be marked', val: tasks.pending_attendances || 0 },
            { title: 'Pending Marks Entry', sub: 'Awaiting faculty', val: tasks.pending_marks || tasks.marks_entry || 0 },
            { title: 'Pending Leaves', sub: 'Awaiting approval', val: tasks.pending_leaves || tasks.leaves || 0 },
        ];

        this.renderList('list-hod-pending', taskItems, t => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${t.title}</span>
                    <span class="custom-list-item-sub">${t.sub}</span>
                </div>
                <div class="custom-list-item-right"><strong>${t.val}</strong></div>
            </li>
        `);

        this.renderList('list-hod-classes', d.today_classes || d.classes_today || [], c => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(c.subject_name || c.subject || 'Subject')}</span>
                    <span class="custom-list-item-sub">${c.time_slot || c.time || ''} | ${c.section || ''} | ${c.room || 'TBD'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge(c.status || 'scheduled')}</div>
            </li>
        `);
    },

    renderFaculty(d) {
        // Determine attendance status display
        let attendanceStatus = 'Not Marked';
        let attendanceColorClass = 'warning';
        let attendanceIcon = 'fas fa-clock';
        if (d.today_attendance_marked) {
            switch(d.today_attendance_status) {
                case 'present':
                    attendanceStatus = 'Present';
                    attendanceColorClass = 'success';
                    attendanceIcon = 'fas fa-user-check';
                    break;
                case 'absent':
                    attendanceStatus = 'Absent';
                    attendanceColorClass = 'danger';
                    attendanceIcon = 'fas fa-user-times';
                    break;
                case 'half_day':
                    attendanceStatus = 'Half Day';
                    attendanceColorClass = 'warning';
                    attendanceIcon = 'fas fa-user-clock';
                    break;
                case 'on_leave':
                    attendanceStatus = 'On Leave';
                    attendanceColorClass = 'info';
                    attendanceIcon = 'fas fa-calendar-minus';
                    break;
            }
        }

        // Store faculty data for attendance modal
        this.currentFacultyData = d;

        document.getElementById('stats-container').innerHTML = `
            <a class="stat-card-link" href="/attendance/faculty/daily/" role="link">
                <div id="faculty-attendance-card" class="stat-card ${attendanceColorClass}">
                    <div class="stat-card-content">
                        <span class="stat-card-label">Today's Attendance</span>
                        <span class="stat-card-value">${attendanceStatus}</span>
                        ${d.today_attendance_time_in ? `<span class="stat-card-sub">In: ${d.today_attendance_time_in}</span>` : ''}
                    </div>
                    <div class="stat-card-icon bg-${attendanceColorClass}">
                        <i class="${attendanceIcon}"></i>
                    </div>
                </div>
            </a>
            ${this.createStatCard('Allocated Subjects', d.allocated_subjects || d.total_subjects || d.subject_count || 0, 'fas fa-book', 'primary', '', '/faculty-allocations/')}
            ${this.createStatCard('Department', d.department || 'N/A', 'fas fa-building', 'success')}
            ${this.createStatCard('Pending Attendance', d.pending_attendance || 0, 'fas fa-clock', 'warning', '', '/attendance/mark/')}
            ${this.createStatCard('Pending Assignments Check', d.pending_assignments_to_check || 0, 'fas fa-tasks', 'danger', '', '/assignments/')}
            ${this.createStatCard('Pending Marks Entry', d.pending_marks_entry || 0, 'fas fa-edit', 'info', '', '/exams/edit-marks/')}
            ${this.createStatCard('Edit Marks', 'Manage', 'fas fa-pen-to-square', 'success', '', '/exams/edit-marks/')}
            ${this.createStatCard('Display Marks', 'View', 'fas fa-table-list', 'primary', '', '/exams/view-marks/')}
            ${this.createStatCard('Pending Leaves', d.pending_leaves || 0, 'fas fa-calendar-minus', 'secondary', '', '/hr/leaves/')}
        `;

        // Faculty dash is more list-heavy
        document.getElementById('charts-container').innerHTML = '';

        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-faculty-info', 'Faculty Information')}
            ${this.createListCard('list-pending-tasks', 'Pending Tasks Summary')}
        `;

        // Faculty info
        const facultyInfo = [
            { title: 'Name', sub: d.faculty_name || 'N/A' },
            { title: 'Department', sub: d.department || 'N/A' },
            { title: 'Faculty ID', sub: d.faculty_id || 'N/A' },
        ];

        this.renderList('list-faculty-info', facultyInfo, info => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(info.title)}</span>
                    <span class="custom-list-item-sub">${Utils.escapeHtml(info.sub)}</span>
                </div>
            </li>
        `);

        // Pending tasks
        const taskItems = [
            { title: 'Pending Attendance Marking', val: d.pending_attendance || 0 },
            { title: 'Pending Assignment Reviews', val: d.pending_assignments_to_check || 0 },
            { title: 'Pending Marks Entry', val: d.pending_marks_entry || 0 },
            { title: 'Pending Leave Approvals', val: d.pending_leaves || 0 },
        ];

        this.renderList('list-pending-tasks', taskItems, t => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(t.title)}</span>
                </div>
                <div class="custom-list-item-right"><strong>${t.val}</strong></div>
            </li>
        `);
    },

    renderStudent(d) {
        const attPct = d.attendance_percentage || d.attendance?.overall || d.attendance_summary?.overall || 0;
        const attGood = attPct >= 75;

        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard('Overall Attendance', Utils.formatPercentage(attPct), 'fas fa-clipboard-check', attGood ? 'success' : 'danger', '', '/attendance/summary/')}
            ${this.createStatCard('Current Year', d.current_year || d.current_year_name || d.current_year_info?.name || 'N/A', 'fas fa-layer-group', 'primary', '', '/timetable/view/')}
            ${this.createStatCard('Fee Due', Utils.formatCurrency(d.fee_due ?? d.fee_status?.total_due ?? d.fees?.due ?? 0), 'fas fa-rupee-sign', (d.fee_due ?? d.fee_status?.total_due ?? d.fees?.due ?? 0) > 0 ? 'danger' : 'success', '', '/fees/summary/')}
            ${this.createStatCard('Pending Assignments', d.pending_assignments || d.assignments_pending || 0, 'fas fa-tasks', 'warning', '', '/assignments/')}
            ${this.createStatCard('Pending Leaves', d.pending_leave_count || 0, 'fas fa-calendar-minus', d.pending_leave_count > 0 ? 'warning' : 'success', '', '/leaves/')}
        `;

        document.getElementById('charts-container').innerHTML = `
            ${this.createChartCard('chart-stud-attendance', 'Subject-wise Attendance')}
            ${this.createChartCard('chart-stud-fee', 'Fee Status')}
        `;

        const subAtt = d.subject_wise_attendance || d.attendance?.subject_wise || d.attendance_percentage?.subject_wise || [];
        this.buildBarChart('chart-stud-attendance',
            subAtt.map(s => Utils.escapeHtml(s.subject_name || s.subject || 'Subject')),
            subAtt.map(s => s.percentage || s.attendance || s.percent || 0),
            'Percentage',
            attGood ? '#2563EB' : '#EF4444'
        );

        const feePaid = d.fee_paid || d.fee_status?.total_paid || d.fees?.paid || 0;
        const feeDue = d.fee_due ?? d.fee_status?.total_due ?? d.fees?.due ?? 0;
        this.buildDoughnutChart('chart-stud-fee', ['Paid', 'Due'], [feePaid, feeDue], ['#14B8A6', '#EF4444']);

        // Lists
        document.getElementById('lists-container').innerHTML = `
            <div style="grid-column: 1 / -1;">
                ${this.createListCard('list-student-info', 'Student Information')}
            </div>
            ${this.createListCard('list-upcoming-exams', 'Upcoming Exams')}
            ${this.createListCard('list-assign-deadlines', 'Assignment Deadlines')}
            ${this.createListCard('list-recent-leaves', 'Recent Leave Applications')}
            <div style="grid-column: 1 / -1; text-align: center; margin-top: 8px;">
                <button class="btn btn-primary" onclick="window.location.href='/leaves/'">
                    <i class="fas fa-plus"></i> Apply Leave
                </button>
            </div>
        `;

        // Student info card
        const info = d.student_info || {};
        const studentInfoItems = [
            { title: 'Name', sub: info.name || 'N/A' },
            { title: 'Student ID', sub: info.student_id || 'N/A' },
            { title: 'Roll Number', sub: info.roll_number || 'N/A' },
            { title: 'Program', sub: info.program || 'N/A' },
            { title: 'Year', sub: info.year || 'N/A' },
            { title: 'Section', sub: info.section || 'N/A' },
        ];

        this.renderList('list-student-info', studentInfoItems, i => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(i.title)}</span>
                    <span class="custom-list-item-sub">${Utils.escapeHtml(i.sub)}</span>
                </div>
            </li>
        `);

        this.renderList('list-upcoming-exams', d.upcoming_exams || d.exams || [], e => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(e.subject_name || e.subject || e.exam_type || 'Exam')}</span>
                    <span class="custom-list-item-sub">${Utils.formatDate(e.date || e.exam_date)} | ${e.time || e.start_time || ''}</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge(e.status || 'scheduled')}</div>
            </li>
        `);

        this.renderList('list-assign-deadlines', d.assignment_deadlines || d.assignments || [], a => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(a.title || a.assignment || 'Assignment')}</span>
                    <span class="custom-list-item-sub">Due: ${Utils.formatDateTime(a.due_date || a.deadline)}</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge(a.status || 'pending')}</div>
            </li>
        `);

        this.renderList('list-recent-leaves', d.recent_leaves || [], l => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(l.leave_type)}</span>
                    <span class="custom-list-item-sub">${Utils.formatDate(l.from_date)} - ${Utils.formatDate(l.to_date)} (${l.total_days} day(s))</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge(l.status)}</div>
            </li>
        `);
    },

    renderAdmin(d) {
        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard('New Admissions (Month)', d.new_admissions_this_month || d.new_admissions || 0, 'fas fa-user-plus', 'primary', '', '/students/')}
            ${this.createStatCard('Total Students', Utils.formatNumber(d.total_students || 0), 'fas fa-user-graduate', 'success', '', '/students/')}
            ${this.createStatCard('Pending Verifications', d.pending_verifications || 0, 'fas fa-file-alt', 'warning', '', '/documents/')}
            ${this.createStatCard('Total Programs', d.total_programs || d.program_count || 0, 'fas fa-book', 'info', '', '/programs/')}
        `;

        document.getElementById('charts-container').innerHTML = `
            ${this.createChartCard('chart-enrollment-prog', 'Enrollment by Program')}
            ${this.createChartCard('chart-admissions-trend', 'Admissions Trend')}
        `;

        const progStats = d.enrollment_by_program || d.enrollment_stats?.by_program || [];
        this.buildBarChart('chart-enrollment-prog',
            progStats.map(p => Utils.escapeHtml(p.program_name || p.program || p.name || 'Unknown')),
            progStats.map(p => p.count || p.students || 0),
            'Students',
            '#1D4ED8'
        );

        const admTrend = d.admissions_trend || d.admission_trend || [20, 35, 45, 50, 60, 75];
        this.buildLineChart('chart-admissions-trend', ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'], admTrend, 'Admissions', '#14B8A6');

        // Lists
        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-setup-status', 'Academic Setup Status')}
            ${this.createListCard('list-recent-admissions', 'Recent Admissions')}
        `;

        const setup = d.academic_setup_status || d.setup_status || {};
        const setupItems = [
            { title: 'Academic Years', val: setup.academic_years || setup.academic_years_count || 0, url: '/academic-years/' },
            { title: 'Departments', val: setup.departments || setup.departments_count || 0, url: '/departments/' },
            { title: 'Programs', val: setup.programs || setup.programs_count || 0, url: '/programs/' },
            { title: 'Years', val: setup.years || setup.years_count || 0, url: '/academic/course-years/' },
            { title: 'Sections', val: setup.sections || setup.sections_count || 0, url: '/sections/' },
            { title: 'Subjects', val: setup.subjects || setup.subjects_count || 0, url: '/subjects/' },
        ];

        this.renderList('list-setup-status', setupItems, s => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title"><a href="${s.url || '#'}">${Utils.escapeHtml(s.title)}</a></span>
                </div>
                <div class="custom-list-item-right"><strong>${s.val}</strong></div>
            </li>
        `);

        this.renderList('list-recent-admissions', d.recent_admissions || [], r => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(r.student_name || r.name || 'Student')}</span>
                    <span class="custom-list-item-sub">${r.program || r.program_name || ''} | ${Utils.formatDate(r.admission_date || r.date)}</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge(r.status || 'admitted')}</div>
            </li>
        `);
    },

    renderAccountant(d) {
        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard("Today's Collection", Utils.formatCurrency(d.today_collection || d.collection_today || 0), 'fas fa-cash-register', 'success', '', '/fees/collect/')}
            ${this.createStatCard('Monthly Collection', Utils.formatCurrency(d.monthly_collection || d.collection_month || 0), 'fas fa-calendar-alt', 'primary', '', '/fees/summary/')}
            ${this.createStatCard('Outstanding Fees', Utils.formatCurrency(d.outstanding_fees || d.fees_outstanding || 0), 'fas fa-exclamation-circle', 'danger', '', '/fees/collect/')}
            ${this.createStatCard('Pending Refunds', d.pending_refunds || d.refunds_pending || 0, 'fas fa-undo', 'warning', '', '/fees/refunds/')}
        `;

        document.getElementById('charts-container').innerHTML = `
            ${this.createChartCard('chart-revenue-monthly', 'Revenue Trend (Last 6 Months)')}
            ${this.createChartCard('chart-fee-overview', 'Paid vs Outstanding')}
        `;

        const revTrend = d.revenue_by_month || d.monthly_revenue || [120000, 150000, 110000, 180000, 200000, d.monthly_collection || 0];
        this.buildLineChart('chart-revenue-monthly', ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'], revTrend, 'Revenue', '#2563EB');

        const paid = d.monthly_collection || d.collected || 0;
        const out = d.outstanding_fees || d.outstanding || 0;
        this.buildDoughnutChart('chart-fee-overview', ['Collected', 'Outstanding'], [paid, out], ['#14B8A6', '#EF4444']);

        // Lists
        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-recent-payments', 'Recent Payments')}
            ${this.createListCard('list-pending-refunds', 'Pending Refunds')}
        `;

        this.renderList('list-recent-payments', d.recent_payments || [], p => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(p.student_name || p.name || 'Student')}</span>
                    <span class="custom-list-item-sub">${Utils.formatDateTime(p.payment_date || p.date)} | ${p.mode || p.payment_mode || 'Online'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatCurrency(p.amount || p.amount_paid || 0)}</div>
            </li>
        `);

        this.renderList('list-pending-refunds', d.pending_refunds_list || [], r => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(r.student_name || r.name || 'Student')}</span>
                    <span class="custom-list-item-sub">${r.reason || r.reason_for_refund || 'Refund request'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.formatCurrency(r.amount || r.refund_amount || 0)}</div>
            </li>
        `);
    },

    renderHr(d) {
        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard('Total Employees', d.total_employees || d.employee_count || 0, 'fas fa-id-badge', 'primary', '', '/hr/employees/')}
            ${this.createStatCard('Open Positions', d.active_recruitments || d.open_positions || d.recruitments || 0, 'fas fa-briefcase', 'info', '', '/hr/recruitments/')}
            ${this.createStatCard('This Month Payroll', Utils.formatCurrency(d.this_month_payroll || d.payroll_month || 0), 'fas fa-wallet', 'success', '', '/hr/payroll/')}
        `;

        document.getElementById('charts-container').innerHTML = `
            ${this.createChartCard('chart-emp-dept', 'Employees by Department')}
            ${this.createChartCard('chart-emp-desig', 'Employees by Designation')}
        `;

        const empDept = d.employees_by_department || d.department_wise || [];
        this.buildBarChart('chart-emp-dept',
            empDept.map(e => Utils.escapeHtml(e.department_name || e.department || e.name || 'Unknown')),
            empDept.map(e => e.count || e.employees || 0),
            'Employees',
            '#2563EB'
        );

        const empDesig = d.employees_by_designation || d.designation_wise || [];
        this.buildDoughnutChart('chart-emp-desig',
            empDesig.map(e => Utils.escapeHtml(e.designation_name || e.designation || e.name || 'Unknown')),
            empDesig.map(e => e.count || e.employees || 0),
            ['#2563EB', '#14B8A6', '#F59E0B', '#EF4444', '#1D4ED8', '#06B6D4']
        );

        // Lists
        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-pending-leaves', 'Pending Leave Requests')}
            ${this.createListCard('list-recent-joins', 'Recent Joinings')}
        `;

        this.renderList('list-pending-leaves', d.pending_leave_requests || d.pending_leaves_list || [], l => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(l.employee_name || l.name || 'Employee')}</span>
                    <span class="custom-list-item-sub">${l.leave_type || l.type || ''} | ${Utils.formatDate(l.from_date || l.start_date)} - ${Utils.formatDate(l.to_date || l.end_date)}</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge(l.status || 'pending')}</div>
            </li>
        `);

        this.renderList('list-recent-joins', d.recent_joinings || d.new_joins || [], j => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(j.employee_name || j.name || 'New Employee')}</span>
                    <span class="custom-list-item-sub">${j.designation || j.designation_name || ''} | ${Utils.formatDate(j.joining_date || j.date_of_joining)}</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge('active')}</div>
            </li>
        `);
    },

    renderPlatformAdmin(d) {
        document.getElementById('stats-container').innerHTML = `
            ${this.createStatCard('Total Institutions', d.total_institutions || 0, 'fas fa-university', 'primary', '', '/institutions/')}
            ${this.createStatCard('Total Users', Utils.formatNumber(d.total_users || 0), 'fas fa-users', 'info', '', '/users/')}
            ${this.createStatCard('Total Students', Utils.formatNumber(d.total_students || 0), 'fas fa-user-graduate', 'success', '', '/students/')}
            ${this.createStatCard('Total Faculty', Utils.formatNumber(d.total_faculty || 0), 'fas fa-chalkboard-teacher', 'warning', '', '/hr/employees/?user_role=faculty')}
        `;
        document.getElementById('charts-container').innerHTML = '';
        document.getElementById('lists-container').innerHTML = `
            ${this.createListCard('list-institutions', 'Institutions')}
        `;
        this.renderList('list-institutions', d.institutions || [], inst => `
            <li class="custom-list-item">
                <div class="custom-list-item-left">
                    <span class="custom-list-item-title">${Utils.escapeHtml(inst.name)}</span>
                    <span class="custom-list-item-sub">${Utils.escapeHtml(inst.short_name)} | ${inst.email || 'N/A'}</span>
                </div>
                <div class="custom-list-item-right">${Utils.getStatusBadge(inst.is_active ? 'active' : 'inactive')}</div>
            </li>
        `);
    },

    openAttendanceModal() {
        const d = this.currentFacultyData || {};
        const modal = document.createElement('div');
        modal.className = 'modal-overlay';
        modal.id = 'attendanceModal';
        modal.innerHTML = `
            <div class="modal-content" style="max-width: 500px;">
                <div class="modal-header">
                    <h2>Mark Today's Attendance</h2>
                    <button class="modal-close" onclick="document.getElementById('attendanceModal').remove()">&times;</button>
                </div>
                <div class="modal-body">
                    <form id="attendanceForm">
                        <div class="form-group">
                            <label>Status *</label>
                            <div style="display: flex; gap: 20px; margin-top: 8px;">
                                <label style="display: flex; align-items: center; gap: 8px;">
                                    <input type="radio" name="status" value="present" ${d.today_attendance_status === 'present' || !d.today_attendance_marked ? 'checked' : ''} required>
                                    <span>Present</span>
                                </label>
                                <label style="display: flex; align-items: center; gap: 8px;">
                                    <input type="radio" name="status" value="absent" ${d.today_attendance_status === 'absent' ? 'checked' : ''}>
                                    <span>Absent</span>
                                </label>
                                <label style="display: flex; align-items: center; gap: 8px;">
                                    <input type="radio" name="status" value="half_day" ${d.today_attendance_status === 'half_day' ? 'checked' : ''}>
                                    <span>Half Day</span>
                                </label>
                                <label style="display: flex; align-items: center; gap: 8px;">
                                    <input type="radio" name="status" value="on_leave" ${d.today_attendance_status === 'on_leave' ? 'checked' : ''}>
                                    <span>On Leave</span>
                                </label>
                            </div>
                        </div>
                        <div class="form-group" style="display: flex; gap: 16px; margin-top: 16px;">
                            <div style="flex: 1;">
                                <label>Time In</label>
                                <input type="time" name="time_in" class="form-control" value="${d.today_attendance_time_in || ''}">
                            </div>
                            <div style="flex: 1;">
                                <label>Time Out</label>
                                <input type="time" name="time_out" class="form-control" value="${d.today_attendance_time_out || ''}">
                            </div>
                        </div>
                        <div class="form-group" style="margin-top: 16px;">
                            <label>Remarks</label>
                            <textarea name="remarks" class="form-control" rows="3" placeholder="Optional remarks..."></textarea>
                        </div>
                        <div style="display: flex; gap: 12px; margin-top: 24px; justify-content: flex-end;">
                            <button type="button" class="btn btn-secondary" onclick="document.getElementById('attendanceModal').remove()">Cancel</button>
                            <button type="submit" class="btn btn-primary" id="submitAttendance">Submit</button>
                        </div>
                    </form>
                </div>
            </div>
        `;

        document.body.appendChild(modal);

        document.getElementById('attendanceForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = document.getElementById('submitAttendance');
            const originalText = btn.textContent;
            btn.textContent = 'Submitting...';
            btn.disabled = true;

            try {
                const formData = new FormData(e.target);
                const data = {
                    status: formData.get('status'),
                    time_in: formData.get('time_in') || null,
                    time_out: formData.get('time_out') || null,
                    remarks: formData.get('remarks') || ''
                };

                await Api.post('/attendance/faculty/daily-mark/', data);
                Utils.showToast('Attendance marked successfully', 'success');
                document.getElementById('attendanceModal').remove();
                this.loadDashboard(); // Reload dashboard to show updated status
            } catch (error) {
                Utils.showToast(error.data?.detail || 'Failed to mark attendance', 'danger');
                btn.textContent = originalText;
                btn.disabled = false;
            }
        });
    }
};
