const AlumniEvents = {
    init() {
        this.loadEvents();
    },

    async loadEvents() {
        try {
            const response = await Api.get('/alumni/events/');
            const events = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('events-container');
            
            container.innerHTML = `
                <div class="events-grid">
                    ${events.length > 0 ? events.map(event => `
                        <div class="event-card">
                            <h3>${Utils.escapeHtml(event.title)}</h3>
                            <p class="event-date">${new Date(event.start_at).toLocaleDateString()}</p>
                            ${event.end_at ? `<p class="event-date">Ends ${new Date(event.end_at).toLocaleDateString()}</p>` : ''}
                            <p class="event-venue">${Utils.escapeHtml(event.venue || '-')}</p>
                            ${event.description ? `<p>${Utils.escapeHtml(event.description)}</p>` : ''}
                            <div class="event-gallery">
                                ${(event.images || []).map((image, index) => `
                                    <a href="${Utils.escapeHtml(Utils.resolveMediaUrl(image.image))}" target="_blank" rel="noopener noreferrer" aria-label="Open ${Utils.escapeHtml(event.title)} photo ${index + 1}">
                                        <img src="${Utils.escapeHtml(Utils.resolveMediaUrl(image.image))}" alt="${Utils.escapeHtml(event.title)} photo ${index + 1}" loading="lazy">
                                    </a>
                                `).join('') || '<p class="text-secondary">No event photos have been added yet.</p>'}
                            </div>
                        </div>
                    `).join('') : '<p class="text-center">No events found</p>'}
                </div>
            `;
        } catch (error) {
            console.error('Error loading events:', error);
            Utils.showToast('Failed to load events', 'danger');
        }
    }
};
