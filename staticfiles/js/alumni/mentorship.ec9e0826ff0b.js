const AlumniMentorship = {
    init() {
        this.loadMentors();
        this.loadRequests();
    },

    async loadMentors() {
        try {
            const response = await Api.get('/alumni/mentors/');
            const mentors = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('mentorship-container');
            
            container.innerHTML += `
                <h3>Available Mentors</h3>
                <div class="mentors-grid">
                    ${mentors.length > 0 ? mentors.map(mentor => `
                        <div class="mentor-card">
                            <h4>${mentor.alumni_name}</h4>
                            <p>${mentor.company}</p>
                            <p>${mentor.designation}</p>
                            <p>Experience: ${mentor.experience}</p>
                            <button class="btn btn-sm btn-primary request-btn" data-id="${mentor.id}">Request Mentorship</button>
                        </div>
                    `).join('') : '<p class="text-center">No mentors available</p>'}
                </div>
            `;
            
            // Add event listeners for request buttons
            document.querySelectorAll('.request-btn').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    const mentorId = e.target.dataset.id;
                    this.requestMentorship(mentorId);
                });
            });
        } catch (error) {
            console.error('Error loading mentors:', error);
            Utils.showToast('Failed to load mentors', 'danger');
        }
    },

    async loadRequests() {
        try {
            const response = await Api.get('/alumni/mentorship/requests/');
            const requests = Array.isArray(response) ? response : (response.results || []);
            
            const container = document.getElementById('mentorship-container');
            
            container.innerHTML += `
                <h3>Mentorship Requests</h3>
                <div class="requests-list">
                    ${requests.length > 0 ? requests.map(req => `
                        <div class="request-item">
                            <p><strong>From:</strong> ${req.requester_name}</p>
                            <p><strong>Email:</strong> ${req.requester_email}</p>
                            <p><strong>Message:</strong> ${req.message}</p>
                            <p><strong>Status:</strong> ${req.status}</p>
                            ${req.status === 'pending' ? `
                                <button class="btn btn-sm btn-success accept-btn" data-id="${req.id}">Accept</button>
                                <button class="btn btn-sm btn-danger reject-btn" data-id="${req.id}">Reject</button>
                            ` : ''}
                        </div>
                    `).join('') : '<p class="text-center">No mentorship requests</p>'}
                </div>
            `;
        } catch (error) {
            console.error('Error loading requests:', error);
        }
    },

    async requestMentorship(mentorId) {
        const name = prompt('Your name:');
        const email = prompt('Your email:');
        const message = prompt('Your message:');
        
        if (!name || !email || !message) {
            Utils.showToast('Please fill all fields', 'warning');
            return;
        }
        
        try {
            const response = await Api.post('/alumni/mentorship/requests/', {
                mentor_id: mentorId,
                requester_name: name,
                requester_email: email,
                requester_type: 'alumni',
                message: message
            });
            Utils.showToast('Mentorship request sent', 'success');
        } catch (error) {
            console.error('Error requesting mentorship:', error);
            Utils.showToast('Failed to request mentorship', 'danger');
        }
    }
};
