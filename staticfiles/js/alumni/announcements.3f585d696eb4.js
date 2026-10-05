const AlumniAnnouncements = {
    init() {
        this.loadAnnouncements();
    },

    async loadAnnouncements() {
        try {
            const response = await Api.get('/alumni/announcements/');
            const announcements = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('announcements-container');
            
            container.innerHTML = `
                <div class="announcements-list">
                    ${announcements.length > 0 ? announcements.map(announcement => `
                        <div class="announcement-card">
                            ${announcement.image ? `<img src="${announcement.image}" alt="${announcement.title}" class="announcement-image">` : ''}
                            <h3>${announcement.title}</h3>
                            <p>${announcement.description}</p>
                            <p class="announcement-meta">
                                <small>Posted: ${new Date(announcement.created_at).toLocaleDateString()}</small>
                                <small>Target: ${announcement.target_audience}</small>
                            </p>
                        </div>
                    `).join('') : '<p class="text-center">No announcements found</p>'}
                </div>
            `;
        } catch (error) {
            console.error('Error loading announcements:', error);
            Utils.showToast('Failed to load announcements', 'danger');
        }
    }
};
