const Profile = {
    state: {
        user: null
    },

    async init() {
        if (!Auth.requireAuth()) return;

        // Fetch fresh user data from server to ensure we have correct structure
        try {
            const response = await Api.get('/auth/me/');
            this.state.user = response.user;
            // Update localStorage with correct structure
            Api.setUser(this.state.user);
        } catch (error) {
            this.state.user = Api.getUser();
            if (!this.state.user) {
                Utils.showToast('Unable to load user profile', 'danger');
                return;
            }
        }

        this.bindEvents();
        this.renderProfile();
    },

    bindEvents() {
        document.getElementById('updateProfileBtn').addEventListener('click', () => this.updateProfile());
        document.getElementById('changePasswordBtn').addEventListener('click', () => this.changePassword());

        // Real-time password validation
        document.getElementById('confirmPassword').addEventListener('input', () => this.validatePasswordMatch());
        document.getElementById('newPassword').addEventListener('input', () => this.validatePasswordMatch());
    },

    renderProfile() {
        const user = this.state.user;

        // Update header
        const initials = (user.first_name?.[0] || '') + (user.last_name?.[0] || '');
        document.getElementById('profileAvatar').textContent = initials.toUpperCase() || 'U';
        document.getElementById('profileName').textContent = `${user.first_name || ''} ${user.last_name || ''}`.trim() || 'User';
        document.getElementById('profileEmail').textContent = user.email || '';
        document.getElementById('profileRole').textContent = user.role?.display_name || user.role?.name || 'User';

        // Update form fields
        document.getElementById('firstName').value = user.first_name || '';
        document.getElementById('lastName').value = user.last_name || '';
        document.getElementById('phone').value = user.phone || '';
        document.getElementById('email').value = user.email || '';

        // Render quick links based on role
        this.renderQuickLinks();
    },

    renderQuickLinks() {
        const container = document.getElementById('quickLinks');
        const role = this.state.user?.role?.name;

        const links = [];

        // Common links
        links.push({ href: '/notifications/', icon: 'fa-bell', text: 'Notifications' });

        // Student links
        if (role === 'student') {
            links.push(
                { href: '/attendance/my-attendance/', icon: 'fa-calendar-check', text: 'My Attendance' },
                { href: '/fee/my-fees/', icon: 'fa-rupee-sign', text: 'My Fees' },
                { href: '/result/my-grade-cards/', icon: 'fa-chart-line', text: 'My Results' }
            );
        }

        // Faculty/HOD links
        if (role === 'faculty' || role === 'hod') {
            links.push(
                { href: '/timetable/', icon: 'fa-clock', text: 'My Timetable' },
                { href: '/attendance/mark/', icon: 'fa-user-check', text: 'Mark Attendance' },
                { href: '/exam/marks-entry/', icon: 'fa-edit', text: 'Enter Marks' }
            );
        }

        // HR links
        if (role === 'hr_manager') {
            links.push(
                { href: '/hr/employees/', icon: 'fa-users', text: 'Employees' },
                { href: '/hr/leave-management/', icon: 'fa-calendar-alt', text: 'Leave Management' }
            );
        }

        // Accountant links
        if (role === 'accountant') {
            links.push(
                { href: '/fee/collection/', icon: 'fa-money-bill', text: 'Fee Collection' },
                { href: '/hr/payroll/', icon: 'fa-file-invoice-dollar', text: 'Payroll' }
            );
        }

        // Admin links
        if (role === 'super_admin' || role === 'admin_staff') {
            links.push(
                { href: '/user-management/users/', icon: 'fa-user-cog', text: 'User Management' },
                { href: '/audit/logs/', icon: 'fa-clipboard-list', text: 'Audit Logs' }
            );
        }

        container.innerHTML = links.map(link => `
            <a href="${link.href}" class="quick-link-card">
                <div class="quick-link-icon">
                    <i class="fas ${link.icon}"></i>
                </div>
                <div class="quick-link-text">${link.text}</div>
            </a>
        `).join('');
    },

    async updateProfile() {
        const form = document.getElementById('profileForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        // Normalize phone number - remove spaces, dashes, parentheses
        let phone = document.getElementById('phone').value.trim();
        // Keep only digits and optional leading +
        phone = phone.replace(/[^0-9+]/g, '');

        // Validate phone format if provided (9-15 digits, optional +)
        if (phone && !/^(\+)?[0-9]{9,15}$/.test(phone)) {
            Utils.showToast('Phone number must be 9-15 digits, optionally starting with +', 'warning');
            return;
        }

        const data = {
            first_name: document.getElementById('firstName').value.trim(),
            last_name: document.getElementById('lastName').value.trim(),
            phone: phone
        };

        const btn = document.getElementById('updateProfileBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Updating...';

        try {
            const userId = this.state.user.id;
            await Api.patch(`/auth/users/${userId}/`, data);

            // Update local user state
            this.state.user = { ...this.state.user, ...data };
            Api.setUser(this.state.user);

            // Update display
            this.renderProfile();
            Utils.showToast('Profile updated successfully', 'success');
        } catch (error) {
            // Show detailed error messages
            let errorMsg = 'Failed to update profile';
            if (error.data?.phone) {
                errorMsg += '. Phone: ' + (Array.isArray(error.data.phone) ? error.data.phone[0] : error.data.phone);
            } else if (error.data?.detail) {
                errorMsg += '. ' + error.data.detail;
            }
            Utils.showToast(errorMsg, 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-save"></i> <span>Update Profile</span>';
        }
    },

    validatePasswordMatch() {
        const newPass = document.getElementById('newPassword').value;
        const confirmPass = document.getElementById('confirmPassword').value;
        const errorDiv = document.getElementById('passwordError');

        if (confirmPass && newPass !== confirmPass) {
            errorDiv.textContent = 'New password and confirmation do not match';
            errorDiv.style.display = 'block';
            return false;
        } else {
            errorDiv.style.display = 'none';
            return true;
        }
    },

    async changePassword() {
        const form = document.getElementById('passwordForm');
        const currentPassword = document.getElementById('currentPassword').value;
        const newPassword = document.getElementById('newPassword').value;
        const confirmPassword = document.getElementById('confirmPassword').value;

        if (!currentPassword || !newPassword || !confirmPassword) {
            Utils.showToast('Please fill in all password fields', 'warning');
            return;
        }

        if (newPassword.length < 8) {
            Utils.showToast('New password must be at least 8 characters long', 'warning');
            return;
        }

        if (newPassword !== confirmPassword) {
            Utils.showToast('New password and confirmation do not match', 'warning');
            return;
        }

        const btn = document.getElementById('changePasswordBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Changing...';

        try {
            const result = await Auth.changePassword(currentPassword, newPassword);

            if (result.success) {
                Utils.showToast(result.message, 'success');
                // Clear password fields
                document.getElementById('currentPassword').value = '';
                document.getElementById('newPassword').value = '';
                document.getElementById('confirmPassword').value = '';
                document.getElementById('passwordError').style.display = 'none';
            } else {
                Utils.showToast(result.message, 'danger');
            }
        } catch (error) {
            Utils.showToast('Failed to change password', 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-key"></i> <span>Change Password</span>';
        }
    }
};
