const NotificationsPage = {
    state: {
        notifications: [],
        unreadCount: 0,
        editingId: null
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
            typeFilter.addEventListener('change', () => this.renderNotifications());
        }
        if (priorityFilter) {
            priorityFilter.addEventListener('change', () => this.renderNotifications());
        }
    },

    async loadNotifications() {
        try {
            const response = await Api.get('/notifications/', { ordering: '-created_at' });
            this.state.notifications = response.results || response;
            this.state.unreadCount = this.state.notifications.filter(n => !n.is_read).length;

            // Also fetch the unread count from API for consistency
            await this.fetchUnreadCountFromAPI();

            this.renderNotifications();
            this.updateHeaderBadge();
        } catch (error) {
            console.error('Failed to load notifications:', error);
            this.showError();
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
                <div class="notification-item ${notif.is_read ? '' : 'unread'}" data-id="${notif.id}" onclick="Notifications.handleClick('${notif.id}', ${notif.is_read})">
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

        this.state.editingId = id;
        const modal = document.getElementById('notificationModal');
        const form = document.getElementById('notificationForm');
        const modalTitle = document.getElementById('modalTitle');

        if (id) {
            // Load notification data for editing
            try {
                const notification = await Api.get(`/notifications/${id}/`);
                document.getElementById('title').value = notification.title || '';
                document.getElementById('message').value = notification.message || '';
                document.getElementById('notification_type').value = notification.notification_type || 'general';
                document.getElementById('priority').value = notification.priority || 'medium';
                document.getElementById('is_global').checked = notification.is_global || false;
                document.getElementById('scheduled_at').value = notification.scheduled_at || '';
                document.getElementById('expires_at').value = notification.expires_at || '';

                // Set target roles checkboxes
                const targetRoles = notification.target_roles || [];
                document.querySelectorAll('input[name="target_roles"]').forEach(checkbox => {
                    checkbox.checked = targetRoles.includes(checkbox.value);
                });

                modalTitle.textContent = 'Edit Notification';
            } catch (error) {
                console.error('Failed to load notification:', error);
                Utils.showToast('Failed to load notification data', 'danger');
                return;
            }
        } else {
            form.reset();
            modalTitle.textContent = 'Create Notification';
        }

        modal.style.display = 'block';
    },

    closeModal() {
        document.getElementById('notificationModal').style.display = 'none';
        this.state.editingId = null;
    },

    async handleSave() {
        if (!Auth.hasAnyRole('super_admin', 'admin_staff', 'principal')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        // Get selected target roles
        const targetRoles = [];
        document.querySelectorAll('input[name="target_roles"]:checked').forEach(checkbox => {
            targetRoles.push(checkbox.value);
        });

        const formData = {
            title: document.getElementById('title').value,
            message: document.getElementById('message').value,
            notification_type: document.getElementById('notification_type').value,
            priority: document.getElementById('priority').value,
            target_roles: targetRoles,
            is_global: document.getElementById('is_global').checked,
            scheduled_at: document.getElementById('scheduled_at').value || null,
            expires_at: document.getElementById('expires_at').value || null
        };

        try {
            if (this.state.editingId) {
                await Api.put(`/notifications/${this.state.editingId}/`, formData);
                Utils.showToast('Notification updated successfully', 'success');
            } else {
                await Api.post('/notifications/', formData);
                Utils.showToast('Notification created successfully', 'success');
            }

            this.closeModal();
            this.loadNotifications();
        } catch (error) {
            console.error('Failed to save notification:', error);
            Utils.showToast('Failed to save notification. Please check the form.', 'danger');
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
            'system': '<span class="badge badge-dark">System</span>'
        };
        return badges[type] || `<span class="badge badge-secondary">${type}</span>`;
    },

    async handleClick(id, isRead) {
        if (!isRead) {
            await this.markAsRead(id);
        }
        // Could add navigation logic here if notification has a link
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
        if (this.state.unreadCount === 0) {
            Utils.showToast('All notifications are already read', 'info');
            return;
        }

        try {
            await Api.post('/notifications/mark-all-read/', {});

            // Update local state
            this.state.notifications.forEach(n => n.is_read = true);

            // Refresh count from API
            await this.fetchUnreadCountFromAPI();

            this.renderNotifications();
            this.updateHeaderBadge();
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
        btnText.textContent = 'Sending...';

        try {
            await Api.post('/notifications/', formData);
            Utils.showToast('Notification created successfully', 'success');
            this.closeCreateModal();
            this.loadNotifications();
        } catch (error) {
            console.error('Create error:', error);
            // Show more detailed error
            let errorMsg = 'Failed to create notification';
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
            btnText.textContent = 'Send Notification';
        }
    }
};
