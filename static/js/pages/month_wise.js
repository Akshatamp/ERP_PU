const MonthWiseAttendance = {

    state: {

        isStudent: false,

        studentId: null,

        studentName: null,

        currentMonth: null,

        currentYear: null,

        attendanceData: {}, // date -> status

        academicYears: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        const user = Api.getUser();

        this.state.isStudent = Auth.hasRole('student');



        // Set current month and year

        const now = new Date();

        this.state.currentMonth = now.getMonth() + 1; // 1-12

        this.state.currentYear = now.getFullYear();



        // Set dropdowns to current month/year

        document.getElementById('monthSelect').value = this.state.currentMonth;

        document.getElementById('yearSelect').value = this.state.currentYear;



        if (this.state.isStudent && user?.student_profile?.id) {

            this.state.studentId = user.student_profile.id;

            this.state.studentName = user.first_name + ' ' + user.last_name;

            this.showCalendar();

            this.loadAttendance();

        } else {

            this.setupSearch();

        }



        this.loadAcademicYears();

        this.bindEvents();

    },



    bindEvents() {

        // Month/Year change

        document.getElementById('monthSelect').addEventListener('change', (e) => {

            this.state.currentMonth = parseInt(e.target.value);

            if (this.state.studentId) {

                this.loadAttendance();

            }

        });



        document.getElementById('yearSelect').addEventListener('change', (e) => {

            this.state.currentYear = parseInt(e.target.value);

            if (this.state.studentId) {

                this.loadAttendance();

            }

        });



        // Academic Year change (optional filter)

        document.getElementById('academicYearFilter').addEventListener('change', () => {

            if (this.state.studentId) {

                this.loadAttendance();

            }

        });



        // Reset button
        document.getElementById('resetBtn').addEventListener('click', () => this.reset());


        document.getElementById('sendMonthlyWhatsAppBtn').addEventListener('click', () => this.sendMonthlyWhatsApp());


        // Navigation buttons

        document.getElementById('prevMonthBtn').addEventListener('click', () => this.navigateMonth(-1));

        document.getElementById('nextMonthBtn').addEventListener('click', () => this.navigateMonth(1));

    },



    setupSearch() {

        const searchInput = document.getElementById('studentSearch');

        const resultsBox = document.getElementById('studentSearchResults');



        searchInput.addEventListener('input', Utils.debounce((e) => {

            const query = e.target.value.trim();

            if (query.length < 2) {

                resultsBox.classList.remove('show');

                return;

            }

            this.searchStudents(query);

        }, 300));



        searchInput.addEventListener('focus', () => {

            if (searchInput.value.trim().length >= 2) {

                resultsBox.classList.add('show');

            }

        });



        document.addEventListener('click', (e) => {

            if (!e.target.closest('.student-search-wrapper')) {

                resultsBox.classList.remove('show');

            }

        });

    },



    async searchStudents(query) {

        try {

            const response = await Api.get(`/student/students/?search=${query}&is_active=true`);

            const students = response.results || response;

            this.renderSearchResults(students);

        } catch (error) {

            console.error('Search failed:', error);

        }

    },



    renderSearchResults(students) {

        const resultsBox = document.getElementById('studentSearchResults');



        if (students.length === 0) {

            resultsBox.innerHTML = '<div class="student-search-result-item">No students found</div>';

        } else {

            resultsBox.innerHTML = students.map(student => `

                <div class="student-search-result-item" onclick="MonthWiseAttendance.selectStudent('${student.id}', '${Utils.escapeHtml(student.first_name)} ${Utils.escapeHtml(student.last_name)}')">

                    <div style="display: flex; align-items: center; gap: 10px;">

                        <div class="user-avatar-sm">${Utils.escapeHtml((student.first_name?.[0] || '') + (student.last_name?.[0] || ''))}</div>

                        <div>

                            <div class="font-weight-bold">${Utils.escapeHtml(student.first_name + ' ' + student.last_name)}</div>

                            <div class="text-secondary" style="font-size: 12px;">

                                ${Utils.escapeHtml(student.student_id || '')} ${student.username ? '• @' + Utils.escapeHtml(student.username) : ''}

                            </div>

                        </div>

                    </div>

                </div>

            `).join('');

        }



        resultsBox.classList.add('show');

    },



    selectStudent(studentId, name) {

        this.state.studentId = studentId;

        this.state.studentName = name;

        document.getElementById('selectedStudentId').value = studentId;

        document.getElementById('studentSearch').value = name;

        document.getElementById('studentSearchResults').classList.remove('show');



        this.showCalendar();

        this.loadAttendance();

        // Show Send Monthly Attendance WhatsApp button for faculty/admin

        const btn = document.getElementById('sendMonthlyWhatsAppBtn');

        if (btn) btn.style.display = 'inline-flex';

    },



    showCalendar() {

        document.getElementById('searchPrompt').style.display = 'none';

        document.getElementById('calendarContainer').style.display = 'block';

        this.updateCalendarTitle();

    },



    updateCalendarTitle() {

        const monthNames = ['January', 'February', 'March', 'April', 'May', 'June',

            'July', 'August', 'September', 'October', 'November', 'December'];

        document.getElementById('calendarTitle').textContent =

            `${monthNames[this.state.currentMonth - 1]} ${this.state.currentYear}`;

    },



    async loadAttendance() {

        if (!this.state.studentId) return;



        try {

            const params = {

                student_id: this.state.studentId,

                month: this.state.currentMonth,

                year: this.state.currentYear

            };



            const academicYearId = document.getElementById('academicYearFilter').value;

            if (academicYearId) {

                params.academic_year_id = academicYearId;

            }



            const response = await Api.get('/attendance/month-wise/', params);

            this.state.attendanceData = response || {};



            this.renderCalendar();

            this.updateStats();

        } catch (error) {

            console.error('Failed to load attendance:', error);

            this.state.attendanceData = {};

            this.renderCalendar();

        }

    },



    renderCalendar() {

        const grid = document.getElementById('calendarGrid');



        // Get days in month

        const daysInMonth = new Date(this.state.currentYear, this.state.currentMonth, 0).getDate();



        // Get first day of month (0 = Sunday)

        const firstDay = new Date(this.state.currentYear, this.state.currentMonth - 1, 1).getDay();



        const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',

            'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];



        // Keep the headers, remove existing cells

        const headers = Array.from(grid.querySelectorAll('.calendar-day-header'));

        grid.innerHTML = '';

        headers.forEach(h => grid.appendChild(h));



        // Add empty cells for offset

        for (let i = 0; i < firstDay; i++) {

            const emptyCell = document.createElement('div');

            emptyCell.className = 'calendar-cell empty';

            grid.appendChild(emptyCell);

        }



        // Add day cells

        for (let day = 1; day <= daysInMonth; day++) {

            const cell = document.createElement('div');

            cell.className = 'calendar-cell';



            // Format date as YYYY-MM-DD

            const dateKey = `${this.state.currentYear}-${String(this.state.currentMonth).padStart(2, '0')}-${String(day).padStart(2, '0')}`;

            const status = this.state.attendanceData[dateKey];



            let statusHtml = '';

            if (status) {

                const statusClass = this.getStatusClass(status);

                const statusLetter = this.getStatusLetter(status);

                statusHtml = `<div class="cal-status ${statusClass}">${statusLetter}</div>`;

            }



            cell.innerHTML = `

                <div class="calendar-date">${day}</div>

                ${statusHtml}

            `;

            grid.appendChild(cell);

        }

    },



    getStatusClass(status) {

        const classMap = {

            'present': 'cal-present',

            'absent': 'cal-absent',

            'late': 'cal-late',

            'leave': 'cal-leave',

            'medical_leave': 'cal-medical_leave'

        };

        return classMap[status] || '';

    },



    getStatusLetter(status) {

        const letterMap = {

            'present': 'P',

            'absent': 'A',

            'late': 'L',

            'leave': 'LV',

            'medical_leave': 'ML'

        };

        return letterMap[status] || '';

    },



    updateStats() {

        let present = 0, absent = 0, late = 0, leave = 0, medical = 0;



        Object.values(this.state.attendanceData).forEach(status => {

            switch (status) {

                case 'present': present++; break;

                case 'absent': absent++; break;

                case 'late': late++; break;

                case 'leave': leave++; break;

                case 'medical_leave': medical++; break;

            }

        });



        document.getElementById('presentCount').textContent = present;

        document.getElementById('absentCount').textContent = absent;

        document.getElementById('lateCount').textContent = late;

        document.getElementById('leaveCount').textContent = leave;

        document.getElementById('medicalCount').textContent = medical;

    },



    navigateMonth(direction) {

        this.state.currentMonth += direction;



        if (this.state.currentMonth > 12) {

            this.state.currentMonth = 1;

            this.state.currentYear++;

        } else if (this.state.currentMonth < 1) {

            this.state.currentMonth = 12;

            this.state.currentYear--;

        }



        // Update dropdowns

        document.getElementById('monthSelect').value = this.state.currentMonth;

        document.getElementById('yearSelect').value = this.state.currentYear;



        this.updateCalendarTitle();

        if (this.state.studentId) {

            this.loadAttendance();

        }

    },



    async loadAcademicYears() {

        try {

            const response = await Api.get('/academic/academic-years/');

            this.state.academicYears = response.results || response;



            const select = document.getElementById('academicYearFilter');

            select.innerHTML = '<option value="">Academic Year</option>';



            this.state.academicYears.forEach(year => {

                const option = document.createElement('option');

                option.value = year.id;

                option.textContent = Utils.escapeHtml(year.year);

                select.appendChild(option);

            });



            // Do NOT auto-select a current academic year: the backend now

            // defaults to the student's own section year (where attendance is

            // actually recorded), which may differ from the flagged current year.

            // Users can still filter explicitly.

        } catch (error) {

            console.error('Failed to load academic years:', error);

        }

    },



    reset() {

        document.getElementById('studentSearch').value = '';

        document.getElementById('selectedStudentId').value = '';

        document.getElementById('studentSearchResults').classList.remove('show');

        document.getElementById('calendarContainer').style.display = 'none';

        document.getElementById('searchPrompt').style.display = 'block';



        // Reset to current month

        const now = new Date();

        this.state.currentMonth = now.getMonth() + 1;

        this.state.currentYear = now.getFullYear();

        document.getElementById('monthSelect').value = this.state.currentMonth;

        document.getElementById('yearSelect').value = this.state.currentYear;

        this.updateCalendarTitle();



        // Clear data

        this.state.studentId = null;

        this.state.studentName = null;

        const whatsappBtn = document.getElementById('sendMonthlyWhatsAppBtn');

        if (whatsappBtn) whatsappBtn.style.display = 'none';

        this.state.attendanceData = {};



        // Reset stats

        document.getElementById('presentCount').textContent = '0';

        document.getElementById('absentCount').textContent = '0';

        document.getElementById('lateCount').textContent = '0';

        document.getElementById('leaveCount').textContent = '0';

        document.getElementById('medicalCount').textContent = '0';



        // If student, reload their data

        if (this.state.isStudent) {

            const user = Api.getUser();

            if (user?.student_profile?.id) {

                this.state.studentId = user.student_profile.id;

                this.state.studentName = user.first_name + ' ' + user.last_name;

                this.showCalendar();

                this.loadAttendance();

            }

        }

    },

    async sendMonthlyWhatsApp() {

        if (!this.state.studentId) {

            Utils.showToast('Please select a student first', 'warning');

            return;

        }

        const month = parseInt(document.getElementById('monthSelect').value);

        const year = parseInt(document.getElementById('yearSelect').value);

        try {

            const btn = document.getElementById('sendMonthlyWhatsAppBtn');

            const original = btn.innerHTML;

            btn.disabled = true;

            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';

            const result = await Api.post('/api/attendance/monthly-report/notify/', {

                student_id: this.state.studentId,

                month: month,

                year: year

            });

            Utils.showToast(result.message || 'Monthly attendance WhatsApp sent successfully', 'success');

            btn.innerHTML = original;

            btn.disabled = false;

        } catch (error) {

            console.error('Monthly attendance WhatsApp failed:', error);

            let errorMsg = 'Failed to send WhatsApp';

            if (error.data) {

                if (typeof error.data === 'string') errorMsg = error.data;

                else if (error.data.detail) errorMsg = error.data.detail;

                else if (error.data.message) errorMsg = error.data.message;

            }

            Utils.showToast(errorMsg, 'danger');

            const btn = document.getElementById('sendMonthlyWhatsAppBtn');

            if (btn) {

                btn.disabled = false;

                btn.innerHTML = '<i class="fab fa-whatsapp"></i><span>Send Monthly Attendance WhatsApp</span>';

            }

        }

    },

};

