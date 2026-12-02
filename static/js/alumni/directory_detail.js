const AlumniDirectoryDetail = {
    async init() {
        const container = document.getElementById('alumni-profile-container');
        const pathParts = window.location.pathname.split('/').filter(Boolean);
        const alumniId = pathParts[pathParts.length - 1];

        if (!container || !alumniId) return;

        try {
            const alumni = await Api.get(`/alumni/directory/${encodeURIComponent(alumniId)}/`);
            const user = alumni.user || {};
            const student = alumni.student || {};
            const name = [user.first_name, user.last_name].filter(Boolean).join(' ') || 'Alumni';

            container.innerHTML = `
                <section class="detail-section">
                    <div class="detail-header">
                        <h2>${name}</h2>
                        <span class="badge badge-${alumni.status === 'approved' ? 'success' : 'secondary'}">${alumni.status}</span>
                    </div>
                    <div class="detail-grid">
                        <div><strong>Alumni ID:</strong> ${alumni.alumni_id || '-'}</div>
                        <div><strong>Student ID:</strong> ${student.student_id || alumni.submitted_student_id || '-'}</div>
                        <div><strong>Department:</strong> ${student.department || alumni.submitted_department || '-'}</div>
                        <div><strong>Program:</strong> ${student.program || alumni.submitted_program || '-'}</div>
                        <div><strong>Academic Year:</strong> ${alumni.academic_year || student.academic_year || '-'}</div>
                        <div><strong>Email:</strong> ${user.email || '-'}</div>
                        <div><strong>Company:</strong> ${alumni.current_company || '-'}</div>
                        <div><strong>Designation:</strong> ${alumni.designation || '-'}</div>
                        <div><strong>Industry:</strong> ${alumni.industry || '-'}</div>
                        <div><strong>Location:</strong> ${[alumni.current_city, alumni.current_state, alumni.current_country].filter(Boolean).join(', ') || '-'}</div>
                        <div><strong>LinkedIn:</strong> ${alumni.linkedin_url ? `<a href="${alumni.linkedin_url}" target="_blank" rel="noopener noreferrer">View profile</a>` : '-'}</div>
                        <div><strong>GitHub:</strong> ${alumni.github_url ? `<a href="${alumni.github_url}" target="_blank" rel="noopener noreferrer">View profile</a>` : '-'}</div>
                        <div><strong>Portfolio:</strong> ${alumni.portfolio_url ? `<a href="${alumni.portfolio_url}" target="_blank" rel="noopener noreferrer">View portfolio</a>` : '-'}</div>
                    </div>
                    ${alumni.bio ? `<div class="detail-section"><h3>About</h3><p>${alumni.bio}</p></div>` : ''}
                    <div class="detail-actions">
                        <a href="/alumni/directory/" class="btn btn-secondary">Back to Directory</a>
                    </div>
                </section>
            `;
        } catch (error) {
            console.error('Error loading alumni profile:', error);
            container.innerHTML = `
                <div class="empty-state">
                    <p class="text-danger">${error.data?.detail || error.data?.message || 'Unable to load this alumni profile.'}</p>
                    <a href="/alumni/directory/" class="btn btn-secondary">Back to Directory</a>
                </div>
            `;
        }
    }
};
