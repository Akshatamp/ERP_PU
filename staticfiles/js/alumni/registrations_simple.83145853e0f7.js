const AlumniRegistrations = {
    init() { this.loadRegistrations(); },
    async loadRegistrations() {
        try {
            const status = new URLSearchParams(window.location.search).get('status') || 'pending';
            const response = await Api.get(/alumni/admin/registrations/?status=);
            let registrations = [];
            if (Array.isArray(response.data)) { registrations = response.data; }
            else if (response.data && Array.isArray(response.data.results)) { registrations = response.data.results; }
            const container = document.getElementById('registrations-container');
            if (!container) return;
            container.innerHTML = '<div>Found: ' + registrations.length + '</div>';
        } catch (e) { console.error(e); }
    }
};