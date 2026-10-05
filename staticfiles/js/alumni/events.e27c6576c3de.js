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
                            <h3>${event.title}</h3>
                            <p class="event-date">${new Date(event.start_at).toLocaleDateString()}</p>
                            <p class="event-venue">${event.venue || '-'}</p>
                            ${event.is_registered ? 
                                '<button class="btn btn-sm btn-success" disabled>Registered</button>' :
                                `<button class="btn btn-sm btn-primary register-btn" data-id="${event.id}">Register</button>`
                            }
                        </div>
                    `).join('') : '<p class="text-center">No events found</p>'}
                </div>
            `;
            
            // Add event listeners for register buttons
            document.querySelectorAll('.register-btn').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const eventId = e.target.dataset.id;
                    this.registerForEvent(eventId);
                });
            });
        } catch (error) {
            console.error('Error loading events:', error);
            Utils.showToast('Failed to load events', 'danger');
        }
    },

    async registerForEvent(eventId) {
        try {
            const response = await Api.post(`/alumni/events/${eventId}/register/`);
            if (response.success) {
                Utils.showToast(response.message || 'Event registration successful', 'success');
                this.loadEvents();
            }
        } catch (error) {
            console.error('Error registering for event:', error);
            Utils.showToast(error.data?.message || error.data?.detail || 'Failed to register for event', 'danger');
        }
    }
};
