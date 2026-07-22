/**
 * Student Leaves Page - JavaScript Module
 * Handles student leave applications and faculty approvals
 */

const StudentLeaves = {
    state: {
        myLeaves: [],
        pendingApprovals: [],
        leaveStats: {},
        currentTab: 'all',
        currentUser: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        console.log('[StudentLeaves] Initializing for role:', role);

        this.state.currentUser = Api.getUser();

        // Show/hide sections based on role
        this.setupSections();

        this.setupEventListeners();
        this.loadInitialData();
    },

    setupSections() {
        const role = Auth.getRole();
        const studentSection = document.getElementById('studentLeaveSection');

        // Show student section for students
        if (role === 'student' && studentSection) {
            studentSection.style.display = 'block';
        }
    },

    setupEventListeners() {
        // Leave form submission
        const leaveForm = document.getElementById('leaveForm');
        if (leaveForm) {
            leaveForm.addEventListener('submit', (e) => this.submitLeave(e));
        }

        // Tab buttons for leave history
        const tabButtons = document.querySelectorAll('#leaveTabs .tab-btn');
        tabButtons.forEach(btn => {
            btn.addEventListener('click', (e) => {
                tabButtons.forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                this.state.currentTab = e.target.dataset.status;
                this.renderLeaveHistory();
            });
        });
    },

    async loadInitialData() {
        try {
            const role = Auth.getRole();

            // Load student's own leaves
            await this.loadMyLeaves();

            // Faculty/HOD can see pending approvals
            if (['faculty', 'hod', 'principal', 'super_admin'].includes(role)) {
                await this.loadPendingApprovals();
            }

            // Calculate stats for students
            if (role === 'student') {
                this.calculateLeaveStats();
            }
        } catch (error) {
            console.error('[StudentLeaves] Error loading initial data:', error);
        }
    },

    async loadMyLeaves() {
        try {
            const data = await Api.get('/student/leaves/');
            this.state.myLeaves = data.results || data || [];
            this.renderLeaveHistory();
        } catch (error) {
            console.error('[StudentLeaves] Error loading my leaves:', error);
            this.showError('Failed to load leave history');
        }
    },

    async loadPendingApprovals() {
        try {
            const data = await Api.get('/student/leaves/pending/');
            this.state.pendingApprovals = data.results || data || [];

            // Show approval section if there are pending requests
            const approvalSection = document.getElementById('approvalSection');
            if (approvalSection && this.state.pendingApprovals.length > 0) {
                approvalSection.style.display = 'block';
            }

            this.renderPendingApprovals();
        } catch (error) {
            console.error('[StudentLeaves] Error loading pending approvals:', error);
        }
    },

    calculateLeaveStats() {
        const leaves = this.state.myLeaves || [];
        const approved = leaves.filter(l => l.status === 'approved').reduce((sum, l) => sum + (l.total_days || 1), 0);
        const pending = leaves.filter(l => l.status === 'pending').reduce((sum, l) => sum + (l.total_days || 1), 0);
        const total = leaves.reduce((sum, l) => sum + (l.total_days || 1), 0);

        // Assuming a standard 20 days leave allowance per year
        const allowance = 20;
        const balance = allowance - approved;

        this.state.leaveStats = {
            total_leaves: total,
            approved: approved,
            pending: pending,
            balance: balance
        };
        this.renderLeaveStats();
    },

    renderLeaveStats() {
        const container = document.getElementById('leaveStats');
        if (!container) return;

        const stats = this.state.leaveStats;
        if (!stats) {
            container.innerHTML = '';
            return;
        }

        container.innerHTML = `
            <div class="stat-card">
                <div class="stat-value">${stats.total_leaves || 0}</div>
                <div class="stat-label">Total Leaves</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${stats.approved || 0}</div>
                <div class="stat-label">Approved</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${stats.pending || 0}</div>
                <div class="stat-label">Pending</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${stats.balance || 0}</div>
                <div class="stat-label">Balance</div>
            </div>
        `;
    },

    renderLeaveHistory() {
        const tbody = document.getElementById('leaveHistoryBody');
        if (!tbody) return;

        let leaves = this.state.myLeaves;

        // Filter by tab
        if (this.state.currentTab !== 'all') {
            leaves = leaves.filter(l => l.status === this.state.currentTab);
        }

        if (leaves.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center">No leave applications found</td></tr>';
            return;
        }

        tbody.innerHTML = leaves.map(leave => `
            <tr>
                <td>${this.formatDate(leave.applied_at || leave.created_at)}</td>
                <td>${this.formatLeaveType(leave.leave_type)}</td>
                <td>${this.formatDate(leave.from_date)} - ${this.formatDate(leave.to_date)}</td>
                <td>${leave.total_days || 1}</td>
                <td><span class="status-badge status-${leave.status}">${this.capitalize(leave.status)}</span></td>
                <td>
                    ${leave.status === 'pending' ? `
                        <button class="btn btn-sm btn-danger" onclick="StudentLeaves.cancelLeave(${leave.id})">
                            Cancel
                        </button>
                    ` : '-'}
                </td>
            </tr>
        `).join('');
    },

    renderPendingApprovals() {
        const tbody = document.getElementById('approvalBody');
        if (!tbody) return;

        const approvals = this.state.pendingApprovals;

        if (approvals.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center">No pending approvals</td></tr>';
            return;
        }

        tbody.innerHTML = approvals.map(leave => `
            <tr>
                <td>${leave.student_name || leave.student?.name || 'N/A'}</td>
                <td>${leave.student_id || leave.student?.student_id || 'N/A'}</td>
                <td>${leave.section_name || leave.section?.name || 'N/A'}</td>
                <td>${this.formatLeaveType(leave.leave_type)}</td>
                <td>${this.formatDate(leave.from_date)} - ${this.formatDate(leave.to_date)}</td>
                <td>${leave.total_days || 1}</td>
                <td>${leave.reason || '-'}</td>
                <td>
                    <button class="btn btn-sm btn-success" onclick="StudentLeaves.approveLeave(${leave.id})">Approve</button>
                    <button class="btn btn-sm btn-danger" onclick="StudentLeaves.rejectLeave(${leave.id})">Reject</button>
                </td>
            </tr>
        `).join('');
    },

    async submitLeave(event) {
        event.preventDefault();
        const form = event.target;

        const formData = new FormData(form);
        const leaveData = {
            leave_type: formData.get('leave_type'),
            from_date: formData.get('from_date'),
            to_date: formData.get('to_date'),
            reason: formData.get('reason'),
            contact_number: formData.get('contact_number'),
            address_during_leave: formData.get('address_during_leave')
        };

        // Add document if provided
        const document = formData.get('document');
        if (document && document.size > 0) {
            leaveData.document = document;
        }

        try {
            await Api.post('/student/leaves/', leaveData);
            this.showSuccess('Leave application submitted successfully!');
            form.reset();
            await this.loadMyLeaves();
            if (Auth.getRole() === 'student') {
                this.calculateLeaveStats();
            }
        } catch (error) {
            console.error('[StudentLeaves] Error submitting leave:', error);
            this.showError(error.data?.detail || 'Failed to submit leave application');
        }
    },

    async approveLeave(id) {
        if (!confirm('Are you sure you want to approve this leave?')) return;

        try {
            await Api.patch(`/student/leaves/${id}/approve/`, {});
            this.showSuccess('Leave approved successfully!');
            this.loadPendingApprovals();
            this.loadMyLeaves();
        } catch (error) {
            console.error('[StudentLeaves] Error approving leave:', error);
            this.showError(error.data?.detail || 'Failed to approve leave');
        }
    },

    async rejectLeave(id) {
        const reason = prompt('Please enter rejection reason:');
        if (!reason) return;

        try {
            await Api.patch(`/student/leaves/${id}/reject/`, { rejection_reason: reason });
            this.showSuccess('Leave rejected successfully!');
            this.loadPendingApprovals();
            this.loadMyLeaves();
        } catch (error) {
            console.error('[StudentLeaves] Error rejecting leave:', error);
            this.showError(error.data?.detail || 'Failed to reject leave');
        }
    },

    async cancelLeave(id) {
        if (!confirm('Are you sure you want to cancel this leave application?')) return;

        try {
            await Api.delete(`/student/leaves/${id}/`);
            this.showSuccess('Leave application cancelled successfully!');
            this.loadMyLeaves();
            if (Auth.getRole() === 'student') {
                this.loadLeaveStats();
            }
        } catch (error) {
            console.error('[StudentLeaves] Error cancelling leave:', error);
            this.showError(error.data?.detail || 'Failed to cancel leave application');
        }
    },

    formatDate(dateStr) {
        if (!dateStr) return '-';
        const date = new Date(dateStr);
        return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
    },

    formatLeaveType(type) {
        const types = {
            'sick': 'Sick Leave',
            'personal': 'Personal Leave',
            'emergency': 'Emergency Leave',
            'medical': 'Medical Leave',
            'other': 'Other'
        };
        return types[type] || this.capitalize(type);
    },

    capitalize(str) {
        if (!str) return '';
        return str.charAt(0).toUpperCase() + str.slice(1);
    },

    showSuccess(message) {
        this.showNotification(message, 'success');
    },

    showError(message) {
        this.showNotification(message, 'error');
    },

    showNotification(message, type = 'info') {
        // Simple alert for now - can be enhanced with proper notifications
        alert(message);
    }
};

// Make StudentLeaves available globally for onclick handlers
window.StudentLeaves = StudentLeaves;
