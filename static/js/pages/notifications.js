const NotificationsPage = {
    state: {
        notifications: [],
        unreadCount: 0,
        editingId: null,
        page: 1,
        pageSize: 10,
        totalPages: 1,
        isLoading: false
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Show Create button for admins and HOD
        const createBtn = document.getElementById('createNotificationBtn');
        if (createBtn && Auth.hasAnyRole('super_admin', 'admin_staff', 'hod')) {
            createBtn.style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadNotifications();
    },

    bindEvents() {
        const createBtn = document.getElementById('createNotificationBtn');
        const markAllBtn = document.getElementById('markAllReadBtn');
        const typeFilter = document.getElementById('typeFilter');
        const priorityFilter = document.getElementById('priorityFilter');

        if (createBtn) {
            createBtn.addEventListener('click', () => this.openCreateModal());
        }
        if (markAllBtn) {
            markAllBtn.addEventListener('click', () => this.markAllAsRead());
        }
        if (typeFilter) {
            typeFilter.addEventListener('change', () => this.loadNotifications());
        }
        if (priorityFilter) {
            priorityFilter.addEventListener('change', () => this.loadNotifications());
        }

        const loadMoreBtn = document.getElementById('loadMoreBtn');
        if (loadMoreBtn) {
            loadMoreBtn.addEventListener('click', () => this.loadMore());
        }

        const detailModal = document.getElementById('notificationDetailModal');
        if (detailModal) {
            detailModal.addEventListener('click', (e) => {
                if (e.target === detailModal) this.closeDetailModal();
            });
            document.addEventListener('keydown', (e) => {
                if (e.key === 'Escape' && detailModal.classList.contains('active')) {
                    this.closeDetailModal();
                }
            });
        }
    },

    async loadNotifications(reset = true) {
        try {
            const params = {
                ordering: '-created_at',
                page_size: this.state.pageSize,
                page: reset ? 1 : this.state.page
            };
            const typeEl = document.getElementById('typeFilter');
            const priorityEl = document.getElementById('priorityFilter');
            const type = typeEl ? typeEl.value : '';
            const priority = priorityEl ? priorityEl.value : '';
            if (type) params.notification_type = type;
            if (priority) params.priority = priority;

            const response = await Api.get('/notifications/', params);
            const items = response.results || response;
            this.state.page = response.page || 1;
            this.state.totalPages = response.total_pages || 1;
            this.state.notifications = reset ? items : this.state.notifications.concat(items);
            this.state.unreadCount = this.state.notifications.filter(n => !n.is_read).length;

            // Also fetch the unread count from API for consistency
            await this.fetchUnreadCountFromAPI();

            this.renderNotifications();
            this.updateHeaderBadge();
            this.updateLoadMore();
        } catch (error) {
            console.error('Failed to load notifications:', error);
            this.showError();
        }
    },

    async loadMore() {
        if (this.state.isLoading || this.state.page >= this.state.totalPages) return;
        this.state.isLoading = true;
        this.updateLoadMore();
        try {
            this.state.page += 1;
            await this.loadNotifications(false);
        } finally {
            this.state.isLoading = false;
            this.updateLoadMore();
        }
    },

    updateLoadMore() {
        const container = document.getElementById('loadMoreContainer');
        const btn = document.getElementById('loadMoreBtn');
        if (!container || !btn) return;
        if (this.state.page < this.state.totalPages) {
            container.style.display = 'block';
            btn.disabled = this.state.isLoading;
            btn.innerHTML = this.state.isLoading
                ? '<i class="fas fa-spinner fa-spin"></i> Loading...'
                : '<i class="fas fa-sync-alt"></i> Load More';
        } else {
            container.style.display = 'none';
        }
    },

    async fetchUnreadCountFromAPI() {
        try {
            const response = await Api.get('/notifications/unread-count/');
            // Use the API count for consistency with dashboard badge
            this.state.unreadCount = response.count || 0;
        } catch (error) {
            console.error('Failed to fetch unread count from API:', error);
            // Fall back to local calculation
            this.state.unreadCount = this.state.notifications.filter(n => !n.is_read).length;
        }
    },

    renderNotifications() {
        const container = document.getElementById('notificationsList');
        const typeFilterEl = document.getElementById('typeFilter');
        const priorityFilterEl = document.getElementById('priorityFilter');
        const typeFilter = typeFilterEl ? typeFilterEl.value : '';
        const priorityFilter = priorityFilterEl ? priorityFilterEl.value : '';

        let filtered = this.state.notifications;
        if (typeFilter) {
            filtered = filtered.filter(n => n.notification_type === typeFilter);
        }
        if (priorityFilter) {
            filtered = filtered.filter(n => n.priority === priorityFilter);
        }

        if (!filtered || filtered.length === 0) {
            container.innerHTML = `
                <div class="notification-empty">
                    <i class="fas fa-bell-slash"></i>
                    <p>No notifications found</p>
                </div>
            `;
            return;
        }

        container.innerHTML = filtered.map(notif => {
            const iconClass = this.getIconClass(notif.notification_type);
            const timeAgo = this.getTimeAgo(notif.created_at);
            const canEdit = Auth.hasAnyRole('super_admin', 'admin_staff', 'principal');

            return `
                <div class="notification-item ${notif.is_read ? '' : 'unread'}" data-id="${notif.id}" onclick="NotificationsPage.handleClick('${notif.id}', ${notif.is_read})">
                    <div class="noti-icon">
                        <i class="fas ${iconClass}"></i>
                    </div>
                    <div class="noti-content">
                        <div class="noti-title">${Utils.escapeHtml(notif.title)}</div>
                        <div class="noti-message">${Utils.escapeHtml(notif.message || '')}</div>
                        <div class="noti-meta">
                            <span><i class="fas fa-clock"></i> ${timeAgo}</span>
                            <span>${this.getTypeBadge(notif.notification_type)}</span>
                            <span>${this.getPriorityBadge(notif.priority)}</span>
                        </div>
                    </div>
                    <div class="noti-actions">
                        ${canEdit ? `
                            <button class="btn btn-sm btn-primary" onclick="event.stopPropagation(); NotificationsPage.openModal(${notif.id})">
                                <i class="fas fa-edit"></i>
                            </button>
                            <button class="btn btn-sm btn-danger" onclick="event.stopPropagation(); NotificationsPage.handleDelete(${notif.id})">
                                <i class="fas fa-trash"></i>
                            </button>
                        ` : ''}
                        ${notif.attachment ? `
                            <a href="${notif.attachment}" class="noti-download" onclick="event.stopPropagation()">
                                <i class="fas fa-download"></i>
                            </a>
                        ` : ''}
                    </div>
                </div>
            `;
        }).join('');
    },

    getPriorityBadge(priority) {
        const badges = {
            'low': '<span class="badge badge-secondary">Low</span>',
            'medium': '<span class="badge badge-info">Medium</span>',
            'high': '<span class="badge badge-warning">High</span>',
            'urgent': '<span class="badge badge-danger">Urgent</span>'
        };
        return badges[priority] || `<span class="badge badge-secondary">${priority}</span>`;
    },

    async openModal(id = null) {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff', 'principal')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        // Use the create notification modal for both create and edit
        const modal = document.getElementById('createNotificationModal');
        const modalTitle = modal.querySelector('.modal-title');

        if (id) {
            // Load notification data for editing
            try {
                const notification = await Api.get(`/notifications/${id}/`);
                this.state.editingId = id;

                // Populate form with existing data using correct IDs
                document.getElementById('notifTitle').value = notification.title || '';
                document.getElementById('notifMessage').value = notification.message || '';
                document.getElementById('notifType').value = notification.notification_type || 'general';
                document.getElementById('notifPriority').value = notification.priority || 'medium';
                document.getElementById('notifGlobal').checked = notification.is_global || false;

                // Handle target roles
                const targetRolesGroup = document.getElementById('targetRolesGroup');
                const targetRolesSelect = document.getElementById('targetRoles');

                if (notification.is_global) {
                    targetRolesGroup.style.display = 'none';
                } else {
                    targetRolesGroup.style.display = 'block';
                    // Clear previous selections
                    Array.from(targetRolesSelect.options).forEach(opt => opt.selected = false);
                    // Select roles from notification
                    const targetRoles = notification.target_roles || [];
                    targetRoles.forEach(role => {
                        const option = Array.from(targetRolesSelect.options).find(opt => opt.value === role);
                        if (option) option.selected = true;
                    });
                }

                modalTitle.textContent = 'Edit Notification';
                document.getElementById('notifSubmitText').textContent = 'Update Notification';
                modal.classList.add('active');
            } catch (error) {
                console.error('Failed to load notification:', error);
                Utils.showToast('Failed to load notification data', 'danger');
                return;
            }
        } else {
            // Create new notification
            this.state.editingId = null;
            this.closeCreateModal(); // Reset form first
            modalTitle.textContent = 'Create Notification';
            document.getElementById('notifSubmitText').textContent = 'Send Notification';
            modal.classList.add('active');
        }
    },

    async handleDelete(id) {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff', 'principal')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        if (!confirm('Are you sure you want to delete this notification?')) {
            return;
        }

        try {
            await Api.delete(`/notifications/${id}/`);
            Utils.showToast('Notification deleted successfully', 'success');
            this.loadNotifications();
        } catch (error) {
            console.error('Failed to delete notification:', error);
            Utils.showToast('Failed to delete notification', 'danger');
        }
    },

    getIconClass(type) {
        const icons = {
            'announcement': 'fa-bullhorn',
            'exam': 'fa-file-alt',
            'fee': 'fa-rupee-sign',
            'result': 'fa-chart-line',
            'attendance': 'fa-calendar-check',
            'timetable': 'fa-clock',
            'leave': 'fa-user-clock',
            'payroll': 'fa-money-bill-wave',
            'assignment': 'fa-tasks',
            'general': 'fa-info-circle',
            'emergency': 'fa-exclamation-triangle',
            'event': 'fa-calendar-alt',
            'system': 'fa-cog'
        };
        return icons[type] || 'fa-bell';
    },

    getTypeBadge(type) {
        const badges = {
            'announcement': '<span class="badge badge-primary">Announcement</span>',
            'exam': '<span class="badge badge-warning">Exam</span>',
            'fee': '<span class="badge badge-success">Fee</span>',
            'result': '<span class="badge badge-info">Result</span>',
            'attendance': '<span class="badge badge-secondary">Attendance</span>',
            'timetable': '<span class="badge badge-info">Timetable</span>',
            'leave': '<span class="badge badge-warning">Leave</span>',
            'payroll': '<span class="badge badge-success">Payroll</span>',
            'assignment': '<span class="badge badge-warning">Assignment</span>',
            'general': '<span class="badge badge-secondary">General</span>',
            'emergency': '<span class="badge badge-danger">Emergency</span>',
            'event': '<span class="badge badge-info">Event</span>',
            'system': '<span class="badge badge-dark">System</span>'
        };
        return badges[type] || `<span class="badge badge-secondary">${type}</span>`;
    },

    async handleClick(id, isRead) {
        if (!isRead) {
            await this.markAsRead(id);
        }
        const notif = this.state.notifications.find(n => String(n.id) === String(id));
        this.openDetailModal(notif);
    },

    openDetailModal(notif) {
        if (!notif) return;
        this.state.currentDetailId = notif.id;
        const modal = document.getElementById('notificationDetailModal');
        document.getElementById('notifDetailTitle').textContent = notif.title || '';
        document.getElementById('notifDetailMessage').textContent = notif.message || '';
        document.getElementById('notifDetailBadges').innerHTML =
            `${this.getTypeBadge(notif.notification_type)} ${this.getPriorityBadge(notif.priority)}`;
        document.getElementById('notifDetailSender').innerHTML =
            `<i class="fas fa-user"></i> ${Utils.escapeHtml(notif.sent_by_name || 'System')}`;
        document.getElementById('notifDetailTime').innerHTML =
            `<i class="fas fa-clock"></i> ${this.getTimeAgo(notif.sent_at || notif.created_at)}`;

        const attachmentLink = document.getElementById('notifDetailAttachment');
        if (notif.attachment) {
            attachmentLink.href = notif.attachment;
            attachmentLink.style.display = 'inline-flex';
        } else {
            attachmentLink.removeAttribute('href');
            attachmentLink.style.display = 'none';
        }
        modal.classList.add('active');
    },

    async sendWhatsApp() {
        const id = this.state.currentDetailId;
        if (!id) {
            Utils.showToast('No notification selected', 'danger');
            return;
        }
        try {
            const btn = document.querySelector('#notificationDetailModal .btn-success');
            const originalText = btn.innerHTML;
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';

            const result = await Api.post(`/notifications/${id}/send-whatsapp/`, {});
            Utils.showToast(result.message || 'WhatsApp sent successfully', 'success');
            this.closeDetailModal();
        } catch (error) {
            console.error('WhatsApp send failed:', error);
            let errorMsg = 'Failed to send WhatsApp';
            if (error.data) {
                if (typeof error.data === 'string') errorMsg = error.data;
                else if (error.data.detail) errorMsg = error.data.detail;
                else if (error.data.message) errorMsg = error.data.message;
            }
            Utils.showToast(errorMsg, 'danger');
        } finally {
            const btn = document.querySelector('#notificationDetailModal .btn-success');
            if (btn) {
                btn.disabled = false;
                btn.innerHTML = '<i class="fab fa-whatsapp"></i> Send WhatsApp';
            }
        }
    },

    closeDetailModal() {
        const modal = document.getElementById('notificationDetailModal');
        if (modal) {
            modal.classList.remove('active');
        }
    },

    async markAsRead(id) {
        try {
            await Api.post(`/notifications/${id}/mark-read/`, {});

            // Update local state
            const notif = this.state.notifications.find(n => n.id === id);
            if (notif) {
                notif.is_read = true;
            }

            // Refresh count from API for consistency
            await this.fetchUnreadCountFromAPI();

            // Re-render
            this.renderNotifications();
            this.updateHeaderBadge();
        } catch (error) {
            console.error('Failed to mark notification as read:', error);
        }
    },

    async markAllAsRead() {
        if (this.state.notifications.length === 0) {
            Utils.showToast('No notifications to mark as read', 'info');
            return;
        }

        try {
            await Api.post('/notifications/mark-all-read/', {});

            // Reload from the server so read state reflects persisted data
            await this.loadNotifications();
            Utils.showToast('All notifications marked as read', 'success');
        } catch (error) {
            console.error('Failed to mark all as read:', error);
            Utils.showToast('Failed to mark all as read', 'danger');
        }
    },

    updateHeaderBadge() {
        const badge = document.getElementById('notificationBadge');
        if (badge) {
            badge.textContent = this.state.unreadCount;
            badge.style.display = this.state.unreadCount > 0 ? 'inline-block' : 'none';
        }
    },

    getTimeAgo(dateStr) {
        if (!dateStr) return '';

        const now = new Date();
        const date = new Date(dateStr);
        const diffMs = now - date;
        const diffMins = Math.floor(diffMs / 60000);
        const diffHours = Math.floor(diffMs / 3600000);
        const diffDays = Math.floor(diffMs / 86400000);

        if (diffMins < 1) return 'Just now';
        if (diffMins < 60) return `${diffMins} minute${diffMins > 1 ? 's' : ''} ago`;
        if (diffHours < 24) return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;
        if (diffDays < 7) return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;
        return Utils.formatDate(dateStr);
    },

    showError() {
        const container = document.getElementById('notificationsList');
        container.innerHTML = `
            <div class="notification-empty">
                <i class="fas fa-exclamation-circle"></i>
                <p>Failed to load notifications</p>
                <button class="btn btn-primary btn-sm mt-3" onclick="NotificationsPage.loadNotifications()">Retry</button>
            </div>
        `;
    },

    openCreateModal() {
        const modal = document.getElementById('createNotificationModal');
        modal.classList.add('active');
    },

    closeCreateModal() {
        const modal = document.getElementById('createNotificationModal');
        modal.classList.remove('active');
        document.getElementById('createNotificationForm').reset();
        document.getElementById('targetRolesGroup').style.display = 'none';
        this.state.editingId = null;
    },

    toggleTargetRoles(isGlobal) {
        const targetRolesGroup = document.getElementById('targetRolesGroup');
        targetRolesGroup.style.display = isGlobal ? 'none' : 'block';
    },

    async handleCreate(e) {
        e.preventDefault();

        const form = e.target;
        const submitBtn = form.querySelector('button[type="submit"]');
        const btnText = submitBtn.querySelector('.btn-text');
        const isEditing = !!this.state.editingId;

        // Collect form data
        const formData = new FormData();

        const title = document.getElementById('notifTitle').value.trim();
        const message = document.getElementById('notifMessage').value.trim();
        const notificationType = document.getElementById('notifType').value;
        const priority = document.getElementById('notifPriority').value;
        const isGlobal = document.getElementById('notifGlobal').checked;

        if (!title || !message || !notificationType) {
            Utils.showToast('Please fill all required fields', 'warning');
            return;
        }

        formData.append('title', title);
        formData.append('message', message);
        formData.append('notification_type', notificationType);
        formData.append('priority', priority);
        // Send boolean as string for FormData
        formData.append('is_global', isGlobal ? 'true' : 'false');

        // Add target roles if not global
        if (!isGlobal) {
            const targetRolesSelect = document.getElementById('targetRoles');
            const selectedRoles = Array.from(targetRolesSelect.selectedOptions).map(opt => opt.value);
            if (selectedRoles.length === 0) {
                Utils.showToast('Please select at least one target role', 'warning');
                return;
            }
            // Send as JSON string for JSONField
            formData.append('target_roles', JSON.stringify(selectedRoles));
        } else {
            // Send empty array for global notifications
            formData.append('target_roles', JSON.stringify([]));
        }

        // Always send empty arrays for other target fields
        formData.append('target_users', JSON.stringify([]));
        formData.append('target_departments', JSON.stringify([]));

        // Add attachment if provided
        const attachmentFile = document.getElementById('notifAttachment').files[0];
        if (attachmentFile) {
            formData.append('attachment', attachmentFile);
        }

        submitBtn.disabled = true;
        btnText.textContent = isEditing ? 'Updating...' : 'Sending...';

        try {
            if (isEditing) {
                // Update existing notification
                await Api.put(`/notifications/${this.state.editingId}/`, formData);
                Utils.showToast('Notification updated successfully', 'success');
            } else {
                // Create new notification
                await Api.post('/notifications/', formData);
                Utils.showToast('Notification created successfully', 'success');
            }
            this.closeCreateModal();
            this.loadNotifications();
        } catch (error) {
            console.error('Save error:', error);
            // Show more detailed error
            let errorMsg = isEditing ? 'Failed to update notification' : 'Failed to create notification';
            if (error.data) {
                if (typeof error.data === 'string') {
                    errorMsg = error.data;
                } else if (error.data.detail) {
                    errorMsg = error.data.detail;
                } else if (error.data.message) {
                    errorMsg = error.data.message;
                } else {
                    errorMsg = JSON.stringify(error.data);
                }
            }
            Utils.showToast(errorMsg, 'danger');
        } finally {
            submitBtn.disabled = false;
            btnText.textContent = isEditing ? 'Update Notification' : 'Send Notification';
        }
    }
};
