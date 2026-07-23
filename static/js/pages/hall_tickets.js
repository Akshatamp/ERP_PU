const HallTickets = {
    state: {
        isStudent: false,
        studentId: null,
        examSchedules: [],
        tickets: [],
        currentPage: 1,
        totalPages: 1,
        totalCount: 0,
        nextPage: null,
        previousPage: null,
        currentScheduleId: null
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
                    this.loadAdminTickets(e.target.value, 1);
                } else {
                    this.loadAllAdminTickets(1);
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

    async loadAllAdminTickets(page = 1) {
        console.log('Loading all admin tickets, page:', page);
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading all hall tickets...</td></tr>';

        try {
            const response = await Api.get(`/examination/hall-tickets/?page=${page}`);
            console.log('All tickets API response:', response);

            const tickets = response.results || response;
            this.state.currentPage = response.page || 1;
            this.state.totalPages = response.total_pages || 1;
            this.state.totalCount = response.count || 0;
            this.state.nextPage = response.next;
            this.state.previousPage = response.previous;
            this.state.currentScheduleId = null;

            console.log('All tickets found:', tickets.length);
            console.log('Pagination info:', {
                page: this.state.currentPage,
                totalPages: this.state.totalPages,
                count: this.state.totalCount
            });

            if (tickets.length === 0) {
                tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No hall tickets found</td></tr>';
                this.renderPagination();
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

            this.renderPagination();
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load tickets</td></tr>';
            console.error('Failed to load all tickets:', error);
        }
    },

    async loadStudentTickets(page = 1) {
        const container = document.getElementById('studentTickets');
        container.innerHTML = '<div class="card" style="padding: 40px; text-align: center;"><i class="fas fa-spinner fa-spin" style="font-size: 32px;"></i><p style="margin-top: 16px;">Loading hall tickets...</p></div>';

        try {
            const response = await Api.get(`/examination/hall-tickets/?student=${this.state.studentId}&page=${page}`);
            this.state.tickets = response.results || response;
            this.state.currentPage = response.page || 1;
            this.state.totalPages = response.total_pages || 1;
            this.state.totalCount = response.count || 0;
            this.state.nextPage = response.next;
            this.state.previousPage = response.previous;
            this.state.currentScheduleId = null;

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

            let html = this.state.tickets.map(ticket => this.renderTicketCard(ticket)).join('');

            // Add pagination for students
            if (this.state.totalPages > 1) {
                html += this.renderStudentPagination();
            }

            container.innerHTML = html;
        } catch (error) {
            container.innerHTML = '<div class="card" style="padding: 40px; text-align: center;"><p class="text-danger">Failed to load hall tickets</p></div>';
            console.error('Failed to load tickets:', error);
        }
    },

    renderStudentPagination() {
        const currentPage = this.state.currentPage;
        const totalPages = this.state.totalPages;

        let html = '<div class="pagination-wrapper" style="margin-top: 20px; display: flex; justify-content: center; gap: 8px; align-items: center;">';

        // Previous button
        if (this.state.previousPage) {
            html += `<button class="btn btn-sm btn-secondary" onclick="HallTickets.goToStudentPage(${currentPage - 1})">
                <i class="fas fa-chevron-left"></i> Previous
            </button>`;
        } else {
            html += `<button class="btn btn-sm btn-secondary" disabled>
                <i class="fas fa-chevron-left"></i> Previous
            </button>`;
        }

        // Page info
        html += `<span style="color: var(--text-secondary);">Page ${currentPage} of ${totalPages}</span>`;

        // Next button
        if (this.state.nextPage) {
            html += `<button class="btn btn-sm btn-secondary" onclick="HallTickets.goToStudentPage(${currentPage + 1})">
                Next <i class="fas fa-chevron-right"></i>
            </button>`;
        } else {
            html += `<button class="btn btn-sm btn-secondary" disabled>
                Next <i class="fas fa-chevron-right"></i>
            </button>`;
        }

        html += '</div>';
        return html;
    },

    goToStudentPage(page) {
        this.loadStudentTickets(page);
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
                    <div><strong>Student Name:</strong> ${Utils.escapeHtml(ticket.student_name || (ticket.student_first_name + ' ' + ticket.student_last_name))}</div>
                    <div><strong>Roll Number:</strong> ${Utils.escapeHtml(ticket.student_id || '-')}</div>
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

    async loadAdminTickets(scheduleId, page = 1) {
        console.log('Loading admin tickets for schedule ID:', scheduleId, 'page:', page);
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading...</td></tr>';

        try {
            const url = `/examination/hall-tickets/?exam_schedule=${scheduleId}&page=${page}`;
            console.log('Fetching tickets from:', url);
            const response = await Api.get(url);
            console.log('Full API response:', response);

            const tickets = response.results || response;
            this.state.currentPage = response.page || 1;
            this.state.totalPages = response.total_pages || 1;
            this.state.totalCount = response.count || 0;
            this.state.nextPage = response.next;
            this.state.previousPage = response.previous;
            this.state.currentScheduleId = scheduleId;

            console.log('Tickets found:', tickets.length);
            console.log('Pagination info:', {
                page: this.state.currentPage,
                totalPages: this.state.totalPages,
                count: this.state.totalCount
            });

            if (tickets.length === 0) {
                console.log('No tickets found for this exam schedule');
                tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No hall tickets found for this exam</td></tr>';
                this.renderPagination();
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
            this.renderPagination();
        } catch (error) {
            console.error('Failed to load tickets:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load tickets</td></tr>';
        }
    },

    clearAdminTable() {
        document.getElementById('tableBody').innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Select an exam schedule to view tickets</td></tr>';
        this.renderPagination();
    },

    renderPagination() {
        const paginationContainer = document.getElementById('paginationContainer');
        if (!paginationContainer) return;

        if (this.state.totalPages <= 1) {
            paginationContainer.innerHTML = '';
            return;
        }

        const currentPage = this.state.currentPage;
        const totalPages = this.state.totalPages;

        let paginationHTML = '<div class="pagination">';

        // Previous button
        if (this.state.previousPage) {
            paginationHTML += `<button class="btn btn-sm btn-secondary" onclick="HallTickets.goToPage(${currentPage - 1})">
                <i class="fas fa-chevron-left"></i> Previous
            </button>`;
        } else {
            paginationHTML += `<button class="btn btn-sm btn-secondary" disabled>
                <i class="fas fa-chevron-left"></i> Previous
            </button>`;
        }

        // Page numbers
        const maxVisiblePages = 5;
        let startPage = Math.max(1, currentPage - Math.floor(maxVisiblePages / 2));
        let endPage = Math.min(totalPages, startPage + maxVisiblePages - 1);

        if (endPage - startPage + 1 < maxVisiblePages) {
            startPage = Math.max(1, endPage - maxVisiblePages + 1);
        }

        if (startPage > 1) {
            paginationHTML += `<button class="btn btn-sm btn-secondary" onclick="HallTickets.goToPage(1)">1</button>`;
            if (startPage > 2) {
                paginationHTML += `<span class="pagination-ellipsis">...</span>`;
            }
        }

        for (let i = startPage; i <= endPage; i++) {
            if (i === currentPage) {
                paginationHTML += `<button class="btn btn-sm btn-primary active">${i}</button>`;
            } else {
                paginationHTML += `<button class="btn btn-sm btn-secondary" onclick="HallTickets.goToPage(${i})">${i}</button>`;
            }
        }

        if (endPage < totalPages) {
            if (endPage < totalPages - 1) {
                paginationHTML += `<span class="pagination-ellipsis">...</span>`;
            }
            paginationHTML += `<button class="btn btn-sm btn-secondary" onclick="HallTickets.goToPage(${totalPages})">${totalPages}</button>`;
        }

        // Next button
        if (this.state.nextPage) {
            paginationHTML += `<button class="btn btn-sm btn-secondary" onclick="HallTickets.goToPage(${currentPage + 1})">
                Next <i class="fas fa-chevron-right"></i>
            </button>`;
        } else {
            paginationHTML += `<button class="btn btn-sm btn-secondary" disabled>
                Next <i class="fas fa-chevron-right"></i>
            </button>`;
        }

        paginationHTML += `<span class="pagination-info">Page ${currentPage} of ${totalPages} (${this.state.totalCount} total)</span>`;
        paginationHTML += '</div>';

        paginationContainer.innerHTML = paginationHTML;
    },

    goToPage(page) {
        if (this.state.currentScheduleId) {
            this.loadAdminTickets(this.state.currentScheduleId, page);
        } else {
            this.loadAllAdminTickets(page);
        }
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
        this.loadAllAdminTickets(1);
    }
};
