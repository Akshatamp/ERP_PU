const AlumniHome = {
    init() {
        if (!Auth.requireAuth()) return;

        this.renderWelcome();
        this.loadProfile();
        this.loadList('/alumni/events/', 'alumni-home-events', this.renderEvent);
        this.loadList('/alumni/jobs/', 'alumni-home-jobs', this.renderJob);
        this.loadList('/alumni/announcements/', 'alumni-home-announcements', this.renderAnnouncement);
    },

    escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, character => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;',
        })[character]);
    },

    formatDate(value) {
        if (!value) return '';
        const date = new Date(value);
        return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleDateString();
    },

    renderWelcome() {
        const user = Api.getUser() || {};
        const name = `${user.first_name || ''} ${user.last_name || ''}`.trim() || 'Alumnus';
        const subtitle = document.getElementById('alumni-home-subtitle');
        if (subtitle) {
            subtitle.textContent = `Welcome back, ${name}`;
        }
    },

    async loadProfile() {
        const container = document.getElementById('alumni-profile-card');
        try {
            const profile = await Api.get('/alumni/profile/');
            const name = `${profile.user?.first_name || ''} ${profile.user?.last_name || ''}`.trim();
            const department = profile.student?.department || profile.submitted_department || '-';
            const program = profile.student?.program || profile.submitted_program || '-';

            container.innerHTML = `
                <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap;">
                    <div>
                        <h2 style="margin: 0 0 6px; font-size: 20px;">${this.escapeHtml(name || 'Alumnus')}</h2>
                        <p class="text-secondary" style="margin: 0;">
                            Alumni ID: ${this.escapeHtml(profile.alumni_id || '-')} &nbsp;|&nbsp;
                            Status: ${this.escapeHtml(profile.status || '-')}
                        </p>
                    </div>
                    <span class="btn btn-primary" style="background: #16a34a; border-color: #16a34a;">Approved Alumnus</span>
                </div>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 16px;">
                    <div><strong>Department</strong><div class="text-secondary">${this.escapeHtml(department)}</div></div>
                    <div><strong>Program</strong><div class="text-secondary">${this.escapeHtml(program)}</div></div>
                    <div><strong>Email</strong><div class="text-secondary">${this.escapeHtml(profile.user?.email || '-')}</div></div>
                    <div><strong>Company</strong><div class="text-secondary">${this.escapeHtml(profile.current_company || '-')}</div></div>
                </div>
            `;
        } catch (error) {
            console.error('Error loading alumni profile:', error);
            container.innerHTML = `
                <p class="text-secondary">We could not load your alumni profile. Please try again later.</p>
            `;
        }
    },

    async loadList(endpoint, elementId, renderer) {
        const container = document.getElementById(elementId);
        try {
            const response = await Api.get(endpoint);
            const items = Array.isArray(response) ? response : (response.results || []);
            const limited = items.slice(0, 4);
            container.innerHTML = limited.length
                ? limited.map(item => renderer.call(this, item)).join('')
                : '<li><span>Nothing to show right now.</span></li>';
        } catch (error) {
            console.error(`Error loading ${endpoint}:`, error);
            container.innerHTML = '<li><span>Unable to load right now.</span></li>';
        }
    },

    renderEvent(event) {
        return `
            <li>
                <strong>${this.escapeHtml(event.title || 'Untitled event')}</strong>
                <span>${this.escapeHtml(this.formatDate(event.start_at))} ${event.venue ? ' · ' + this.escapeHtml(event.venue) : ''}</span>
            </li>
        `;
    },

    renderJob(job) {
        return `
            <li>
                <strong>${this.escapeHtml(job.title || 'Untitled job')}</strong>
                <span>${this.escapeHtml(job.company || '-')} ${job.location ? ' · ' + this.escapeHtml(job.location) : ''}</span>
            </li>
        `;
    },

    renderAnnouncement(announcement) {
        const body = announcement.message || announcement.content || announcement.description || '';
        return `
            <li>
                <strong>${this.escapeHtml(announcement.title || 'Announcement')}</strong>
                <span>${this.escapeHtml(String(body).slice(0, 120))}</span>
            </li>
        `;
    }
};
