const NotificationService = {
    intervalId: null,
    unreadCount: 0,

    init() {
        // Fetch initial count
        this.fetchUnreadCount();

        // Set up auto-refresh every 60 seconds
        this.startAutoRefresh();

        // Setup notification button click
        document.getElementById('notificationBtn')?.addEventListener('click', () => {
            window.location.href = '/notifications/';
        });
    },

    async fetchUnreadCount() {
        try {
            const response = await Api.get('/notifications/unread-count/');
            this.unreadCount = response.count || 0;
            this.updateBadge();
        } catch (error) {
            // Silent fail - don't show errors for notification count
            console.error('Failed to fetch notification count:', error);
        }
    },

    updateBadge() {
        const badge = document.getElementById('notificationBadge');
        if (badge) {
            if (this.unreadCount > 0) {
                badge.textContent = this.unreadCount > 99 ? '99+' : this.unreadCount;
                badge.style.display = 'inline-block';

                // Also update sidebar badge
                Sidebar.updateBadge('unread_count', this.unreadCount);
            } else {
                badge.style.display = 'none';
                Sidebar.updateBadge('unread_count', 0);
            }
        }
    },

    async markAsRead(notificationId) {
        try {
            await Api.post(`/notifications/${notificationId}/mark-read/`, {});
            this.unreadCount = Math.max(0, this.unreadCount - 1);
            this.updateBadge();
            return { success: true };
        } catch (error) {
            console.error('Failed to mark notification as read:', error);
            return { success: false, message: 'Failed to mark as read' };
        }
    },

    async markAllAsRead() {
        try {
            await Api.post('/notifications/mark-all-read/', {});
            this.unreadCount = 0;
            this.updateBadge();
            Utils.showToast('All notifications marked as read', 'success');
            return { success: true };
        } catch (error) {
            console.error('Failed to mark all as read:', error);
            return { success: false, message: 'Failed to mark all as read' };
        }
    },

    startAutoRefresh() {
        // Clear existing interval if any
        if (this.intervalId) {
            clearInterval(this.intervalId);
        }

        // Refresh every 60 seconds
        this.intervalId = setInterval(() => {
            this.fetchUnreadCount();
        }, 60000);
    },

    stopAutoRefresh() {
        if (this.intervalId) {
            clearInterval(this.intervalId);
            this.intervalId = null;
        }
    },

    // Call this when user navigates away from the page
    destroy() {
        this.stopAutoRefresh();
    }
};
