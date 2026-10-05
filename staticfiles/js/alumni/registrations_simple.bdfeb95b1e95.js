const AlumniRegistrations = {
    init() { this.loadRegistrations(); },
    async loadRegistrations() {
        try {
            const status = new URLSearchParams(window.location.search).get('status') || 'pending';
            const response = await Api.get(`/alumni/admin/registrations/?status=${status}`);
            const registrations = Array.isArray(response) ? response : (response.results || []);
            const container = document.getElementById('registrations-container');
            if (!container) return;
            container.innerHTML = '<div>Found: ' + registrations.length + '</div>';
        } catch (e) { console.error(e); }
    }
};