const Auth = {
    async login(email, password) {
        try {
            const data = await Api.post('/auth/login/', { email, password });
            Api.setTokens(data.access, data.refresh);
            Api.setUser(data.user);
            return { success: true, user: data.user };
        } catch (error) {
            return {
                success: false,
                message: error.data?.detail || error.data?.non_field_errors?.[0] || 'Login failed'
            };
        }
    },

    async logout() {
        try {
            await Api.post('/auth/logout/', { refresh: Api.getRefreshToken() });
        } catch (e) {
            // Ignore logout API errors
        }
        Api.clearTokens();
        window.location.href = '/';
    },

    async changePassword(oldPassword, newPassword) {
        try {
            await Api.post('/auth/change-password/', {
                old_password: oldPassword,
                new_password: newPassword,
            });
            return { success: true, message: 'Password changed successfully' };
        } catch (error) {
            const msg = error.data?.old_password?.[0] || error.data?.new_password?.[0] || error.data?.detail || 'Failed to change password';
            return { success: false, message: msg };
        }
    },

    async fetchCurrentUser() {
        try {
            const response = await Api.get('/auth/me/');
            Api.setUser(response.user);
            return response.user;
        } catch {
            Api.clearTokens();
            window.location.href = '/login/';
            return null;
        }
    },

    // Check if current page requires auth, redirect if not logged in
    requireAuth() {
        if (!Api.isAuthenticated()) {
            window.location.href = '/login/';
            return false;
        }
        return true;
    },

    // Redirect to dashboard if already logged in (for login page)
    redirectIfAuthenticated() {
        if (Api.isAuthenticated()) {
            window.location.href = '/dashboard/';
            return true;
        }
        return false;
    },

    // Get user role name
    getRole() {
        const user = Api.getUser();

        if (!user) {
            console.log('[Auth.getRole] No user found');
            return null;
        }

        // Use 'role' field first, fallback to 'role_name' for backward compatibility
        const roleValue = user.role || user.role_name;

        console.log('[Auth.getRole] Raw user:', user);
        console.log('[Auth.getRole] Role value:', roleValue, 'Type:', typeof roleValue);

        if (!roleValue) {
            console.log('[Auth.getRole] No role value found');
            return null;
        }

        // If roleValue is an object with a 'name' property, extract it
        const roleName = typeof roleValue === 'object' && roleValue.name ? roleValue.name : roleValue;

        // Convert to string and lowercase for comparison
        const roleStr = String(roleName).toLowerCase().trim();

        console.log('[Auth.getRole] Normalized role string:', roleStr);

        // If it's already the short form (hod, faculty, etc.), return as is
        if (roleStr === 'hod' || roleStr === 'faculty' || roleStr === 'student' ||
            roleStr === 'super_admin' || roleStr === 'principal' || roleStr === 'admin_staff' ||
            roleStr === 'accountant' || roleStr === 'hr_manager') {
            console.log('[Auth.getRole] Matched short form, returning:', roleStr);
            return roleStr;
        }

        // Otherwise, convert display name to short form
        const roleMap = {
            'head_of_department': 'hod',
            'head of department': 'hod',
            'platform_admin': 'platform_admin',
            'platform admin': 'platform_admin',
            'super_admin': 'super_admin',
            'super admin': 'super_admin',
            'principal': 'principal',
            'faculty': 'faculty',
            'student': 'student',
            'admin_staff': 'admin_staff',
            'admin staff': 'admin_staff',
            'admin': 'admin_staff',
            'accountant': 'accountant',
            'hr_manager': 'hr_manager',
            'hr manager': 'hr_manager'
        };

        const normalized = roleStr.replace(/\s+/g, "_");
        const result = roleMap[normalized] || roleMap[roleStr] || roleStr;
        console.log('[Auth.getRole] After role map lookup, returning:', result);
        return result;
    },

    // Check if user has specific role
    hasRole(roleName) {
        return this.getRole() === roleName;
    },

    // Check if user has any of the given roles
    hasAnyRole(...roleNames) {
        const currentRole = this.getRole();
        const result = roleNames.includes(currentRole);
        console.log('[Auth.hasAnyRole] currentRole:', currentRole, 'roleNames:', roleNames, 'result:', result);
        return result;
    }
};
