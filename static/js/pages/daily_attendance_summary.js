const DailyAttendanceSummary = {
    state: {
        isStudent: false,
        selectedDate: null,
        selectedSection: null,
        selectedDepartment: null,
        selectedProgram: null,
        selectedLanguage: '',
        sections: [],
        departments: [],
        programs: [],
        academicYears: [],
        studentsData: [],
        monthlyData: null,
        currentPage: 1,
        searchQuery: '',
        viewMode: 'daily' // 'daily' or 'monthly'
    },

    async init() {
        if (!Auth.requireAuth()) return;

        // Check permissions
        const user = Api.getUser();
        if (!user) return;

        // Students are auto-scoped to their own record by the backend -
        // management filters are meaningless for them.
        this.state.isStudent = Auth.hasRole('student');
        if (this.state.isStudent) {
            this.hideFilters([
                'departmentFilter', 'programFilter', 'sectionFilter', 'academicYearFilter', 'languageFilter', 'searchInput',
                'departmentFilterMonth', 'programFilterMonth', 'sectionFilterMonth', 'academicYearFilterMonth', 'languageFilterMonth'
            ]);
        }

        this.bindEvents();
        if (!this.state.isStudent) {
            await this.loadAcademicYears();
            await this.loadDepartments();
            await this.loadPrograms();
            await this.loadSections();
        }

        // Set today's date as default
        this.setTodayDate();

        // Load initial data
        await this.loadDailySummary();
    },

    hideFilters(ids) {
        ids.forEach(id => {
            const el = document.getElementById(id);
            if (el) {
                // Hide the wrapping filter-group so the label goes too
                const wrapper = el.closest('.filter-group');
                (wrapper || el).style.display = 'none';
            }
        });
    },

    setTodayDate() {
        const today = new Date();
        const dateStr = today.toISOString().split('T')[0];
        const dateInput = document.getElementById('attendanceDate');
        if (dateInput) {
            dateInput.value = dateStr;
            this.state.selectedDate = dateStr;
        }
    },

    bindEvents() {
        // Date change event
        const dateInput = document.getElementById('attendanceDate');
        if (dateInput) {
            dateInput.addEventListener('change', (e) => {
                this.state.selectedDate = e.target.value;
                this.state.currentPage = 1;
                this.loadDailySummary();
            });
        }

        // Section filter change
        const sectionSelect = document.getElementById('sectionFilter');
        if (sectionSelect) {
            sectionSelect.addEventListener('change', (e) => {
                this.state.selectedSection = e.target.value;
                this.state.currentPage = 1;
                this.loadDailySummary();
            });
        }

        // Monthly section filter change
        const sectionMonthSelect = document.getElementById('sectionFilterMonth');
        if (sectionMonthSelect) {
            sectionMonthSelect.addEventListener('change', (e) => {
                this.state.selectedSection = e.target.value;
                this.state.currentPage = 1;
                this.loadMonthlyReport();
            });
        }

        // Search input
        const searchInput = document.getElementById('searchInput');
        if (searchInput) {
            searchInput.addEventListener('input', Utils.debounce((e) => {
                this.state.searchQuery = e.target.value.trim();
                this.renderStudents();
            }, 300));
        }

        // Academic year filter change (daily) - the AY is the primary filter:
        // reload the program/section dropdowns scoped to it, then the data
        const academicYearFilter = document.getElementById('academicYearFilter');
        if (academicYearFilter) {
            academicYearFilter.addEventListener('change', () => {
                this.onAcademicYearChange();
            });
        }

        // Academic year filter change (monthly)
        const academicYearFilterMonth = document.getElementById('academicYearFilterMonth');
        if (academicYearFilterMonth) {
            academicYearFilterMonth.addEventListener('change', () => {
                this.onAcademicYearChange();
            });
        }

        // Department filter change (daily)
        const departmentFilter = document.getElementById('departmentFilter');
        if (departmentFilter) {
            departmentFilter.addEventListener('change', (e) => {
                this.state.selectedDepartment = e.target.value;
                this.state.currentPage = 1;
                this.loadDailySummary();
            });
        }

        // Department filter change (monthly)
        const departmentFilterMonth = document.getElementById('departmentFilterMonth');
        if (departmentFilterMonth) {
            departmentFilterMonth.addEventListener('change', (e) => {
                this.state.selectedDepartment = e.target.value;
                this.state.currentPage = 1;
                this.loadMonthlyReport();
            });
        }

        // Program filter change (daily)
        const programFilter = document.getElementById('programFilter');
        if (programFilter) {
            programFilter.addEventListener('change', (e) => {
                this.state.selectedProgram = e.target.value;
                this.state.currentPage = 1;
                this.loadDailySummary();
            });
        }

        // Program filter change (monthly)
        const programFilterMonth = document.getElementById('programFilterMonth');
        if (programFilterMonth) {
            programFilterMonth.addEventListener('change', (e) => {
                this.state.selectedProgram = e.target.value;
                this.state.currentPage = 1;
                this.loadMonthlyReport();
            });
        }

        // Language filter change (daily)
        const languageFilter = document.getElementById('languageFilter');
        if (languageFilter) {
            languageFilter.addEventListener('change', (e) => {
                this.state.selectedLanguage = e.target.value;
                this.state.currentPage = 1;
                this.loadDailySummary();
            });
        }

        // Language filter change (monthly)
        const languageFilterMonth = document.getElementById('languageFilterMonth');
        if (languageFilterMonth) {
            languageFilterMonth.addEventListener('change', (e) => {
                this.state.selectedLanguage = e.target.value;
                this.state.currentPage = 1;
                this.loadMonthlyReport();
            });
        }

        // Refresh button
        const refreshBtn = document.getElementById('refreshBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadDailySummary());
        }

        // Export button
        const exportBtn = document.getElementById('exportBtn');
        if (exportBtn) {
            exportBtn.addEventListener('click', () => this.exportToCSV());
        }

        // Previous day button
        const prevDayBtn = document.getElementById('prevDayBtn');
        if (prevDayBtn) {
            prevDayBtn.addEventListener('click', () => this.changeDate(-1));
        }

        // Next day button
        const nextDayBtn = document.getElementById('nextDayBtn');
        if (nextDayBtn) {
            nextDayBtn.addEventListener('click', () => this.changeDate(1));
        }

        // View mode toggle
        const dailyViewRadio = document.getElementById('dailyView');
        const monthlyViewRadio = document.getElementById('monthlyView');

        if (dailyViewRadio) {
            dailyViewRadio.addEventListener('change', () => {
                this.state.viewMode = 'daily';
                this.showDailyControls();
            });
        }

        if (monthlyViewRadio) {
            monthlyViewRadio.addEventListener('change', () => {
                this.state.viewMode = 'monthly';
                this.showMonthlyControls();
            });
        }

        // Month selector for monthly view
        const monthSelect = document.getElementById('monthSelect');
        if (monthSelect) {
            monthSelect.addEventListener('change', () => this.loadMonthlyReport());
        }

        // Year selector for monthly view
        const yearSelect = document.getElementById('yearSelect');
        if (yearSelect) {
            yearSelect.addEventListener('change', () => this.loadMonthlyReport());
        }

        // Export PDF button
        const exportPdfBtn = document.getElementById('exportPdfBtn');
        if (exportPdfBtn) {
            exportPdfBtn.addEventListener('click', () => this.exportMonthlyPDF());
        }

        // Bulk monthly attendance WhatsApp button
        const sendMonthlyWhatsAppBtn = document.getElementById('sendMonthlyWhatsAppBtn');
        if (sendMonthlyWhatsAppBtn) {
            sendMonthlyWhatsAppBtn.addEventListener('click', () => this.sendMonthlyWhatsApp());
        }
    },

    async loadAcademicYears() {
        try {
            const response = await Api.get('/academic/academic-years/');
            this.state.academicYears = response.results || response;

            const select = document.getElementById('academicYearFilter');
            if (select) {
                select.innerHTML = '<option value="">Academic Year</option>';

                this.state.academicYears.forEach(year => {
                    const option = document.createElement('option');
                    option.value = year.id;
                    option.textContent = Utils.escapeHtml(year.year || year.name);
                    select.appendChild(option);
                });

                // No default selection: the roster stays unscoped until the
                // user picks a year (auto-selecting "current" could hide
                // sections that belong to a different academic year)
                select.value = '';
            }

            // Also populate monthly filter
            const selectMonth = document.getElementById('academicYearFilterMonth');
            if (selectMonth) {
                selectMonth.innerHTML = '<option value="">Academic Year</option>';
                this.state.academicYears.forEach(year => {
                    const option = document.createElement('option');
                    option.value = year.id;
                    option.textContent = Utils.escapeHtml(year.year || year.name);
                    selectMonth.appendChild(option);
                });
                selectMonth.value = '';
            }
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },

    async loadDepartments() {
        try {
            const response = await Api.get('/academic/departments/');
            this.state.departments = response.results || response;

            // Daily filter
            const select = document.getElementById('departmentFilter');
            if (select) {
                select.innerHTML = '<option value="">All Departments</option>';
                this.state.departments.forEach(dept => {
                    const option = document.createElement('option');
                    option.value = dept.id;
                    option.textContent = Utils.escapeHtml(dept.name);
                    select.appendChild(option);
                });
            }

            // Monthly filter
            const selectMonth = document.getElementById('departmentFilterMonth');
            if (selectMonth) {
                selectMonth.innerHTML = '<option value="">All Departments</option>';
                this.state.departments.forEach(dept => {
                    const option = document.createElement('option');
                    option.value = dept.id;
                    option.textContent = Utils.escapeHtml(dept.name);
                    selectMonth.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Failed to load departments:', error);
        }
    },

    // The Academic Year is the primary filter: when it changes, reload the
    // program/section dropdowns scoped to it (resetting stale selections)
    // and refresh the data for the active view mode.
    async onAcademicYearChange() {
        const dailyAy = document.getElementById('academicYearFilter')?.value || '';
        const monthlyAy = document.getElementById('academicYearFilterMonth')?.value || '';
        // Keep both AY selects in sync (whichever fired the change)
        const ayId = dailyAy || monthlyAy;
        if (dailyAy) {
            const m = document.getElementById('academicYearFilterMonth');
            if (m) m.value = ayId;
        } else {
            const d = document.getElementById('academicYearFilter');
            if (d) d.value = ayId;
        }

        // Reset dependent selections - they belong to the previous AY
        this.state.selectedSection = null;
        this.state.selectedProgram = null;

        await this.loadPrograms(ayId);
        await this.loadSections(ayId);

        // Keep the monthly section filter in sync with the reloaded options
        const dailySection = document.getElementById('sectionFilter');
        const monthlySection = document.getElementById('sectionFilterMonth');
        if (dailySection && monthlySection) {
            monthlySection.innerHTML = dailySection.innerHTML;
            monthlySection.value = '';
        }

        if (this.state.viewMode === 'monthly') {
            this.loadMonthlyReport();
        } else {
            this.loadDailySummary();
        }
    },

    async loadPrograms(ayId = null) {
        try {
            const params = {};
            if (ayId) params.academic_year = ayId;
            const response = await Api.get('/academic/programs/', params);
            this.state.programs = response.results || response;

            // Daily filter
            const select = document.getElementById('programFilter');
            if (select) {
                select.innerHTML = '<option value="">All Programs</option>';
                this.state.programs.forEach(prog => {
                    const option = document.createElement('option');
                    option.value = prog.id;
                    option.textContent = Utils.escapeHtml(prog.name);
                    select.appendChild(option);
                });
            }

            // Monthly filter
            const selectMonth = document.getElementById('programFilterMonth');
            if (selectMonth) {
                selectMonth.innerHTML = '<option value="">All Programs</option>';
                this.state.programs.forEach(prog => {
                    const option = document.createElement('option');
                    option.value = prog.id;
                    option.textContent = Utils.escapeHtml(prog.name);
                    selectMonth.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Failed to load programs:', error);
        }
    },

    async loadSections(ayId = null) {
        try {
            const params = {};
            if (ayId) params.academic_year_id = ayId;
            const response = await Api.get('/academic/sections/', params);
            this.state.sections = response.results || response;

            const select = document.getElementById('sectionFilter');
            if (select) {
                select.innerHTML = '<option value="">All Sections</option>';

                this.state.sections.forEach(section => {
                    const option = document.createElement('option');
                    option.value = section.id;
                    // Format: PCMB-Year I-Section-A
                    const yearLabel = section.year_number ? `Year ${section.year_number === 1 ? 'I' : 'II'}` : '';
                    const sectionName = yearLabel
                        ? `${section.course_year_program || section.program_name}-${yearLabel}-Section-${section.name}`
                        : `${section.course_year_program || section.program_name}-Section-${section.name}`;
                    option.textContent = Utils.escapeHtml(sectionName);
                    select.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Failed to load sections:', error);
        }
    },

    changeDate(days) {
        // Prevent rapid double-clicks from advancing by multiple days
        if (this.state._dateChanging) return;
        this.state._dateChanging = true;
        setTimeout(() => { this.state._dateChanging = false; }, 400);

        const dateInput = document.getElementById('attendanceDate');
        if (dateInput && dateInput.value) {
            const [year, month, day] = dateInput.value.split('-').map(Number);
            // Use UTC throughout to avoid local timezone / DST shifts
            const ms = Date.UTC(year, month - 1, day);
            const newMs = ms + days * 24 * 60 * 60 * 1000;
            const d = new Date(newMs);
            const newYear = d.getUTCFullYear();
            const newMonth = String(d.getUTCMonth() + 1).padStart(2, '0');
            const newDay = String(d.getUTCDate()).padStart(2, '0');
            const newDateStr = `${newYear}-${newMonth}-${newDay}`;

            dateInput.value = newDateStr;
            this.state.selectedDate = newDateStr;
            this.loadDailySummary();
        }
    },

    async loadDailySummary() {
        const tbody = document.getElementById('dailyAttendanceBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading...</td></tr>';

        if (!this.state.selectedDate) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-warning">Please select a date</td></tr>';
            return;
        }

        try {
            const params = { date: this.state.selectedDate };

            if (this.state.selectedSection) {
                params.section_id = this.state.selectedSection;
            }

            if (this.state.selectedDepartment) {
                params.department_id = this.state.selectedDepartment;
            }

            if (this.state.selectedProgram) {
                params.program_id = this.state.selectedProgram;
            }

            if (this.state.selectedLanguage) {
                params.language = this.state.selectedLanguage;
            }

            const academicYearId = document.getElementById('academicYearFilter')?.value;
            if (academicYearId) {
                params.academic_year_id = academicYearId;
            }

            const response = await Api.get('/attendance/daily-summary/', params);
            this.state.studentsData = response.results || [];
            this.renderStudents();

            // Update stats
            this.updateStats(response);

        } catch (error) {
            console.error('Failed to load daily attendance:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load attendance data</td></tr>';
        }
    },

    renderStudents() {
        const table = document.querySelector('.table');
        const thead = table.querySelector('thead');
        const tbody = document.getElementById('dailyAttendanceBody');

        // A single status per student: the record most recently updated that
        // day (a later edit to `absent` therefore wins over an older session).
        thead.innerHTML = `
            <tr>
                <th style="width: 120px;">Student ID</th>
                <th style="width: 120px;">Roll Number</th>
                <th>Student Name</th>
                <th style="width: 100px;">Section</th>
                <th style="width: 100px;">Program</th>
                <th style="width: 140px;">Daily Status</th>
                <th style="width: 160px;">Overall Attendance</th>
            </tr>
        `;

        let students = this.state.studentsData;

        // Apply search filter
        if (this.state.searchQuery) {
            const query = this.state.searchQuery.toLowerCase();
            students = students.filter(s =>
                s.student_id.toLowerCase().includes(query) ||
                `${s.first_name} ${s.last_name}`.toLowerCase().includes(query) ||
                s.roll_number.toLowerCase().includes(query)
            );
        }

        if (students.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No students found</td></tr>';
            return;
        }

        tbody.innerHTML = students.map(student => {
            const overallPercentage = student.overall_percentage || 0;
            const overallColor = this.getPercentageColorClass(overallPercentage);

            return `
                <tr>
                    <td><code>${Utils.escapeHtml(student.student_id)}</code></td>
                    <td><strong>${Utils.escapeHtml(student.roll_number)}</strong></td>
                    <td>${Utils.escapeHtml(`${student.first_name} ${student.last_name}`.trim())}</td>
                    <td>${Utils.escapeHtml(student.section_name || '-')}</td>
                    <td>${Utils.escapeHtml(student.program_name || '-')}</td>
                    <td>${this.getDailyStatusBadge(student.daily_status)}</td>
                    <td>
                        <span style="font-weight: 600; color: ${overallColor};">${overallPercentage.toFixed(1)}%</span>
                        <small class="text-muted">(${student.overall_present}/${student.overall_total_classes})</small>
                    </td>
                </tr>
            `;
        }).join('');
    },

    getDailyStatusBadge(status) {
        const statusConfig = {
            'present': { class: 'success', icon: 'check', label: 'Present' },
            'absent': { class: 'danger', icon: 'times', label: 'Absent' },
            'leave': { class: 'warning', icon: 'clock', label: 'Leave' },
            'medical_leave': { class: 'info', icon: 'medkit', label: 'Medical Leave' },
            'late': { class: 'warning', icon: 'hourglass', label: 'Late' },
            'not_marked': { class: 'secondary', icon: 'minus', label: 'Not Marked' }
        };

        const config = statusConfig[status] || statusConfig['not_marked'];
        return `<span class="badge badge-${config.class}"><i class="fas fa-${config.icon}"></i> ${config.label}</span>`;
    },

    getPercentageColorClass(percentage) {
        if (percentage >= 85) return 'var(--success)';
        if (percentage >= 75) return 'var(--warning)';
        return 'var(--danger)';
    },

    updateStats(response) {
        const total = response.total_students || 0;
        const stats = response.stats;

        // The backend counts each subject-session record (a student with two
        // subjects that day contributes two entries), so the cards reflect
        // every session rather than one collapsed status per student.
        let present, absent, leave, notMarked;
        if (stats) {
            present = stats.present || 0;
            absent = stats.absent || 0;
            leave = stats.leave || 0;
            notMarked = stats.not_marked || 0;
        } else {
            const students = response.results || [];
            present = students.filter(s => s.daily_status === 'present').length;
            absent = students.filter(s => s.daily_status === 'absent').length;
            leave = students.filter(s => ['leave', 'medical_leave'].includes(s.daily_status)).length;
            notMarked = students.filter(s => s.daily_status === 'not_marked').length;
        }

        document.getElementById('statTotal').textContent = total;
        document.getElementById('statPresent').textContent = present;
        document.getElementById('statAbsent').textContent = absent;
        document.getElementById('statLeave').textContent = leave;
        document.getElementById('statNotMarked').textContent = notMarked;

        // Calculate attendance percentage for the day
        const markedCount = present + absent + leave;
        const dayPercentage = markedCount > 0 ? ((present / markedCount) * 100).toFixed(1) : 0;
        document.getElementById('statDayPercentage').textContent = dayPercentage + '%';
    },

    viewStudentDetail(studentId) {
        const student = this.state.studentsData.find(s => s.id == studentId);
        if (!student) return;

        // Remove existing modal if any
        const existingModal = document.getElementById('studentDetailModal');
        if (existingModal) {
            existingModal.remove();
        }

        // Single status for the selected date (most recently updated record).
        const statusBlock = `<p><strong>Daily Status (${this.state.selectedDate}):</strong> ${this.getDailyStatusBadge(student.daily_status)}</p>`;

        const modalHtml = `
            <div class="modal" id="studentDetailModal" style="display: none;">
                <div class="modal-content modal-content-lg">
                    <div class="modal-header">
                        <h3>Student Details</h3>
                        <button class="btn-close" onclick="document.getElementById('studentDetailModal').remove();">&times;</button>
                    </div>
                    <div class="modal-body">
                        <div class="row">
                            <div class="col-md-6">
                                <p><strong>Student ID:</strong> ${Utils.escapeHtml(student.student_id)}</p>
                                <p><strong>Roll Number:</strong> ${Utils.escapeHtml(student.roll_number)}</p>
                                <p><strong>Name:</strong> ${Utils.escapeHtml(`${student.first_name} ${student.last_name}`)}</p>
                                <p><strong>Section:</strong> ${Utils.escapeHtml(student.section_name || '-')}</p>
                            </div>
                            <div class="col-md-6">
                                <p><strong>Program:</strong> ${Utils.escapeHtml(student.program_name || '-')}</p>
                                ${statusBlock}
                                <p><strong>Overall Attendance:</strong> ${student.overall_percentage.toFixed(1)}%</p>
                            </div>
                        </div>
                        <hr>
                        <h6>Overall Attendance Summary</h6>
                        <div class="row text-center">
                            <div class="col-md-3">
                                <div class="stat-card bg-success">
                                    <h4>${student.overall_present}</h4>
                                    <small>Present</small>
                                </div>
                            </div>
                            <div class="col-md-3">
                                <div class="stat-card bg-danger">
                                    <h4>${student.overall_absent}</h4>
                                    <small>Absent</small>
                                </div>
                            </div>
                            <div class="col-md-3">
                                <div class="stat-card bg-warning">
                                    <h4>${student.overall_leave}</h4>
                                    <small>Leave</small>
                                </div>
                            </div>
                            <div class="col-md-3">
                                <div class="stat-card bg-info">
                                    <h4>${student.overall_total_classes}</h4>
                                    <small>Total Classes</small>
                                </div>
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="document.getElementById('studentDetailModal').remove();">Close</button>
                    </div>
                </div>
            </div>
        `;

        document.body.insertAdjacentHTML('beforeend', modalHtml);
        const modalElement = document.getElementById('studentDetailModal');
        modalElement.style.display = 'flex';
    },

    exportToCSV() {
        // Check if in monthly view
        if (this.state.viewMode === 'monthly') {
            this.exportMonthlyCSV();
            return;
        }

        // Daily view export
        if (!this.state.studentsData.length) {
            Utils.showToast('No data to export', 'warning');
            return;
        }

        // Single "Daily Status" column - the most recently updated record.
        const headers = ['Student ID', 'Roll Number', 'Name', 'Section', 'Program', 'Daily Status', 'Overall %', 'Present', 'Absent', 'Leave'];
        const rows = this.state.studentsData.map(s => {
            return [
                s.student_id,
                s.roll_number,
                `${s.first_name} ${s.last_name}`,
                s.section_name || '',
                s.program_name || '',
                s.daily_status,
                s.overall_percentage.toFixed(1) + '%',
                s.overall_present,
                s.overall_absent,
                s.overall_leave
            ];
        });

        let csvContent = headers.join(',') + '\n';
        rows.forEach(row => {
            csvContent += row.map(cell => `"${cell}"`).join(',') + '\n';
        });

        const blob = new Blob([csvContent], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `daily_attendance_${this.state.selectedDate}.csv`;
        a.click();
        window.URL.revokeObjectURL(url);

        Utils.showToast('CSV exported successfully', 'success');
    },

    exportMonthlyCSV() {
        if (!this.state.monthlyData || !this.state.monthlyData.results) {
            Utils.showToast('No monthly data to export', 'warning');
            return;
        }

        const data = this.state.monthlyData;
        const students = data.results;
        const daysInMonth = data.days_in_month || [];

        // Create header row with Student Name, Section, Day 1-31, Total
        const headers = ['Student Name', 'Section', ...daysInMonth.map(d => `Day ${d}`), 'Total Present/Total'];

        // Create rows for each student
        const rows = [];
        const uniqueStudents = new Map();

        // Deduplicate students by student_id
        students.forEach(student => {
            const key = student.student_id || student.id;
            if (!uniqueStudents.has(key)) {
                uniqueStudents.set(key, student);
            }
        });

        uniqueStudents.forEach(student => {
            const dailyAttendance = student.daily_attendance || {};
            const stats = student.month_stats || {};

            // Clean section name
            let sectionName = student.section_name || '-';
            if (sectionName && sectionName !== '-') {
                sectionName = sectionName.replace(/-\d+\s*Times?$/i, '').trim();
                if (sectionName.includes(',')) {
                    sectionName = sectionName.split(',')[0].trim();
                }
            }

            const row = [
                `${student.first_name} ${student.last_name}`.trim(),
                sectionName
            ];

            // Add attendance for each day
            daysInMonth.forEach(day => {
                const dateStr = `${data.year}-${String(parseInt(data.month)).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
                const status = dailyAttendance[dateStr] || 'not_marked';
                const statusSymbol = {
                    'present': 'P',
                    'absent': 'A',
                    'leave': 'L',
                    'medical_leave': 'M',
                    'late': '⚠',
                    'not_marked': '-'
                }[status] || '-';
                row.push(statusSymbol);
            });

            // Add total
            const totalPresent = stats.present || 0;
            const totalDays = stats.total_classes || 0;
            row.push(`${totalPresent}/${totalDays}`);

            rows.push(row);
        });

        // Build CSV content
        let csvContent = headers.join(',') + '\n';
        rows.forEach(row => {
            csvContent += row.map(cell => `"${cell}"`).join(',') + '\n';
        });

        // Download
        const blob = new Blob([csvContent], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        const monthName = data.month_name || data.month;
        a.download = `monthly_attendance_${monthName}_${data.year}.csv`;
        a.click();
        window.URL.revokeObjectURL(url);

        Utils.showToast('Monthly CSV exported successfully', 'success');
    },

    showDailyControls() {
        document.getElementById('dailyControls').style.display = 'block';
        document.getElementById('monthlyControls').style.display = 'none';
        document.getElementById('exportBtn').style.display = 'inline-block';
        document.getElementById('exportPdfBtn').style.display = 'none';
        const waBtnDaily = document.getElementById('sendMonthlyWhatsAppBtn');
        if (waBtnDaily) waBtnDaily.style.display = 'none';

        // Toggle table containers
        const dailyTableContainer = document.getElementById('dailyTableContainer');
        const monthlyTableContainer = document.getElementById('monthlyTableContainer');
        if (dailyTableContainer) dailyTableContainer.style.display = 'block';
        if (monthlyTableContainer) monthlyTableContainer.style.display = 'none';

        this.loadDailySummary();
    },

    showMonthlyControls() {
        console.log('showMonthlyControls called');
        document.getElementById('dailyControls').style.display = 'none';
        document.getElementById('monthlyControls').style.display = 'block';
        document.getElementById('exportBtn').style.display = 'inline-block';
        document.getElementById('exportPdfBtn').style.display = 'none';
        const waBtn = document.getElementById('sendMonthlyWhatsAppBtn');
        if (waBtn) waBtn.style.display = this.state.isStudent ? 'none' : 'inline-flex';

        // Toggle table containers
        const dailyTableContainer = document.getElementById('dailyTableContainer');
        const monthlyTableContainer = document.getElementById('monthlyTableContainer');
        if (dailyTableContainer) dailyTableContainer.style.display = 'none';
        if (monthlyTableContainer) monthlyTableContainer.style.display = 'block';

        // Sync academic year filter
        const dailyAcademicFilter = document.getElementById('academicYearFilter');
        const monthlyAcademicFilter = document.getElementById('academicYearFilterMonth');
        if (dailyAcademicFilter && monthlyAcademicFilter) {
            monthlyAcademicFilter.innerHTML = dailyAcademicFilter.innerHTML;
            monthlyAcademicFilter.value = dailyAcademicFilter.value;
        }

        // Sync section filter
        const dailySectionFilter = document.getElementById('sectionFilter');
        const monthlySectionFilter = document.getElementById('sectionFilterMonth');
        if (dailySectionFilter && monthlySectionFilter) {
            monthlySectionFilter.innerHTML = dailySectionFilter.innerHTML;
            monthlySectionFilter.value = dailySectionFilter.value;
        }

        // Sync language filter
        const dailyLanguageFilter = document.getElementById('languageFilter');
        const monthlyLanguageFilter = document.getElementById('languageFilterMonth');
        if (dailyLanguageFilter && monthlyLanguageFilter) {
            monthlyLanguageFilter.value = dailyLanguageFilter.value;
        }

        console.log('Initializing month/year selectors');
        this.initMonthYearSelectors();

        // Verify selectors are initialized
        const monthValue = document.getElementById('monthSelect')?.value;
        const yearValue = document.getElementById('yearSelect')?.value;
        console.log('Month:', monthValue, 'Year:', yearValue);

        if (monthValue && yearValue) {
            console.log('Calling loadMonthlyReport');
            this.loadMonthlyReport();
        } else {
            console.error('Month or year selector is not initialized');
        }
    },

    initMonthYearSelectors() {
        const monthSelect = document.getElementById('monthSelect');
        const yearSelect = document.getElementById('yearSelect');

        if (!monthSelect || !yearSelect) return;

        // Populate months
        const months = ['January', 'February', 'March', 'April', 'May', 'June',
                       'July', 'August', 'September', 'October', 'November', 'December'];
        monthSelect.innerHTML = months.map((m, i) => `<option value="${i + 1}">${m}</option>`).join('');

        // Set current month
        const now = new Date();
        monthSelect.value = now.getMonth() + 1;

        // Populate years (current year and 2 years back)
        const currentYear = now.getFullYear();
        yearSelect.innerHTML = '';
        for (let y = currentYear - 2; y <= currentYear + 1; y++) {
            const option = document.createElement('option');
            option.value = y;
            option.textContent = y;
            if (y === currentYear) option.selected = true;
            yearSelect.appendChild(option);
        }
    },

    async loadMonthlyReport() {
        if (this.state.viewMode !== 'monthly') return;

        const month = document.getElementById('monthSelect')?.value;
        const year = document.getElementById('yearSelect')?.value;

        if (!month || !year) return;

        // Show loading state
        const tbody = document.getElementById('dailyAttendanceBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading monthly report...</td></tr>';

        try {
            const params = { month, year };

            const sectionFilter = document.getElementById('sectionFilterMonth')?.value;
            if (sectionFilter) {
                params.section_id = sectionFilter;
            }

            const departmentFilter = document.getElementById('departmentFilterMonth')?.value;
            if (departmentFilter) {
                params.department_id = departmentFilter;
            }

            const programFilter = document.getElementById('programFilterMonth')?.value;
            if (programFilter) {
                params.program_id = programFilter;
            }

            const languageFilter = document.getElementById('languageFilterMonth')?.value;
            if (languageFilter) {
                params.language = languageFilter;
            }

            const academicYearId = document.getElementById('academicYearFilterMonth')?.value;
            if (academicYearId) {
                params.academic_year_id = academicYearId;
            }

            const response = await Api.get('/attendance/monthly-report/', params);

            this.state.monthlyData = response;
            this.renderMonthlyView(response);

        } catch (error) {
            console.error('Failed to load monthly report:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load monthly report</td></tr>';
            Utils.showToast('Failed to load monthly report: ' + error.message, 'danger');
        }
    },

    sendStudentMonthlyWhatsApp(studentId) {
        return this.sendMonthlyWhatsApp(false, studentId);
    },

    buildMonthlyNotifyParams() {
        const month = document.getElementById('monthSelect')?.value;
        const year = document.getElementById('yearSelect')?.value;
        if (!month || !year) {
            Utils.showToast('Select month and year first', 'warning');
            return null;
        }
        const params = { year: parseInt(year), month: parseInt(month) };

        const sectionFilter = document.getElementById('sectionFilterMonth')?.value;
        if (sectionFilter) params.section_id = sectionFilter;
        const departmentFilter = document.getElementById('departmentFilterMonth')?.value;
        if (departmentFilter) params.department_id = departmentFilter;
        const programFilter = document.getElementById('programFilterMonth')?.value;
        if (programFilter) params.program_id = programFilter;
        const academicYearId = document.getElementById('academicYearFilterMonth')?.value;
        if (academicYearId) params.academic_year_id = academicYearId;

        return params;
    },

    async sendMonthlyWhatsApp(bulk = true, studentId = null) {
        const baseParams = this.buildMonthlyNotifyParams();
        if (!baseParams) return;

        const btn = bulk ? document.getElementById('sendMonthlyWhatsAppBtn') : null;
        const original = btn ? btn.innerHTML : '';
        if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...'; }

        try {
            if (studentId) {
                const res = await Api.post('/attendance/monthly-report/notify/', { ...baseParams, student_id: studentId, force: true });
                const count = res?.count || 0;
                Utils.showToast(
                    count ? 'Attendance WhatsApp sent successfully.' : 'No attendance data for this student this month.',
                    count ? 'success' : 'warning'
                );
            } else {
                // Small batches keep each request well under the proxy timeout;
                // the endpoint is idempotent per month, so re-running (or a
                // retry) never double-sends a report.
                const batchSize = 5;
                let offset = 0;
                let totalSent = 0;
                let guard = 0;
                let completed = true;
                while (true) {
                    let res = null;
                    for (let attempt = 0; attempt < 2; attempt++) {
                        try {
                            res = await Api.post('/attendance/monthly-report/notify/', { ...baseParams, limit: batchSize, offset });
                            break;
                        } catch (err) {
                            if (attempt === 1) {
                                completed = false;
                                Utils.showToast(
                                    `Stopped after ${totalSent} student(s); a batch failed. Re-run to continue (reports already sent are skipped).`,
                                    'warning'
                                );
                            }
                        }
                    }
                    if (!res) break;
                    totalSent += res.count || 0;
                    if (btn) btn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Sending... (${totalSent})`;
                    if (res.done || res.next_offset == null) break;
                    offset = res.next_offset;
                    if (++guard > 1000) break;
                }
                if (completed) {
                    Utils.showToast(
                        totalSent ? `Attendance WhatsApp sent to ${totalSent} student(s).` : 'No attendance data for the selected month.',
                        totalSent ? 'success' : 'warning'
                    );
                }
            }
        } catch (error) {
            Utils.showToast('Failed to send attendance WhatsApp. ' + (error.data?.error || error.data?.detail || ''), 'danger');
        } finally {
            if (btn) { btn.disabled = false; btn.innerHTML = original || '<i class="fab fa-whatsapp"></i> Send WhatsApp (All)'; }
        }
    },

    renderMonthlyView(data) {
        console.log('renderMonthlyView called with data:', data);

        const thead = document.getElementById('monthlyTableHead');
        const tbody = document.getElementById('monthlyAttendanceBody');
        const students = data.results || [];
        const daysInMonth = data.days_in_month || [];

        console.log('Students:', students.length, 'Days:', daysInMonth.length);

        if (students.length === 0) {
            const totalCols = 2 + daysInMonth.length + 1 + (this.state.isStudent ? 0 : 1); // Name + Section + Days + Total (+ WhatsApp)
            if (thead) thead.innerHTML = '<tr><th>No Data</th></tr>';
            if (tbody) tbody.innerHTML = `<tr><td colspan="${totalCols}" class="text-center text-secondary">No students found for the selected month</td></tr>`;
            return;
        }

        // Create table headers with days - simplified version
        let headerHtml = `
            <tr>
                <th rowspan="2" style="min-width: 200px;">Student Name</th>
                <th rowspan="2" style="min-width: 100px;">Section</th>
        `;

        // Add day columns (just day numbers)
        daysInMonth.forEach(day => {
            headerHtml += `<th style="min-width: 32px; text-align: center; font-size: 11px;">${day}</th>`;
        });

        headerHtml += `
                <th rowspan="2" style="min-width: 80px;">Total</th>
        `;

        if (!this.state.isStudent) {
            headerHtml += `<th rowspan="2" style="min-width: 90px;">WhatsApp</th>`;
        }

        headerHtml += `</tr>`;

        // Update thead
        thead.innerHTML = headerHtml;

        // Create student rows - use a Map to prevent duplicates by student ID
        const uniqueStudents = new Map();
        students.forEach(student => {
            const key = student.student_id || student.id;
            if (!uniqueStudents.has(key)) {
                uniqueStudents.set(key, student);
            }
        });

        console.log('Unique students:', uniqueStudents.size);

        let rowsHtml = '';
        uniqueStudents.forEach(student => {
            const dailyAttendance = student.daily_attendance || {};
            const stats = student.month_stats || {};
            // Clean section name - remove any "Times", counts, or extra text
            let sectionName = student.section_name || '-';
            if (sectionName && sectionName !== '-') {
                // Remove patterns like "A-8 Times", "B-2 Times", etc.
                sectionName = sectionName.replace(/-\d+\s*Times?$/i, '').trim();
                // If multiple sections separated by comma, take first one
                if (sectionName.includes(',')) {
                    sectionName = sectionName.split(',')[0].trim();
                }
            }

            rowsHtml += `
                <tr>
                    <td>${Utils.escapeHtml(`${student.first_name} ${student.last_name}`.trim())}</td>
                    <td>${Utils.escapeHtml(sectionName)}</td>
            `;

            // Add daily status cells
            daysInMonth.forEach(day => {
                const dateStr = `${data.year}-${String(parseInt(data.month)).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
                const status = dailyAttendance[dateStr] || 'not_marked';
                const cellClass = this.getDailyCellClass(status);
                rowsHtml += `<td class="${cellClass}" style="text-align: center; padding: 4px;">${this.getStatusSymbol(status)}</td>`;
            });

            // Add summary columns - simplified to just Total (Present/Total)
            const totalPresent = stats.present || 0;
            const totalDays = stats.total_classes || 0;

            rowsHtml += `
                    <td style="text-align: center; font-weight: 600;">${totalPresent}/${totalDays}</td>
            `;

            if (!this.state.isStudent) {
                rowsHtml += `
                    <td style="text-align: center;">
                        <button class="btn btn-sm btn-whatsapp" title="Send attendance on WhatsApp"
                            onclick="DailyAttendanceSummary.sendStudentMonthlyWhatsApp(${student.id})">
                            <i class="fab fa-whatsapp"></i>
                        </button>
                    </td>
                `;
            }

            rowsHtml += `</tr>`;
        });

        console.log('Setting tbody HTML with', rowsHtml.length, 'characters');
        if (tbody) tbody.innerHTML = rowsHtml;

        console.log('Monthly view rendered with', daysInMonth.length, 'days');

        // Update stats for monthly view
        this.updateMonthlyStats(students, data);
    },

    getDailyCellClass(status) {
        const classes = {
            'present': 'bg-success-light',
            'absent': 'bg-danger-light',
            'leave': 'bg-warning-light',
            'medical_leave': 'bg-info-light',
            'late': 'bg-warning-light',
            'not_marked': ''
        };
        return classes[status] || '';
    },

    getStatusSymbol(status) {
        const symbols = {
            'present': 'P',
            'absent': 'A',
            'leave': 'L',
            'medical_leave': 'M',
            'late': '⚠',
            'not_marked': '-'
        };
        return symbols[status] || '-';
    },

    updateMonthlyStats(students, data) {
        const total = students.length || 0;
        let totalPresent = 0, totalAbsent = 0, totalLeave = 0, totalClasses = 0;

        students.forEach(student => {
            const stats = student.month_stats || {};
            totalPresent += stats.present || 0;
            totalAbsent += stats.absent || 0;
            totalLeave += stats.leave || 0;
            totalClasses += stats.total_classes || 0;
        });

        document.getElementById('statTotal').textContent = total;
        document.getElementById('statPresent').textContent = totalPresent;
        document.getElementById('statAbsent').textContent = totalAbsent;
        document.getElementById('statLeave').textContent = totalLeave;
        document.getElementById('statNotMarked').textContent = '-';

        const overallPercentage = totalClasses > 0 ? ((totalPresent / totalClasses) * 100).toFixed(1) : 0;
        document.getElementById('statDayPercentage').textContent = overallPercentage + '%';
    },

    async exportMonthlyPDF() {
        if (!this.state.monthlyData || !this.state.monthlyData.results) {
            Utils.showToast('No monthly data to export', 'warning');
            return;
        }

        const data = this.state.monthlyData;
        const students = data.results;
        const daysInMonth = data.days_in_month || [];

        try {
            const { jsPDF } = window.jspdf;
            const doc = new jsPDF('l', 'mm', 'a3'); // Landscape, A3 size

            // Add title
            const monthNames = ['January', 'February', 'March', 'April', 'May', 'June',
                               'July', 'August', 'September', 'October', 'November', 'December'];
            const monthName = monthNames[parseInt(data.month) - 1];

            doc.setFontSize(16);
            doc.text(`Monthly Attendance Report - ${monthName} ${data.year}`, 14, 15);

            // Add section filter if applied
            const sectionName = document.getElementById('sectionFilter')?.options[document.getElementById('sectionFilter')?.selectedIndex]?.text;
            if (sectionName && sectionName !== 'All Sections') {
                doc.setFontSize(11);
                doc.text(`Section: ${sectionName}`, 14, 22);
            }

            // Prepare table data
            const tableHeaders = ['Student ID', 'Roll No', 'Name', 'Section'];

            // Add date columns with DD/MM format
            daysInMonth.forEach(day => {
                const dateStr = `${String(day).padStart(2, '0')}/${String(parseInt(data.month)).padStart(2, '0')}`;
                tableHeaders.push(dateStr);
            });

            tableHeaders.push('Total', 'Present', 'Absent', 'Leave', '%');

            const tableRows = students.map(student => {
                const dailyAttendance = student.daily_attendance || {};
                const stats = student.month_stats || {};
                const percentage = stats.percentage || 0;

                const row = [
                    student.student_id,
                    student.roll_number,
                    `${student.first_name} ${student.last_name}`.trim(),
                    student.section_name || '-'
                ];

                // Add daily status
                daysInMonth.forEach(day => {
                    const dateStr = `${data.year}-${String(parseInt(data.month)).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
                    const status = dailyAttendance[dateStr] || 'not_marked';
                    row.push(this.getStatusSymbol(status));
                });

                // Add summary
                row.push(
                    stats.total_classes || 0,
                    stats.present || 0,
                    stats.absent || 0,
                    stats.leave || 0,
                    percentage.toFixed(1) + '%'
                );

                return row;
            });

            // Generate table
            doc.autoTable({
                head: [tableHeaders],
                body: tableRows,
                startY: 28,
                styles: {
                    fontSize: 7,
                    cellPadding: 2,
                    overflow: 'linebreak'
                },
                headStyles: {
                    fillColor: [66, 139, 202],
                    textColor: 255,
                    fontStyle: 'bold'
                },
                columnStyles: {
                    0: { cellWidth: 25 }, // Student ID
                    1: { cellWidth: 22 }, // Roll No
                    2: { cellWidth: 35 }, // Name
                    3: { cellWidth: 18 }  // Section
                },
                didParseCell: function(data) {
                    // Color code the status cells
                    if (data.section === 'head') return;

                    const cell = data.cell;
                    const colIndex = data.column.index;

                    // Day columns start at index 4 (after Student ID, Roll No, Name, Section)
                    if (colIndex >= 4 && colIndex < 4 + daysInMonth.length) {
                        const value = cell.text[0];
                        if (value === 'P') {
                            cell.styles.textColor = [34, 139, 34]; // Green
                            cell.styles.fontStyle = 'bold';
                        } else if (value === 'A') {
                            cell.styles.textColor = [220, 53, 69]; // Red
                            cell.styles.fontStyle = 'bold';
                        } else if (value === 'L' || value === 'M') {
                            cell.styles.textColor = [255, 193, 7]; // Yellow
                            cell.styles.fontStyle = 'bold';
                        }
                    }

                    // Color percentage column
                    if (colIndex === tableHeaders.length - 1) {
                        const value = parseFloat(cell.text[0]);
                        if (value >= 75) {
                            cell.styles.textColor = [34, 139, 34]; // Green
                        } else if (value >= 60) {
                            cell.styles.textColor = [255, 193, 7]; // Yellow
                        } else {
                            cell.styles.textColor = [220, 53, 69]; // Red
                        }
                        cell.styles.fontStyle = 'bold';
                    }
                }
            });

            // Add legend at bottom
            const finalY = doc.lastAutoTable.finalY + 10;
            doc.setFontSize(9);
            doc.text('Legend:', 14, finalY);
            doc.text('P = Present', 30, finalY);
            doc.text('A = Absent', 60, finalY);
            doc.text('L = Leave', 90, finalY);
            doc.text('M = Medical Leave', 120, finalY);
            doc.text('- = Not Marked', 175, finalY);

            // Add footer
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

            // Save PDF
            const fileName = `monthly_attendance_${monthName}_${data.year}.pdf`;
            doc.save(fileName);

            Utils.showToast('PDF exported successfully', 'success');

        } catch (error) {
            console.error('PDF export error:', error);
            Utils.showToast('Failed to export PDF: ' + error.message, 'danger');
        }
    }
};

// Initialize when DOM is ready
if (typeof document.addEventListener !== 'undefined') {
    document.addEventListener('DOMContentLoaded', () => {
        if (document.getElementById('dailyAttendanceBody')) {
            DailyAttendanceSummary.init();
        }
    });
}

// Fallback
if (document.getElementById('dailyAttendanceBody') && typeof DailyAttendanceSummary !== 'undefined') {
    DailyAttendanceSummary.init();
}
