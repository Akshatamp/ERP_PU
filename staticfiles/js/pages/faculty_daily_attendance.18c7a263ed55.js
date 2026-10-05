const FacultyDailyAttendance = {
    state: {
        todayAttendance: null,
        attendanceHistory: []
    },

    async init() {
        if (!Auth.requireAuth()) return;

        // Only faculty can access this page
        if (!Auth.hasRole('faculty')) {
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.setTodayDate();
        this.setDefaultDate();
        await this.loadTodayAttendance();
        await this.loadAttendanceHistory();
    },

    setDefaultDate() {
        const today = new Date();
        // Format date as YYYY-MM-DD using local timezone (not UTC)
        const formatDateLocal = (date) => {
            const year = date.getFullYear();
            const month = String(date.getMonth() + 1).padStart(2, '0');
            const day = String(date.getDate()).padStart(2, '0');
            return `${year}-${month}-${day}`;
        };
        const dateStr = formatDateLocal(today);
        const dateInput = document.getElementById('attendanceDate');
        if (dateInput) {
            dateInput.value = dateStr;
            // Restrict date selection to today only
            dateInput.min = dateStr;
            dateInput.max = dateStr;
        }
    },

    bindEvents() {
        const form = document.getElementById('attendanceForm');
        if (form) {
            form.addEventListener('submit', (e) => this.handleSubmit(e));
        }

        const cancelBtn = document.getElementById('cancelBtn');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', () => this.hideForm());
        }
    },

    setTodayDate() {
        const today = new Date();
        const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
        const dateStr = today.toLocaleDateString('en-US', options);
        const dateEl = document.getElementById('todayDate');
        if (dateEl) {
            dateEl.textContent = dateStr;
        }
    },

    async loadTodayAttendance() {
        const badgeEl = document.getElementById('attendanceStatusBadge');
        badgeEl.innerHTML = '<span class="text-secondary">Loading...</span>';

        try {
            const response = await Api.get('/attendance/faculty/daily-mark/');
            this.state.todayAttendance = response;
            this.renderTodayStatus();
        } catch (error) {
            badgeEl.innerHTML = '<span class="text-danger">Failed to load status</span>';
            console.error('Failed to load today attendance:', error);
        }
    },

    renderTodayStatus() {
        const badgeEl = document.getElementById('attendanceStatusBadge');
        const attendance = this.state.todayAttendance;

        if (!attendance || !attendance.marked) {
            badgeEl.innerHTML = `
                <div style="text-align: right;">
                    <span class="badge badge-warning" style="font-size: 14px;">Not Marked</span>
                    <button class="btn btn-primary" style="margin-left: 12px; margin-top: 8px;" onclick="FacultyDailyAttendance.showForm()">
                        Mark Attendance
                    </button>
                </div>
            `;
            return;
        }

        const statusColors = {
            'present': 'success'
        };

        const statusLabels = {
            'present': 'Present'
        };

        const colorClass = statusColors[attendance.status] || 'secondary';
        const statusLabel = statusLabels[attendance.status] || attendance.status;

        badgeEl.innerHTML = `
            <div style="text-align: right;">
                <span class="badge badge-${colorClass}" style="font-size: 14px;">${statusLabel}</span>
                <button class="btn btn-secondary" style="margin-left: 12px; margin-top: 8px;" onclick="FacultyDailyAttendance.showForm()">
                    Update
                </button>
            </div>
        `;
    },

    async loadAttendanceHistory() {
        const tbody = document.getElementById('attendanceHistoryBody');
        tbody.innerHTML = '<tr><td colspan="3" class="text-center text-secondary">Loading...</td></tr>';

        try {
            // Get current month start and end using local timezone
            const now = new Date();
            const year = now.getFullYear();
            const month = now.getMonth();

            // First day of current month (local time)
            const firstDay = new Date(year, month, 1);

            // Last day of current month (local time)
            const lastDay = new Date(year, month + 1, 0);

            // Format dates as YYYY-MM-DD using local timezone (not UTC)
            const formatDateLocal = (date) => {
                const year = date.getFullYear();
                const month = String(date.getMonth() + 1).padStart(2, '0');
                const day = String(date.getDate()).padStart(2, '0');
                return `${year}-${month}-${day}`;
            };

            const response = await Api.get('/attendance/faculty/daily-attendance/', {
                date_from: formatDateLocal(firstDay),
                date_to: formatDateLocal(lastDay)
            });

            this.state.attendanceHistory = response.results || response;
            this.renderHistory();
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="3" class="text-center text-danger">Failed to load history</td></tr>';
            console.error('Failed to load attendance history:', error);
        }
    },

    renderHistory() {
        const tbody = document.getElementById('attendanceHistoryBody');

        if (!this.state.attendanceHistory || this.state.attendanceHistory.length === 0) {
            tbody.innerHTML = '<tr><td colspan="3" class="text-center text-secondary">No attendance records found</td></tr>';
            return;
        }

        const statusColors = {
            'present': 'success'
        };

        const statusLabels = {
            'present': 'Present'
        };

        tbody.innerHTML = this.state.attendanceHistory.map(record => {
            const colorClass = statusColors[record.status] || 'secondary';
            const statusLabel = statusLabels[record.status] || record.status;

            return `
                <tr>
                    <td>${Utils.formatDate(record.date)}</td>
                    <td><span class="badge badge-${colorClass}">${statusLabel}</span></td>
                    <td>
                        <button class="btn btn-sm btn-secondary" onclick="FacultyDailyAttendance.editAttendance('${record.date}')" title="Edit">
                            <i class="fas fa-edit"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    showForm() {
        const formCard = document.getElementById('attendanceFormCard');
        formCard.style.display = 'block';

        // Set date to today
        this.setDefaultDate();
    },

    hideForm() {
        const formCard = document.getElementById('attendanceFormCard');
        formCard.style.display = 'none';
    },

    async handleSubmit(e) {
        e.preventDefault();
        const btn = document.getElementById('submitAttendance');
        const originalText = btn.textContent;
        btn.textContent = 'Submitting...';
        btn.disabled = true;

        try {
            const form = e.target;
            const formData = new FormData(form);
            const data = {
                date: formData.get('date'),
                status: 'present',
                time_in: formData.get('time_in') || null,
                time_out: formData.get('time_out') || null,
                remarks: formData.get('remarks') || ''
            };

            await Api.post('/attendance/faculty/daily-mark/', data);
            Utils.showToast('Attendance marked successfully', 'success');
            this.hideForm();
            form.reset();
            await this.loadTodayAttendance();
            await this.loadAttendanceHistory();
        } catch (error) {
            Utils.showToast(error.data?.detail || 'Failed to mark attendance', 'danger');
        } finally {
            btn.textContent = originalText;
            btn.disabled = false;
        }
    },

    editAttendance(date) {
        Utils.showToast('Editing past attendance is not supported', 'warning');
    }
};
