const AlumniJobs = {
    state: {
        isAdmin: false,
        canPost: false,
        jobs: []
    },

    init() {
        if (!Api.isAuthenticated()) {
            window.location.href = '/login/';
            return;
        }

        this.state.isAdmin = Auth.hasAnyRole('platform_admin', 'super_admin', 'alumni_admin');
        this.state.canPost = Auth.hasRole('alumni');
        document.getElementById('jobs-container').addEventListener('submit', (event) => {
            if (event.target.id === 'job-post-form') this.submitJob(event);
        });
        document.getElementById('jobs-container').addEventListener('click', (event) => {
            const button = event.target.closest('[data-job-action]');
            if (!button) return;
            if (button.dataset.jobAction === 'approve') this.approveJob(button.dataset.id);
            if (button.dataset.jobAction === 'reject') this.rejectJob(button.dataset.id);
        });
        this.loadJobs();
    },

    async loadJobs() {
        const container = document.getElementById('jobs-container');
        try {
            const endpoint = this.state.isAdmin
                ? '/alumni/admin/jobs/pending/'
                : '/alumni/jobs/';
            const response = await Api.get(endpoint);
            this.state.jobs = Array.isArray(response) ? response : (response.results || []);
            if (this.state.isAdmin) this.renderPendingJobs();
            else this.renderJobBoard();
        } catch (error) {
            container.innerHTML = `<p class="jobs-error">${Utils.escapeHtml(
                error.data?.detail || 'Could not load jobs. Please try again.'
            )}</p>`;
        }
    },

    renderPendingJobs() {
        const container = document.getElementById('jobs-container');
        container.innerHTML = `
            <section class="jobs-section">
                <div class="jobs-section-heading">
                    <div>
                        <h2>Pending review</h2>
                        <p>Approve suitable alumni job postings to publish them.</p>
                    </div>
                    <span class="jobs-count">${this.state.jobs.length} pending</span>
                </div>
                ${this.state.jobs.length ? `
                    <div class="table-container">
                        <table class="data-table">
                            <thead>
                                <tr><th>Position</th><th>Company</th><th>Location</th><th>Posted by</th><th>Actions</th></tr>
                            </thead>
                            <tbody>
                                ${this.state.jobs.map((job) => `
                                    <tr>
                                        <td>${Utils.escapeHtml(job.title)}</td>
                                        <td>${Utils.escapeHtml(job.company)}</td>
                                        <td>${Utils.escapeHtml(job.location)}</td>
                                        <td>${Utils.escapeHtml(job.posted_by_name || '-')}</td>
                                        <td class="jobs-actions">
                                            <button class="btn btn-sm btn-success" type="button" data-job-action="approve" data-id="${Utils.escapeHtml(String(job.id))}">Approve</button>
                                            <button class="btn btn-sm btn-danger" type="button" data-job-action="reject" data-id="${Utils.escapeHtml(String(job.id))}">Reject</button>
                                        </td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                ` : '<div class="jobs-empty">There are no job postings waiting for review.</div>'}
            </section>
        `;
    },

    renderJobBoard() {
        const container = document.getElementById('jobs-container');
        const form = this.state.canPost ? this.renderPostForm() : '';
        container.innerHTML = `
            ${form}
            <section class="jobs-section">
                <div class="jobs-section-heading">
                    <div>
                        <h2>Current opportunities</h2>
                        <p>Approved vacancies shared by alumni.</p>
                    </div>
                    <span class="jobs-count">${this.state.jobs.length} available</span>
                </div>
                ${this.state.jobs.length ? `
                    <div class="jobs-grid">
                        ${this.state.jobs.map((job) => this.renderJobCard(job)).join('')}
                    </div>
                ` : '<div class="jobs-empty">No approved job postings are available yet.</div>'}
            </section>
        `;
    },

    renderPostForm() {
        return `
            <section class="job-form-card">
                <div class="jobs-section-heading">
                    <div>
                        <h2>Post a job</h2>
                        <p>Your posting will be reviewed by an administrator before it appears publicly.</p>
                    </div>
                </div>
                <form id="job-post-form" class="job-post-form">
                    <label>
                        <span>Job title</span>
                        <input class="form-control" name="title" maxlength="200" required>
                    </label>
                    <label>
                        <span>Company</span>
                        <input class="form-control" name="company" maxlength="200" required>
                    </label>
                    <label>
                        <span>Location</span>
                        <input class="form-control" name="location" maxlength="200" placeholder="City, country or remote" required>
                    </label>
                    <label>
                        <span>Employment type</span>
                        <select class="form-control" name="employment_type" required>
                            <option value="">Select type</option>
                            <option value="Full-time">Full-time</option>
                            <option value="Part-time">Part-time</option>
                            <option value="Contract">Contract</option>
                            <option value="Internship">Internship</option>
                            <option value="Temporary">Temporary</option>
                        </select>
                    </label>
                    <label>
                        <span>Experience</span>
                        <input class="form-control" name="experience" maxlength="100" placeholder="e.g. 2+ years">
                    </label>
                    <label>
                        <span>Application deadline</span>
                        <input class="form-control" name="application_deadline" type="date">
                    </label>
                    <label class="job-form-wide">
                        <span>Job description</span>
                        <textarea class="form-control" name="description" rows="5" required></textarea>
                    </label>
                    <label class="job-form-wide">
                        <span>Required skills</span>
                        <textarea class="form-control" name="skills" rows="3" placeholder="List key skills, separated by commas"></textarea>
                    </label>
                    <label class="job-form-wide">
                        <span>Application link (optional)</span>
                        <input class="form-control" name="application_url" type="url" placeholder="https://…">
                    </label>
                    <div class="job-form-actions job-form-wide">
                        <button class="btn btn-primary" type="submit">Submit for review</button>
                    </div>
                    <div class="job-form-error job-form-wide" role="alert" hidden></div>
                </form>
            </section>
        `;
    },

    renderJobCard(job) {
        const deadline = job.application_deadline
            ? `<span>Apply by ${Utils.escapeHtml(job.application_deadline)}</span>`
            : '';
        const applicationUrl = this.safeApplicationUrl(job.application_url);
        return `
            <article class="job-card">
                <div class="job-card-heading">
                    <div>
                        <p class="job-company">${Utils.escapeHtml(job.company)}</p>
                        <h3>${Utils.escapeHtml(job.title)}</h3>
                    </div>
                    <span class="job-type">${Utils.escapeHtml(job.employment_type)}</span>
                </div>
                <div class="job-meta">
                    <span>${Utils.escapeHtml(job.location)}</span>
                    ${job.experience ? `<span>${Utils.escapeHtml(job.experience)}</span>` : ''}
                    ${deadline}
                </div>
                <p class="job-description">${Utils.escapeHtml(job.description || '').replace(/\n/g, '<br>')}</p>
                ${job.skills ? `<p class="job-skills"><strong>Skills:</strong> ${Utils.escapeHtml(job.skills)}</p>` : ''}
                ${applicationUrl ? `<a class="btn btn-primary job-apply-link" href="${Utils.escapeHtml(applicationUrl)}" target="_blank" rel="noopener noreferrer">Apply now</a>` : ''}
            </article>
        `;
    },

    safeApplicationUrl(value) {
        if (!value) return '';
        try {
            const url = new URL(value);
            return ['http:', 'https:'].includes(url.protocol) ? url.href : '';
        } catch {
            return '';
        }
    },

    async submitJob(event) {
        event.preventDefault();
        const form = event.target;
        const submitButton = form.querySelector('button[type="submit"]');
        const errorBox = form.querySelector('.job-form-error');
        errorBox.hidden = true;
        const payload = Object.fromEntries(new FormData(form).entries());
        payload.application_deadline = payload.application_deadline || null;
        submitButton.disabled = true;

        try {
            await Api.post('/alumni/jobs/', payload);
            Utils.showToast('Your job was submitted and is awaiting administrator review.', 'success');
            form.reset();
        } catch (error) {
            const data = error.data || {};
            errorBox.textContent = data.detail ||
                Object.entries(data).map(([field, messages]) =>
                    `${field}: ${Array.isArray(messages) ? messages.join(' ') : messages}`
                ).join(' ') ||
                'Could not submit this job. Please check the details and try again.';
            errorBox.hidden = false;
        } finally {
            submitButton.disabled = false;
        }
    },

    async approveJob(jobId) {
        try {
            const response = await Api.post(`/alumni/admin/jobs/${jobId}/approve/`);
            Utils.showToast(response.message || 'Job approved.', 'success');
            await this.loadJobs();
        } catch (error) {
            Utils.showToast(error.data?.message || error.data?.detail || 'Could not approve job.', 'danger');
        }
    },

    async rejectJob(jobId) {
        try {
            const response = await Api.post(`/alumni/admin/jobs/${jobId}/reject/`);
            Utils.showToast(response.message || 'Job rejected.', 'success');
            await this.loadJobs();
        } catch (error) {
            Utils.showToast(error.data?.message || error.data?.detail || 'Could not reject job.', 'danger');
        }
    }
};
