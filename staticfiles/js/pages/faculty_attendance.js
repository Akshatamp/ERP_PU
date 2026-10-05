const FacultyAttendance = {
    state: {
        academicYearFilter: '',
        departmentFilter: '',
        academicYears: [],
        departments: [],
        faculty: [],
        page: 1,
        pageSize: 50,
        scienceDepartmentId: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        this.bindEvents();
        this.loadFilters();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('academicYearFilter')?.addEventListener('change', (e) => {
            this.state.academicYearFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('departmentFilter')?.addEventListener('change', (e) => {
            this.state.departmentFilter = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('applyBtn')?.addEventListener('click', () => {
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('resetBtn')?.addEventListener('click', () => {
            this.reset();
        });

        document.getElementById('exportBtn')?.addEventListener('click', () => {
            this.exportToCSV();
        });

        document.getElementById('printBtn')?.addEventListener('click', () => {
            this.printFacultyAttendance();
        });

        document.getElementById('docBtn')?.addEventListener('click', () => {
            this.downloadDoc();
        });
    },

    async loadFilters() {
        try {
            const [yearsRes, deptsRes] = await Promise.all([
                Api.get('/academic/academic-years/'),
                Api.get('/academic/departments/')
            ]);

            this.state.academicYears = yearsRes.results || yearsRes;
            this.state.departments = deptsRes.results || deptsRes;

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
                this.state.departmentFilter = scienceDept.id;
            }

            const yearSelect = document.getElementById('academicYearFilter');
            if (yearSelect) {
                yearSelect.innerHTML = '<option value="">Academic Year</option>';
                this.state.academicYears.forEach(y => {
                    const opt = document.createElement('option');
                    opt.value = y.id;
                    opt.textContent = Utils.escapeHtml(y.year);
                    if (y.is_current) opt.selected = true;
                    yearSelect.appendChild(opt);
                });
                const current = this.state.academicYears.find(y => y.is_current);
                if (current) this.state.academicYearFilter = current.id;
            }

            const deptSelect = document.getElementById('departmentFilter');
            if (deptSelect) {
                deptSelect.innerHTML = '<option value="">All Departments</option>';
                this.state.departments.forEach(d => {
                    const opt = document.createElement('option');
                    opt.value = d.id;
                    opt.textContent = Utils.escapeHtml(d.name);
                    deptSelect.appendChild(opt);
                });

                // Set Science as default
                if (scienceDept) {
                    deptSelect.value = scienceDept.id;
                }
            }
        } catch (error) {
            console.error('Failed to load filters:', error);
        }
    },

    reset() {
        this.state.page = 1;
        this.state.academicYearFilter = '';
        this.state.departmentFilter = '';

        const yearSelect = document.getElementById('academicYearFilter');
        if (yearSelect) {
            const current = this.state.academicYears.find(y => y.is_current);
            yearSelect.value = current ? current.id : '';
            this.state.academicYearFilter = current ? current.id : '';
        }

        const deptSelect = document.getElementById('departmentFilter');
        if (deptSelect) {
            deptSelect.value = '';
        }

        this.loadData();
    },

    async loadData() {
        const tbody = document.getElementById('tableBody');
        if (tbody) {
            tbody.innerHTML = '<tr><td colspan="11" class="text-center text-secondary">Loading...</td></tr>';
        }

        try {
            const params = {};
            if (this.state.academicYearFilter) params.academic_year_id = this.state.academicYearFilter;

            const user = Api.getUser();
            const role = user?.role?.name;
            if (role === 'principal' && this.state.departmentFilter) {
                params.department_id = this.state.departmentFilter;
            }

            const response = await Api.get('/attendance/faculty-summary/', params);
            this.state.faculty = response.results || [];
            this.renderTable(response);
            this.renderStats(response);

            const exportBtn = document.getElementById('exportBtn');
            if (exportBtn) {
                exportBtn.style.display = this.state.faculty.length > 0 ? 'inline-flex' : 'none';
            }
        } catch (error) {
            if (tbody) {
                tbody.innerHTML = '<tr><td colspan="11" class="text-center text-danger">Failed to load faculty attendance</td></tr>';
            }
            console.error('Failed to load faculty attendance:', error);
        }
    },

    renderTable(data) {
        const tbody = document.getElementById('tableBody');
        if (!tbody) return;

        const rows = this.state.faculty;
        if (!rows.length) {
            tbody.innerHTML = '<tr><td colspan="11" class="text-center text-secondary">No data found</td></tr>';
            return;
        }

        tbody.innerHTML = rows.map(f => {
            const pct = f.avg_attendance || 0;
            const statusClass = pct >= 75 ? 'text-success' : pct >= 50 ? 'text-warning' : 'text-danger';

            return `
                <tr>
                    <td><span class="badge badge-info">${Utils.escapeHtml(String(f.faculty_id || '-'))}</span></td>
                    <td>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <div class="user-avatar-sm">${Utils.escapeHtml((f.faculty_name || '').split(' ').map(n => n[0]).join('').slice(0, 2))}</div>
                            <div>
                                <div class="font-weight-bold">${Utils.escapeHtml(f.faculty_name || 'Unknown')}</div>
                                <div class="text-secondary" style="font-size: 11px;">${Utils.escapeHtml(f.email || '')}</div>
                            </div>
                        </div>
                    </td>
                    <td>${Utils.escapeHtml(f.department || '-')}</td>
                    <td>${Utils.escapeHtml(f.designation || '-')}</td>
                    <td>${f.total_sessions || 0}</td>
                    <td>${f.total_records || 0}</td>
                    <td style="color: var(--success); font-weight: 600;">${f.present_count || 0}</td>
                    <td style="color: var(--danger); font-weight: 600;">${f.absent_count || 0}</td>
                    <td>${f.leave_count || 0}</td>
                    <td>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <div class="progress-container" style="flex: 1;">
                                <div class="progress-bar ${pct >= 75 ? 'progress-success' : pct >= 50 ? 'progress-warning' : 'progress-danger'}" style="width: ${Math.min(pct, 100)}%"></div>
                            </div>
                            <span style="font-weight: 600; font-size: 13px; min-width: 45px;" class="${statusClass}">${pct.toFixed(1)}%</span>
                        </div>
                    </td>
                    <td>${this.getStatusBadge(pct)}</td>
                </tr>
            `;
        }).join('');

        const info = document.getElementById('paginationInfo');
        if (info && data) {
            const page = data.page || 1;
            const totalPages = data.total_pages || 1;
            const count = data.count || rows.length;
            info.innerHTML = `
                <div class="text-secondary">Showing 1-${count} of ${count} faculty</div>
                <div style="display: flex; gap: 8px;">
                    <button class="btn btn-sm btn-secondary" ${page <= 1 ? 'disabled' : ''} onclick="FacultyAttendance.goTo(${page - 1})">Previous</button>
                    <span style="display: flex; align-items: center;">Page ${page} of ${totalPages}</span>
                    <button class="btn btn-sm btn-secondary" ${page >= totalPages ? 'disabled' : ''} onclick="FacultyAttendance.goTo(${page + 1})">Next</button>
                </div>
            `;
        }
    },

    renderStats(data) {
        const container = document.getElementById('statsSummary');
        if (!container) return;

        const rows = this.state.faculty;
        const total = rows.length;
        const good = rows.filter(f => (f.avg_attendance || 0) >= 75).length;
        const warning = rows.filter(f => { const p = f.avg_attendance || 0; return p >= 50 && p < 75; }).length;
        const critical = rows.filter(f => (f.avg_attendance || 0) < 50).length;

        container.innerHTML = `
            <div class="card" style="padding: 16px; flex: 1; text-align: center;">
                <div style="font-size: 24px; font-weight: 700; color: var(--primary);">${total}</div>
                <div style="font-size: 13px; color: var(--text-secondary);">Total Faculty</div>
            </div>
            <div class="card" style="padding: 16px; flex: 1; text-align: center;">
                <div style="font-size: 24px; font-weight: 700; color: var(--success);">${good}</div>
                <div style="font-size: 13px; color: var(--text-secondary);">Good (>=75%)</div>
            </div>
            <div class="card" style="padding: 16px; flex: 1; text-align: center;">
                <div style="font-size: 24px; font-weight: 700; color: var(--warning);">${warning}</div>
                <div style="font-size: 13px; color: var(--text-secondary);">Warning (50-75%)</div>
            </div>
            <div class="card" style="padding: 16px; flex: 1; text-align: center;">
                <div style="font-size: 24px; font-weight: 700; color: var(--danger);">${critical}</div>
                <div style="font-size: 13px; color: var(--text-secondary);">Critical (<50%)</div>
            </div>
        `;
    },

    getStatusBadge(pct) {
        if (pct >= 75) return '<span class="badge badge-success">Good</span>';
        if (pct >= 50) return '<span class="badge badge-warning">Warning</span>';
        return '<span class="badge badge-danger">Critical</span>';
    },

    goTo(page) {
        this.state.page = page;
        this.loadData();
    },

    exportToCSV() {
        if (!this.state.faculty || !this.state.faculty.length) {
            Utils.showToast('No data to export', 'warning');
            return;
        }

        const headers = ['Faculty ID', 'Name', 'Department', 'Designation', 'Total Sessions', 'Total Records', 'Present', 'Absent', 'Leave', 'Avg Attendance %', 'Status'];
        const rows = this.state.faculty.map(f => {
            const pct = f.avg_attendance || 0;
            const status = pct >= 75 ? 'Good' : pct >= 50 ? 'Warning' : 'Critical';
            return [
                f.faculty_id || '',
                f.faculty_name || '',
                f.department || '',
                f.designation || '',
                f.total_sessions || 0,
                f.total_records || 0,
                f.present_count || 0,
                f.absent_count || 0,
                f.leave_count || 0,
                `${pct.toFixed(1)}%`,
                status
            ];
        });

        const csvContent = [headers, ...rows]
            .map(row => row.map(cell => `"${cell}"`).join(','))
            .join('\n');

        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = `faculty_attendance_${new Date().toISOString().split('T')[0]}.csv`;
        link.click();
        URL.revokeObjectURL(link.href);
        Utils.showToast('CSV exported successfully', 'success');
    },

    printFacultyAttendance() {
        const tableCard = document.getElementById('facultyAttendanceTableCard');
        const originalBody = document.body.innerHTML;
        if (!tableCard) return;

        const title = document.querySelector('.page-header h1')?.textContent || 'Faculty Attendance';
        const currentYear = document.getElementById('academicYearFilter');
        const dept = document.getElementById('departmentFilter');
        const statsSummary = document.getElementById('statsSummary');
        const tableBody = document.getElementById('tableBody');

        let metaHtml = `<h2>${Utils.escapeHtml(title)}</h2>`;
        if (currentYear && currentYear.value) {
            const yearText = currentYear.options[currentYear.selectedIndex]?.text || '';
            metaHtml += `<p><strong>Academic Year:</strong> ${Utils.escapeHtml(yearText)}</p>`;
        }
        if (dept && dept.value) {
            const deptText = dept.options[dept.selectedIndex]?.text || '';
            metaHtml += `<p><strong>Department:</strong> ${Utils.escapeHtml(deptText)}</p>`;
        }
        metaHtml += `<p><strong>Generated:</strong> ${new Date().toLocaleString()}</p>`;

        const totalFaculty = this.state.faculty.length;
        const good = this.state.faculty.filter(f => (f.avg_attendance || 0) >= 75).length;
        const warning = this.state.faculty.filter(f => { const p = f.avg_attendance || 0; return p >= 50 && p < 75; }).length;
        const critical = this.state.faculty.filter(f => (f.avg_attendance || 0) < 50).length;

        let statsHtml = '<div style="display: flex; gap: 16px; margin-bottom: 20px;">';
        statsHtml += `<div style="padding: 12px; border: 1px solid #E2E8F0; flex: 1; text-align: center;"><strong>Total Faculty:</strong> ${totalFaculty}</div>`;
        statsHtml += `<div style="padding: 12px; border: 1px solid #E2E8F0; flex: 1; text-align: center;"><strong>Good (>=75%):</strong> ${good}</div>`;
        statsHtml += `<div style="padding: 12px; border: 1px solid #E2E8F0; flex: 1; text-align: center;"><strong>Warning (50-75%):</strong> ${warning}</div>`;
        statsHtml += `<div style="padding: 12px; border: 1px solid #E2E8F0; flex: 1; text-align: center;"><strong>Critical (&lt;50%):</strong> ${critical}</div>`;
        statsHtml += '</div>';

        const renderTableForPrint = () => {
            if (!tableBody) return '';
            const rows = tableBody.querySelectorAll('tr');
            if (!rows.length) return '<p>No data available</p>';

            let html = `
                <table border="1" cellpadding="8" cellspacing="0" style="border-collapse: collapse; width: 100%; font-size: 12px;">
                    <thead>
                        <tr style="background: #F1F5F9;">
                            <th>Faculty ID</th>
                            <th>Name</th>
                            <th>Department</th>
                            <th>Designation</th>
                            <th>Total Sessions</th>
                            <th>Total Records</th>
                            <th>Present</th>
                            <th>Absent</th>
                            <th>Leave</th>
                            <th>Avg Attendance</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
            `;

            rows.forEach(row => {
                html += '<tr>';
                const cells = row.querySelectorAll('td');
                cells.forEach(cell => {
                    html += `<td>${cell.innerText}</td>`;
                });
                html += '</tr>';
            });

            html += '</tbody></table>';
            return html;
        };

        document.body.innerHTML = `
            <div style="padding: 20px;">
                ${metaHtml}
                ${statsHtml}
                ${renderTableForPrint()}
            </div>
        `;
        window.print();
        document.body.innerHTML = originalBody;
        location.reload();
    },

    downloadDoc() {
        const faculty = this.state.faculty || [];
        if (!faculty.length) {
            Utils.showToast('No data to download', 'warning');
            return;
        }

        const currentYear = document.getElementById('academicYearFilter');
        const dept = document.getElementById('departmentFilter');
        const yearText = currentYear && currentYear.value ? currentYear.options[currentYear.selectedIndex]?.text || '' : 'All Years';
        const deptText = dept && dept.value ? dept.options[dept.selectedIndex]?.text || '' : 'All Departments';
        const generatedAt = new Date().toLocaleString();

        let tableHtml = `
            <table border="1" cellpadding="6" cellspacing="0" style="border-collapse: collapse; width: 100%;">
                <thead>
                    <tr style="background:#F1F5F9;">
                        <th>Faculty ID</th>
                        <th>Name</th>
                        <th>Department</th>
                        <th>Designation</th>
                        <th>Total Sessions</th>
                        <th>Total Records</th>
                        <th>Present</th>
                        <th>Absent</th>
                        <th>Leave</th>
                        <th>Avg Attendance</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody>
        `;
        faculty.forEach(f => {
            const pct = f.avg_attendance || 0;
            const status = pct >= 75 ? 'Good' : pct >= 50 ? 'Warning' : 'Critical';
            tableHtml += `
                <tr>
                    <td>${Utils.escapeHtml(String(f.faculty_id || ''))}</td>
                    <td>${Utils.escapeHtml(f.faculty_name || '')}</td>
                    <td>${Utils.escapeHtml(f.department || '')}</td>
                    <td>${Utils.escapeHtml(f.designation || '')}</td>
                    <td>${f.total_sessions || 0}</td>
                    <td>${f.total_records || 0}</td>
                    <td>${f.present_count || 0}</td>
                    <td>${f.absent_count || 0}</td>
                    <td>${f.leave_count || 0}</td>
                    <td>${(pct).toFixed(2)}%</td>
                    <td>${status}</td>
                </tr>
            `;
        });
        tableHtml += `</tbody></table>`;

        const html = `
            <html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' xmlns='http://www.w3.org/TR/REC-html40'>
            <head><meta charset="utf-8"><title>Faculty Attendance</title></head>
            <body>
                <h2>Faculty Attendance Report</h2>
                <p><strong>Academic Year:</strong> ${Utils.escapeHtml(yearText)}</p>
                <p><strong>Department:</strong> ${Utils.escapeHtml(deptText)}</p>
                <p><strong>Total Faculty:</strong> ${faculty.length}</p>
                <p><strong>Generated:</strong> ${generatedAt}</p>
                <br/>
                ${tableHtml}
            </body>
            </html>
        `;

        const blob = new Blob([html], { type: 'application/msword' });
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = `faculty_attendance_report_${new Date().toISOString().split('T')[0]}.doc`;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(link.href);
        Utils.showToast('DOC downloaded successfully', 'success');
    }
};
