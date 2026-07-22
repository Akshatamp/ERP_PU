const HallTickets = {
    state: {
        isStudent: false,
        studentId: null,
        examSchedules: [],
        tickets: []
    },

    init() {
        if (!Auth.requireAuth()) return;

        const user = Api.getUser();
        console.log('Current user:', user);
        console.log('User role:', user?.role);
        console.log('Auth.getRole():', Auth.getRole());
        console.log('Auth.hasRole("student"):', Auth.hasRole('student'));

        this.state.isStudent = Auth.hasRole('student');
        console.log('isStudent:', this.state.isStudent);

        if (this.state.isStudent && user?.student_profile?.id) {
            // Student view
            console.log('Loading student view');
            this.state.studentId = user.student_profile.id;
            this.loadStudentTickets();
        } else {
            // Admin/HOD view
            console.log('Loading admin view');
            const adminFilters = document.getElementById('adminFilters');
            const adminTableCard = document.getElementById('adminTableCard');
            if (adminFilters) adminFilters.style.display = 'flex';
            if (adminTableCard) adminTableCard.style.display = 'block';
            this.loadExamSchedules();
            this.loadAllAdminTickets();
        }

        this.bindEvents();
    },

    bindEvents() {
        console.log('Binding events...');

        const resetFilters = document.getElementById('resetFilters');
        if (resetFilters) {
            resetFilters.addEventListener('click', () => this.resetFilters());
        }

        const examScheduleFilter = document.getElementById('examScheduleFilter');
        if (examScheduleFilter) {
            examScheduleFilter.addEventListener('change', (e) => {
                console.log('Exam schedule filter changed:', e.target.value);
                if (e.target.value) {
                    this.loadAdminTickets(e.target.value);
                } else {
                    this.loadAllAdminTickets();
                }
            });
        }

        // View modal
        const viewModalClose = document.getElementById('viewModalClose');
        const closeViewBtn = document.getElementById('closeViewBtn');
        const viewModal = document.getElementById('viewModal');
        const printTicketBtn = document.getElementById('printTicketBtn');

        if (viewModalClose) {
            viewModalClose.addEventListener('click', () => this.closeViewModal());
        }
        if (closeViewBtn) {
            closeViewBtn.addEventListener('click', () => this.closeViewModal());
        }
        if (viewModal) {
            viewModal.addEventListener('click', (e) => {
                if (e.target.id === 'viewModal') this.closeViewModal();
            });
        }
        if (printTicketBtn) {
            printTicketBtn.addEventListener('click', () => this.printTicket());
        }
    },

    async loadExamSchedules() {
        try {
            // Load all schedules, not just 'scheduled' status
            const response = await Api.get('/examination/exam-schedules/');
            this.state.examSchedules = response.results || response;
            console.log('Exam schedules loaded:', this.state.examSchedules);

            const select = document.getElementById('examScheduleFilter');
            select.innerHTML = '<option value="">Select Exam Schedule</option>';

            this.state.examSchedules.forEach(schedule => {
                const option = document.createElement('option');
                option.value = schedule.id;
                const dateStr = schedule.exam_date ? Utils.formatDate(schedule.exam_date) : '';
                option.textContent = `${Utils.escapeHtml(schedule.subject_name || '')} - ${dateStr} - ${Utils.escapeHtml(schedule.section_name || '')}`;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load exam schedules:', error);
            const select = document.getElementById('examScheduleFilter');
            select.innerHTML = '<option value="">Failed to load schedules</option>';
            Utils.showToast('Failed to load exam schedules. Please try again.', 'danger');
        }
    },

    async loadAllAdminTickets() {
        console.log('Loading all admin tickets...');
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading all hall tickets...</td></tr>';

        try {
            const response = await Api.get('/examination/hall-tickets/');
            console.log('All tickets API response:', response);
            const tickets = response.results || response;
            console.log('All tickets found:', tickets);
            console.log('All tickets length:', tickets.length);

            if (tickets.length === 0) {
                tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No hall tickets found</td></tr>';
                return;
            }

            tbody.innerHTML = tickets.map(ticket => {
                return `
                    <tr>
                        <td><span class="badge badge-info">${Utils.escapeHtml(ticket.hall_ticket_number || 'N/A')}</span></td>
                        <td>${Utils.escapeHtml(ticket.student_id || '-')}</td>
                        <td>${Utils.escapeHtml(ticket.student_first_name + ' ' + ticket.student_last_name)}</td>
                        <td>${Utils.escapeHtml(ticket.subject_name || '-')}</td>
                        <td>${Utils.escapeHtml(ticket.seat_number || '-')}</td>
                        <td>${Utils.escapeHtml(ticket.classroom_number || '-')}</td>
                        <td>
                            <button class="btn btn-sm btn-secondary" onclick="HallTickets.viewTicketDetails('${ticket.id}')">
                                <i class="fas fa-eye"></i> View
                            </button>
                        </td>
                    </tr>
                `;
            }).join('');
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load tickets</td></tr>';
            console.error('Failed to load all tickets:', error);
        }
    },

    async loadStudentTickets() {
        const container = document.getElementById('studentTickets');
        container.innerHTML = '<div class="card" style="padding: 40px; text-align: center;"><i class="fas fa-spinner fa-spin" style="font-size: 32px;"></i><p style="margin-top: 16px;">Loading hall tickets...</p></div>';

        try {
            const response = await Api.get(`/examination/hall-tickets/?student=${this.state.studentId}`);
            this.state.tickets = response.results || response;

            if (this.state.tickets.length === 0) {
                container.innerHTML = `
                    <div class="card" style="padding: 40px; text-align: center;">
                        <i class="fas fa-inbox" style="font-size: 48px; color: var(--text-secondary); opacity: 0.5;"></i>
                        <p style="margin-top: 16px; color: var(--text-secondary);">No hall tickets available yet</p>
                        <p style="font-size: 13px; color: var(--text-secondary);">Hall tickets will be generated once exams are scheduled</p>
                    </div>
                `;
                return;
            }

            container.innerHTML = this.state.tickets.map(ticket => this.renderTicketCard(ticket)).join('');
        } catch (error) {
            container.innerHTML = '<div class="card" style="padding: 40px; text-align: center;"><p class="text-danger">Failed to load hall tickets</p></div>';
            console.error('Failed to load tickets:', error);
        }
    },

    renderTicketCard(ticket) {
        const user = Api.getUser();
        const ticketNumber = ticket.hall_ticket_number || 'N/A';
        const seatNumber = ticket.seat_number || 'N/A';

        return `
            <div class="hall-ticket-card">
                <span class="ht-ticket-number">Ticket: ${Utils.escapeHtml(ticketNumber)}</span>
                <div class="ht-header">
                    <h2>XYZ College of Engineering</h2>
                    <p style="margin-top: 8px;">Official Examination Hall Ticket</p>
                </div>
                <div class="ht-grid">
                    <div><strong>Student Name:</strong> ${Utils.escapeHtml(user.first_name + ' ' + user.last_name)}</div>
                    <div><strong>Roll Number:</strong> ${Utils.escapeHtml(user.student_profile?.student_id || user.username || '-')}</div>
                    <div><strong>Exam Type:</strong> ${Utils.escapeHtml(ticket.exam_type_name || '-')}</div>
                    <div><strong>Subject:</strong> ${Utils.escapeHtml(ticket.subject_code || '')} - ${Utils.escapeHtml(ticket.subject_name || '')}</div>
                    <div><strong>Date:</strong> ${ticket.exam_date ? Utils.formatDate(ticket.exam_date) : '-'}</div>
                    <div><strong>Time:</strong> ${ticket.start_time && ticket.end_time ? `${ticket.start_time} - ${ticket.end_time}` : '-'}</div>
                    <div><strong>Hall Ticket Number:</strong> ${Utils.escapeHtml(ticketNumber)}</div>
                    <div><strong>Seat Number:</strong> ${Utils.escapeHtml(seatNumber)}</div>
                    <div><strong>Room/Hall:</strong> ${Utils.escapeHtml(ticket.classroom_number || '-')}</div>
                    <div><strong>Section:</strong> ${Utils.escapeHtml(ticket.section_name || '-')}</div>
                    <div><strong>Signature:</strong> _________________</div>
                </div>
            </div>
        `;
    },

    async loadAdminTickets(scheduleId) {
        console.log('Loading admin tickets for schedule ID:', scheduleId);
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading...</td></tr>';

        try {
            const url = `/examination/hall-tickets/?exam_schedule=${scheduleId}`;
            console.log('Fetching tickets from:', url);
            const response = await Api.get(url);
            console.log('Full API response:', response);
            const tickets = response.results || response;
            console.log('Tickets found:', tickets);
            console.log('Tickets type:', typeof tickets);
            console.log('Tickets length:', tickets.length);

            if (tickets.length === 0) {
                console.log('No tickets found for this exam schedule');
                tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No hall tickets found for this exam</td></tr>';
                return;
            }

            console.log('Rendering', tickets.length, 'tickets');
            tbody.innerHTML = tickets.map(ticket => {
                return `
                    <tr>
                        <td><span class="badge badge-info">${Utils.escapeHtml(ticket.hall_ticket_number || 'N/A')}</span></td>
                        <td>${Utils.escapeHtml(ticket.student_id || '-')}</td>
                        <td>${Utils.escapeHtml(ticket.student_first_name + ' ' + ticket.student_last_name)}</td>
                        <td>${Utils.escapeHtml(ticket.subject_name || '-')}</td>
                        <td>${Utils.escapeHtml(ticket.seat_number || '-')}</td>
                        <td>${Utils.escapeHtml(ticket.classroom_number || '-')}</td>
                        <td>
                            <button class="btn btn-sm btn-secondary" onclick="HallTickets.viewTicketDetails('${ticket.id}')">
                                <i class="fas fa-eye"></i> View
                            </button>
                        </td>
                    </tr>
                `;
            }).join('');
            console.log('Tickets rendered successfully');
        } catch (error) {
            console.error('Failed to load tickets:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load tickets</td></tr>';
        }
    },

    clearAdminTable() {
        document.getElementById('tableBody').innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Select an exam schedule to view tickets</td></tr>';
    },

    async viewTicketDetails(ticketId) {
        try {
            const response = await Api.get(`/examination/hall-tickets/${ticketId}/`);
            const ticket = response;

            const modalBody = document.getElementById('viewModalBody');
            modalBody.innerHTML = this.renderTicketCard(ticket);

            document.getElementById('viewModal').classList.add('active');
        } catch (error) {
            Utils.showToast('Failed to load ticket details', 'danger');
            console.error('Failed to load ticket:', error);
        }
    },

    closeViewModal() {
        document.getElementById('viewModal').classList.remove('active');
    },

    printTicket() {
        const cleanup = () => document.body.classList.remove('printing-hall-ticket');
        document.body.classList.add('printing-hall-ticket');
        window.addEventListener('afterprint', cleanup, { once: true });
        window.print();
    },

    resetFilters() {
        document.getElementById('examScheduleFilter').value = '';
        this.loadAllAdminTickets();
    }
};
