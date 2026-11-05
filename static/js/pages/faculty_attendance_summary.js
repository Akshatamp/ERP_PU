const FacultyAttendanceSummary = {

    state: {
        currentView: 'daily', // 'daily' or 'monthly'
        currentDate: new Date().toISOString().split('T')[0],
        currentMonth: new Date().getMonth() + 1,
        currentYear: new Date().getFullYear(),
        academicYears: [],
        departments: [],
        facultyData: [],
        isSuperAdmin: false,
        isHOD: false,
        isPrincipal: false,
        userDepartmentId: null,
        scienceDepartmentId: null
    },

    init() {
        console.log('FacultyAttendanceSummary init called');
        if (!Auth.requireAuth()) return;

        // Check user role
        const role = Auth.getRole();
        this.state.isSuperAdmin = role === 'super_admin' || role === 'admin_staff';
        this.state.isPrincipal = role === 'principal';
        this.state.isHOD = role === 'hod';

        // Hide department and search filters for faculty
        if (!this.state.isSuperAdmin && !this.state.isPrincipal && !this.state.isHOD) {
            document.getElementById('departmentFilterContainer').style.display = 'none';
            document.getElementById('searchFilterContainer').style.display = 'none';
            document.getElementById('departmentFilterMonthContainer').style.display = 'none';
        }

        this.bindEvents();
        this.loadAcademicYears();
        this.loadDepartments();
        this.initializeMonthSelector();
        this.initializeYearSelector();
        this.setDefaultDate();

        // Load initial data
        this.loadDailyAttendance();
    },

    bindEvents() {
        // View mode toggle
        document.getElementById('dailyView').addEventListener('change', (e) => {
            if (e.target.checked) {
                this.switchView('daily');
            }
        });

        document.getElementById('monthlyView').addEventListener('change', (e) => {
            if (e.target.checked) {
                this.switchView('monthly');
            }
        });

        // Date navigation
        document.getElementById('prevDayBtn').addEventListener('click', () => this.navigateDay(-1));
        document.getElementById('nextDayBtn').addEventListener('click', () => this.navigateDay(1));
        document.getElementById('attendanceDate').addEventListener('change', (e) => {
            this.state.currentDate = e.target.value;
            this.loadDailyAttendance();
        });

        // Filter changes
        document.getElementById('departmentFilter').addEventListener('change', () => this.loadDailyAttendance());
        document.getElementById('academicYearFilter').addEventListener('change', () => this.loadDailyAttendance());
        document.getElementById('searchInput').addEventListener('input', (debounce(() => this.loadDailyAttendance(), 300)));

        // Monthly filter changes
        document.getElementById('monthSelect').addEventListener('change', () => this.loadMonthlyAttendance());
        document.getElementById('yearSelect').addEventListener('change', () => this.loadMonthlyAttendance());
        document.getElementById('departmentFilterMonth').addEventListener('change', () => this.loadMonthlyAttendance());
        document.getElementById('academicYearFilterMonth').addEventListener('change', () => this.loadMonthlyAttendance());

        // Export CSV button (handles both daily and monthly)
        document.getElementById('exportBtn').addEventListener('click', () => this.exportToCSV());

        // Export PDF button (currently unused, kept for compatibility)
        document.getElementById('exportPdfBtn').addEventListener('click', () => this.exportToCSV());

        // Refresh button
        document.getElementById('refreshBtn').addEventListener('click', () => {
            if (this.state.currentView === 'daily') {
                this.loadDailyAttendance();
            } else {
                this.loadMonthlyAttendance();
            }
        });
    },

    switchView(view) {
        this.state.currentView = view;

        if (view === 'daily') {
            document.getElementById('dailyControls').style.display = 'block';
            document.getElementById('monthlyControls').style.display = 'none';
            document.getElementById('dailyTableContainer').style.display = 'block';
            document.getElementById('monthlyTableContainer').style.display = 'none';
            document.getElementById('exportBtn').style.display = 'inline-block';
            document.getElementById('exportPdfBtn').style.display = 'none';

            // Remove monthly-view class from daily table
            const dailyTable = document.querySelector('#dailyTableContainer .table-responsive');
            if (dailyTable) dailyTable.classList.remove('monthly-view');

            this.loadDailyAttendance();
        } else {
            document.getElementById('dailyControls').style.display = 'none';
            document.getElementById('monthlyControls').style.display = 'block';
            document.getElementById('dailyTableContainer').style.display = 'none';
            document.getElementById('monthlyTableContainer').style.display = 'block';
            document.getElementById('exportBtn').style.display = 'inline-block';
            document.getElementById('exportPdfBtn').style.display = 'none';

            // Add monthly-view class for scrolling
            const monthlyTable = document.querySelector('#monthlyTableContainer');
            if (monthlyTable) monthlyTable.classList.add('monthly-view');

            this.loadMonthlyAttendance();
        }
    },

    setDefaultDate() {
        document.getElementById('attendanceDate').value = this.state.currentDate;
    },

    navigateDay(direction) {
        const [year, month, day] = this.state.currentDate.split('-').map(Number);
        const ms = Date.UTC(year, month - 1, day);
        const newMs = ms + direction * 24 * 60 * 60 * 1000;
        const d = new Date(newMs);
        const newYear = d.getUTCFullYear();
        const newMonth = String(d.getUTCMonth() + 1).padStart(2, '0');
        const newDay = String(d.getUTCDate()).padStart(2, '0');
        this.state.currentDate = `${newYear}-${newMonth}-${newDay}`;
        document.getElementById('attendanceDate').value = this.state.currentDate;
        this.loadDailyAttendance();
    },

    async loadAcademicYears() {
        try {
            const response = await Api.get('/academic/academic-years/');
            this.state.academicYears = response.results || response;

            const options = [{value: '', text: 'Academic Year'}];
            this.state.academicYears.forEach(year => {
                options.push({value: year.id, text: year.year});
            });

            this.populateSelect('academicYearFilter', options);
            this.populateSelect('academicYearFilterMonth', options);

            // Select current academic year
            const currentYear = this.state.academicYears.find(y => y.is_current);
            if (currentYear) {
                document.getElementById('academicYearFilter').value = currentYear.id;
                document.getElementById('academicYearFilterMonth').value = currentYear.id;
            }
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },

    async loadDepartments() {
        if (!this.state.isSuperAdmin && !this.state.isPrincipal && !this.state.isHOD) {
            return;
        }

        try {
            const response = await Api.get('/academic/departments/');
            this.state.departments = response.results || response;

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
            }

            const options = [{value: '', text: 'All Departments'}];
            this.state.departments.forEach(dept => {
                options.push({value: dept.id, text: `${dept.code} - ${dept.name}`});
            });

            this.populateSelect('departmentFilter', options);
            this.populateSelect('departmentFilterMonth', options);

            // Set Science as default
            if (scienceDept) {
                document.getElementById('departmentFilter').value = scienceDept.id;
                document.getElementById('departmentFilterMonth').value = scienceDept.id;
            }
        } catch (error) {
            console.error('Failed to load departments:', error);
        }
    },

    initializeMonthSelector() {
        const months = [
            {value: 1, text: 'January'},
            {value: 2, text: 'February'},
            {value: 3, text: 'March'},
            {value: 4, text: 'April'},
            {value: 5, text: 'May'},
            {value: 6, text: 'June'},
            {value: 7, text: 'July'},
            {value: 8, text: 'August'},
            {value: 9, text: 'September'},
            {value: 10, text: 'October'},
            {value: 11, text: 'November'},
            {value: 12, text: 'December'}
        ];

        this.populateSelect('monthSelect', [{value: '', text: 'Select Month'}, ...months]);
        document.getElementById('monthSelect').value = this.state.currentMonth;
    },

    initializeYearSelector() {
        const currentYear = new Date().getFullYear();
        const years = [];
        for (let i = currentYear - 5; i <= currentYear + 1; i++) {
            years.push({value: i, text: i.toString()});
        }

        this.populateSelect('yearSelect', [{value: '', text: 'Select Year'}, ...years]);
        document.getElementById('yearSelect').value = this.state.currentYear;
    },

    populateSelect(id, options) {
        const select = document.getElementById(id);
        select.innerHTML = options.map(opt =>
            `<option value="${opt.value}">${opt.text}</option>`
        ).join('');
    },

    async loadDailyAttendance() {
        const date = this.state.currentDate;
        const departmentId = document.getElementById('departmentFilter').value;
        const academicYearId = document.getElementById('academicYearFilter').value;
        const searchQuery = document.getElementById('searchInput').value;

        let url = `/attendance/faculty-daily-summary/?date=${date}`;
        if (academicYearId) url += `&academic_year_id=${academicYearId}`;
        if (departmentId && (this.state.isSuperAdmin || this.state.isPrincipal || this.state.isHOD)) {
            url += `&department_id=${departmentId}`;
        }
        if (searchQuery && (this.state.isSuperAdmin || this.state.isPrincipal)) {
            url += `&search=${encodeURIComponent(searchQuery)}`;
        }

        try {
            const tbody = document.getElementById('dailyAttendanceBody');
            tbody.innerHTML = '<tr><td colspan="6" class="text-center py-5"><i class="fas fa-spinner fa-spin fa-2x"></i></td></tr>';

            const response = await Api.get(url);
            const data = response.results || response;

            this.state.facultyData = Array.isArray(data) ? data : [];
            this.renderDailyTable(this.state.facultyData);
            this.updateStatistics(this.state.facultyData);
        } catch (error) {
            console.error('Failed to load daily attendance:', error);
            document.getElementById('dailyAttendanceBody').innerHTML =
                '<tr><td colspan="6" class="text-center text-danger py-3">Failed to load data</td></tr>';
        }
    },

    async loadMonthlyAttendance() {
        const month = document.getElementById('monthSelect').value;
        const year = document.getElementById('yearSelect').value;
        const departmentId = document.getElementById('departmentFilterMonth').value;
        const academicYearId = document.getElementById('academicYearFilterMonth').value;

        if (!month || !year) return;

        let url = `/attendance/faculty-monthly-report/?month=${month}&year=${year}`;
        if (academicYearId) url += `&academic_year_id=${academicYearId}`;
        if (departmentId && (this.state.isSuperAdmin || this.state.isPrincipal || this.state.isHOD)) {
            url += `&department_id=${departmentId}`;
        }

        try {
            const tbody = document.getElementById('monthlyAttendanceBody');
            tbody.innerHTML = '<tr><td colspan="32" class="text-center py-5"><i class="fas fa-spinner fa-spin fa-2x"></i></td></tr>';

            const response = await Api.get(url);
            const data = response;

            this.renderMonthlyTable(data);
        } catch (error) {
            console.error('Failed to load monthly attendance:', error);
            document.getElementById('monthlyAttendanceBody').innerHTML =
                '<tr><td colspan="32" class="text-center text-danger py-3">Failed to load data</td></tr>';
        }
    },

    renderDailyTable(data) {
        const tbody = document.getElementById('dailyAttendanceBody');

        if (!data || data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary py-5">No faculty attendance data found</td></tr>';
            return;
        }

        tbody.innerHTML = data.map(faculty => {
            const attendanceClass = this.getStatusClass(faculty.daily_status);
            const overallPercentage = faculty.overall_percentage || 0;
            const overallClass = overallPercentage >= 75 ? 'success' : overallPercentage >= 50 ? 'warning' : 'danger';

            return `
                <tr>
                    <td><span class="badge bg-info">${faculty.faculty_id || '-'}</span></td>
                    <td>
                        <div style="display: flex; align-items: center; gap: 10px;">
                            <div class="user-avatar-sm">${(faculty.faculty_name || '?')[0]}</div>
                            <div>
                                <div class="fw-bold">${Utils.escapeHtml(faculty.faculty_name || '-')}</div>
                                <div class="text-muted small">${Utils.escapeHtml(faculty.email || '')}</div>
                            </div>
                        </div>
                    </td>
                    <td>${Utils.escapeHtml(faculty.department || '-')}</td>
                    <td>${Utils.escapeHtml(faculty.designation || '-')}</td>
                    <td><span class="badge ${attendanceClass}">${faculty.daily_status || 'Not Marked'}</span></td>
                    <td>
                        <div class="d-flex align-items-center gap-2">
                            <span class="badge bg-${overallClass}">${overallPercentage.toFixed(1)}%</span>
                            <small class="text-muted">${faculty.overall_present || 0}/${faculty.overall_total || 0}</small>
                        </div>
                    </td>
                </tr>
            `;
        }).join('');
    },

    renderMonthlyTable(data) {
        const {year, month, month_name, days_in_month, results} = data;
        const thead = document.getElementById('monthlyTableHead');
        const tbody = document.getElementById('monthlyAttendanceBody');

        if (!results || results.length === 0) {
            tbody.innerHTML = `<tr><td colspan="${days_in_month.length + 2}" class="text-center text-secondary py-5">No faculty attendance data found</td></tr>`;
            return;
        }

        // Build header
        let headerHtml = '<tr><th style="min-width: 200px;">Faculty Name</th>';
        days_in_month.forEach(day => {
            headerHtml += `<th style="min-width: 32px;">${day}</th>`;
        });
        headerHtml += '<th style="min-width: 80px;">Total</th></tr>';
        thead.innerHTML = headerHtml;

        // Build body
        tbody.innerHTML = results.map(faculty => {
            let rowHtml = `<tr><td>${Utils.escapeHtml(faculty.faculty_name)}</td>`;

            days_in_month.forEach(day => {
                const dateStr = `${year}-${month.toString().padStart(2, '0')}-${day.toString().padStart(2, '0')}`;
                const status = faculty.daily_attendance[dateStr] || 'not_marked';
                const bgClass = this.getMonthlyCellClass(status);
                const statusChar = this.getStatusChar(status);
                rowHtml += `<td class="${bgClass}" title="${status}">${statusChar}</td>`;
            });

            const monthStats = faculty.month_stats || {};
            const totalPresent = monthStats.present || 0;
            const totalDays = monthStats.total_classes || 0;
            const percentage = totalDays > 0 ? ((totalPresent / totalDays) * 100).toFixed(1) : '0.0';

            rowHtml += `<td><strong>${totalPresent}/${totalDays}</strong> (${percentage}%)</td></tr>`;
            return rowHtml;
        }).join('');

        // Add monthly-view class for horizontal scrolling
        const monthlyTableContainer = document.getElementById('monthlyTableContainer');
        if (monthlyTableContainer) {
            monthlyTableContainer.classList.add('monthly-view');
        }
    },

    getStatusClass(status) {
        const classes = {
            'present': 'bg-success',
            'absent': 'bg-danger',
            'on_leave': 'bg-warning',
            'half_day': 'bg-info',
            'not_marked': 'bg-secondary'
        };
        return classes[status] || 'bg-secondary';
    },

    getMonthlyCellClass(status) {
        const classes = {
            'present': 'bg-success-light',
            'absent': 'bg-danger-light',
            'on_leave': 'bg-warning-light',
            'half_day': 'bg-info-light',
            'not_marked': ''
        };
        return classes[status] || '';
    },

    getStatusChar(status) {
        const chars = {
            'present': 'P',
            'absent': 'A',
            'on_leave': 'L',
            'half_day': 'H',
            'not_marked': '-'
        };
        return chars[status] || '-';
    },

    updateStatistics(data) {
        const total = data.length;
        const present = data.filter(f => f.daily_status === 'present').length;
        const absent = data.filter(f => f.daily_status === 'absent').length;
        const leave = data.filter(f => f.daily_status === 'on_leave').length;
        const halfDay = data.filter(f => f.daily_status === 'half_day').length;
        const percentage = total > 0 ? ((present + halfDay * 0.5) / total * 100).toFixed(1) : '0.0';

        document.getElementById('statTotal').textContent = total;
        document.getElementById('statPresent').textContent = present;
        document.getElementById('statAbsent').textContent = absent;
        document.getElementById('statLeave').textContent = leave;
        document.getElementById('statHalfDay').textContent = halfDay;
        document.getElementById('statDayPercentage').textContent = percentage + '%';
    },

    exportDailyToCSV() {
        const headers = ['Faculty ID', 'Name', 'Department', 'Designation', 'Status', 'Overall %'];
        const rows = this.state.facultyData.map(f => [
            f.faculty_id || '',
            f.faculty_name || '',
            f.department || '',
            f.designation || '',
            f.daily_status || 'Not Marked',
            (f.overall_percentage || 0).toFixed(1) + '%'
        ]);

        this.downloadCSV([headers, ...rows], `faculty_attendance_${this.state.currentDate}.csv`);
    },

    exportToCSV() {
        // Check current view and export accordingly
        if (this.state.currentView === 'monthly') {
            this.exportMonthlyCSV();
        } else {
            this.exportDailyToCSV();
        }
    },

    exportMonthlyCSV() {
        const month = document.getElementById('monthSelect')?.value;
        const year = document.getElementById('yearSelect')?.value;
        if (!month || !year) {
            Utils.showToast('Please select a month and year first', 'warning');
            return;
        }

        if (!this.state.monthlyData || !this.state.monthlyData.results) {
            Utils.showToast('No monthly data to export', 'warning');
            return;
        }

        const data = this.state.monthlyData;
        const { year: yr, month: mo, month_name, days_in_month, results } = data;

        // Create header row: Faculty Name, Day 1-31, Total
        const headers = ['Faculty Name', ...days_in_month.map(d => `${d}`), 'Total'];

        // Create rows for each faculty
        const rows = results.map(faculty => {
            const row = [faculty.faculty_name || ''];

            // Add attendance for each day
            days_in_month.forEach(day => {
                const dateStr = `${yr}-${mo.toString().padStart(2, '0')}-${day.toString().padStart(2, '0')}`;
                const status = faculty.daily_attendance?.[dateStr] || 'not_marked';
                const statusChar = {
                    'present': 'P',
                    'absent': 'A',
                    'on_leave': 'L',
                    'half_day': 'H',
                    'not_marked': '-'
                }[status] || '-';
                row.push(statusChar);
            });

            // Add total
            const monthStats = faculty.month_stats || {};
            const totalPresent = monthStats.present || 0;
            const totalDays = monthStats.total_classes || 0;
            const percentage = totalDays > 0 ? ((totalPresent / totalDays) * 100).toFixed(1) : '0.0';
            row.push(`${totalPresent}/${totalDays} (${percentage}%)`);

            return row;
        });

        this.downloadCSV([headers, ...rows], `faculty_monthly_attendance_${month_name || mo}_${yr}.csv`);
        Utils.showToast('Monthly CSV exported successfully', 'success');
    },

    async exportMonthlyPDF() {
        const month = document.getElementById('monthSelect').value;
        const year = document.getElementById('yearSelect').value;
        if (!month || !year) {
            Utils.showToast('Please select a month and year first', 'warning');
            return;
        }

        const tbody = document.getElementById('monthlyAttendanceBody');
        if (!tbody || tbody.children.length === 0 || tbody.querySelector('td[colspan]')) {
            Utils.showToast('No monthly data to export', 'warning');
            return;
        }

        try {
            const { jsPDF } = window.jspdf;
            const doc = new jsPDF('l', 'mm', 'a3');

            const monthNames = ['January', 'February', 'March', 'April', 'May', 'June',
                               'July', 'August', 'September', 'October', 'November', 'December'];
            const monthName = monthNames[parseInt(month) - 1];

            doc.setFontSize(16);
            doc.text(`Faculty Monthly Attendance Report - ${monthName} ${year}`, 14, 15);

            const deptFilter = document.getElementById('departmentFilterMonth');
            if (deptFilter && deptFilter.value) {
                const deptText = deptFilter.options[deptFilter.selectedIndex].text;
                doc.setFontSize(11);
                doc.text(`Department: ${deptText}`, 14, 22);
            }

            const headers = ['Faculty Name'];
            const headerRow = [];
            const thead = document.getElementById('monthlyTableHead');
            const thElements = thead.querySelectorAll('th');
            thElements.forEach((th, i) => {
                if (i > 0 && i < thElements.length - 1) {
                    headers.push(th.textContent.trim());
                }
            });
            headers.push('Total');

            const rows = [];
            const trElements = tbody.querySelectorAll('tr');
            trElements.forEach(tr => {
                const cells = tr.querySelectorAll('td');
                const row = [];
                cells.forEach((td, i) => {
                    if (i === 0 || i === cells.length - 1) {
                        row.push(td.textContent.trim());
                    } else {
                        row.push(td.textContent.trim());
                    }
                });
                rows.push(row);
            });

            doc.autoTable({
                head: [headers],
                body: rows,
                startY: deptFilter && deptFilter.value ? 28 : 22,
                styles: {
                    fontSize: 7,
                    cellPadding: 2,
                    overflow: 'linebreak',
                    halign: 'center'
                },
                headStyles: {
                    fillColor: [66, 139, 202],
                    textColor: 255,
                    fontStyle: 'bold'
                },
                columnStyles: {
                    0: { cellWidth: 45, halign: 'left' }
                },
                didParseCell: function(data) {
                    if (data.section === 'head') return;
                    const colIndex = data.column.index;
                    const value = data.cell.text[0];
                    if (colIndex > 0 && colIndex < headers.length - 1) {
                        if (value === 'P') {
                            data.cell.styles.textColor = [34, 139, 34];
                            data.cell.styles.fontStyle = 'bold';
                        } else if (value === 'A') {
                            data.cell.styles.textColor = [220, 53, 69];
                            data.cell.styles.fontStyle = 'bold';
                        } else if (value === 'L' || value === 'H') {
                            data.cell.styles.textColor = [255, 193, 7];
                            data.cell.styles.fontStyle = 'bold';
                        }
                    }
                }
            });

            const finalY = doc.lastAutoTable.finalY + 10;
            doc.setFontSize(9);
            doc.text('Legend:', 14, finalY);
            doc.text('P = Present', 30, finalY);
            doc.text('A = Absent', 60, finalY);
            doc.text('L = Leave', 90, finalY);
            doc.text('H = Half Day', 120, finalY);
            doc.text('- = Not Marked', 160, finalY);

            const pageCount = doc.internal.getNumberOfPages();
            for (let i = 1; i <= pageCount; i++) {
                doc.setPage(i);
                doc.setFontSize(8);
                doc.text(
                    `Page ${i} of ${pageCount} | Generated on ${new Date().toLocaleString()}`,
                    doc.internal.pageSize.width / 2,
                    doc.internal.pageSize.height - 10,
                    { align: 'center' }
                );
            }

            doc.save(`faculty_monthly_attendance_${monthName}_${year}.pdf`);
            Utils.showToast('PDF exported successfully', 'success');
        } catch (error) {
            console.error('PDF export error:', error);
            Utils.showToast('Failed to export PDF: ' + error.message, 'danger');
        }
    },

    downloadCSV(rows, filename) {
        const csvContent = rows.map(row => row.map(cell => `"${cell}"`).join(',')).join('\n');
        const blob = new Blob([csvContent], {type: 'text/csv;charset=utf-8;'});
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = filename;
        link.click();
        URL.revokeObjectURL(link.href);
    }
};

// Utility debounce function
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => FacultyAttendanceSummary.init());
