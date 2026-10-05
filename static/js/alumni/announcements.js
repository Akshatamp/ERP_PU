const AlumniAnnouncements = {
    state: {
        announcements: [],
        canManage: false,
        isPlatformAdmin: false,
        editingId: null
    },

    init() {
        this.state.canManage = Api.isAuthenticated() &&
            Auth.hasAnyRole('platform_admin', 'super_admin', 'alumni_admin');
        this.state.isPlatformAdmin = Auth.hasRole('platform_admin');
        this.formSection = document.getElementById('announcement-form-section');
        this.form = document.getElementById('announcement-form');
        this.bindEvents();
        this.configureForm();
        this.loadAnnouncements();
    },

    bindEvents() {
        this.form.addEventListener('submit', (event) => this.handleSubmit(event));
        this.form.elements.target_audience.addEventListener('change', () => this.updateAudienceFields());
        document.getElementById('announcement-cancel-edit').addEventListener('click', () => this.resetForm());
        document.getElementById('announcements-container').addEventListener('click', (event) => {
            const button = event.target.closest('[data-edit-announcement]');
            if (!button) return;
            const announcement = this.state.announcements.find(
                (item) => String(item.id) === button.dataset.editAnnouncement
            );
            if (announcement) this.editAnnouncement(announcement);
        });
    },

    async configureForm() {
        if (!this.state.canManage) return;

        this.formSection.hidden = false;
        const institutionField = document.getElementById('announcement-institution-field');
        institutionField.hidden = !this.state.isPlatformAdmin;

        if (this.state.isPlatformAdmin) {
            const institutionSelect = this.form.elements.institution_id;
            institutionSelect.required = true;
            institutionSelect.innerHTML = '<option value="">Loading institutions…</option>';
            try {
                const response = await Api.get('/institutions/');
                const institutions = Array.isArray(response) ? response : (response.results || []);
                institutionSelect.innerHTML = '<option value="">Choose an institution</option>' +
                    institutions.map((institution) =>
                        `<option value="${Utils.escapeHtml(String(institution.id))}">${Utils.escapeHtml(institution.name)}</option>`
                    ).join('');
            } catch (error) {
                institutionSelect.innerHTML = '<option value="">Unable to load institutions</option>';
                this.showFormError(error.data?.detail || 'Could not load institutions.');
            }
        }
        this.updateAudienceFields();
    },

    updateAudienceFields() {
        const audience = this.form.elements.target_audience.value;
        const targetField = document.getElementById('announcement-target-field');
        const targetInput = this.form.elements.target_value;
        const labels = {
            specific_batch: ['Batch year', 'Enter the academic year number used by student records.'],
            specific_course: ['Course code', 'Enter the program/course code.'],
            specific_department: ['Department code', 'Enter the department code.']
        };
        const settings = labels[audience];

        targetField.hidden = !settings;
        targetInput.required = Boolean(settings);
        if (settings) {
            document.getElementById('announcement-target-label').textContent = settings[0];
            document.getElementById('announcement-target-hint').textContent = settings[1];
            targetInput.placeholder = settings[0];
        } else {
            targetInput.value = '';
            targetInput.placeholder = '';
        }
    },

    async loadAnnouncements() {
        const container = document.getElementById('announcements-container');
        try {
            const endpoint = this.state.canManage
                ? '/alumni/admin/announcements/'
                : '/alumni/announcements/';
            const response = await Api.get(endpoint);
            this.state.announcements = Array.isArray(response) ? response : (response.results || []);
            this.renderAnnouncements();
        } catch (error) {
            container.innerHTML = `<p class="announcement-load-error">${Utils.escapeHtml(
                error.data?.detail || 'Failed to load announcements. Please try again.'
            )}</p>`;
        }
    },

    renderAnnouncements() {
        const container = document.getElementById('announcements-container');
        if (!this.state.announcements.length) {
            container.innerHTML = '<p class="announcement-empty">No announcements found.</p>';
            return;
        }

        container.innerHTML = `
            <div class="announcements-list">
                ${this.state.announcements.map((announcement) => {
                    const imageUrl = this.safeImageUrl(announcement.image);
                    const audience = this.audienceLabel(announcement.target_audience, announcement.target_value);
                    const createdAt = new Date(announcement.created_at);
                    const dateLabel = Number.isNaN(createdAt.getTime())
                        ? ''
                        : createdAt.toLocaleDateString();
                    return `
                        <article class="announcement-card">
                            ${imageUrl ? `<img src="${Utils.escapeHtml(imageUrl)}" alt="" class="announcement-image">` : ''}
                            <div class="announcement-card-content">
                                <div class="announcement-card-heading">
                                    <h3>${Utils.escapeHtml(announcement.title)}</h3>
                                    ${this.state.canManage
                                        ? `<button class="btn btn-secondary btn-sm" type="button" data-edit-announcement="${Utils.escapeHtml(String(announcement.id))}">Edit</button>`
                                        : ''}
                                </div>
                                <p>${Utils.escapeHtml(announcement.description || '').replace(/\n/g, '<br>')}</p>
                                <p class="announcement-meta">
                                    ${dateLabel ? `<small>Posted ${Utils.escapeHtml(dateLabel)}</small>` : ''}
                                    <small>${Utils.escapeHtml(audience)}</small>
                                    ${this.state.canManage
                                        ? `<small class="announcement-status ${announcement.is_active ? 'is-published' : 'is-draft'}">${announcement.is_active ? 'Published' : 'Draft'}</small>`
                                        : ''}
                                    ${this.state.canManage && announcement.created_by_name
                                        ? `<small>By ${Utils.escapeHtml(announcement.created_by_name)}</small>`
                                        : ''}
                                </p>
                            </div>
                        </article>
                    `;
                }).join('')}
            </div>
        `;
    },

    audienceLabel(audience, value) {
        const labels = {
            all: 'All alumni',
            specific_batch: 'Batch',
            specific_course: 'Course',
            specific_department: 'Department'
        };
        return audience === 'all'
            ? labels.all
            : `${labels[audience] || 'Targeted'}: ${value || ''}`;
    },

    safeImageUrl(value) {
        if (!value) return '';
        try {
            const url = new URL(value, window.location.origin);
            return ['http:', 'https:'].includes(url.protocol) ? url.href : '';
        } catch {
            return '';
        }
    },

    editAnnouncement(announcement) {
        this.state.editingId = announcement.id;
        this.form.elements.title.value = announcement.title || '';
        this.form.elements.description.value = announcement.description || '';
        this.form.elements.target_audience.value = announcement.target_audience;
        this.form.elements.target_value.value = announcement.target_value || '';
        this.form.elements.is_active.checked = Boolean(announcement.is_active);
        this.form.elements.image.value = '';
        document.getElementById('announcement-form-title').textContent = 'Edit announcement';
        document.getElementById('announcement-submit').textContent = 'Save changes';
        document.getElementById('announcement-cancel-edit').hidden = false;
        document.getElementById('announcement-image-current').textContent =
            announcement.image ? 'Leave the image field empty to keep the current image.' : '';
        this.updateAudienceFields();
        this.formSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    },

    resetForm() {
        this.state.editingId = null;
        this.form.reset();
        this.form.elements.is_active.checked = true;
        if (this.state.isPlatformAdmin) this.form.elements.institution_id.value = '';
        document.getElementById('announcement-form-title').textContent = 'Create announcement';
        document.getElementById('announcement-submit').textContent = 'Publish announcement';
        document.getElementById('announcement-cancel-edit').hidden = true;
        document.getElementById('announcement-image-current').textContent = '';
        this.clearFormError();
        this.updateAudienceFields();
    },

    async handleSubmit(event) {
        event.preventDefault();
        this.clearFormError();
        const formData = new FormData(this.form);
        formData.set('is_active', this.form.elements.is_active.checked ? 'true' : 'false');

        const endpoint = this.state.editingId
            ? `/alumni/admin/announcements/${this.state.editingId}/`
            : '/alumni/admin/announcements/';
        const submitButton = document.getElementById('announcement-submit');
        submitButton.disabled = true;
        try {
            if (this.state.editingId) {
                await Api.patch(endpoint, formData);
                Utils.showToast('Announcement updated successfully.', 'success');
            } else {
                await Api.post(endpoint, formData);
                Utils.showToast('Announcement published successfully.', 'success');
            }
            this.resetForm();
            await this.loadAnnouncements();
        } catch (error) {
            const data = error.data || {};
            const message = data.detail ||
                Object.entries(data).map(([field, messages]) =>
                    `${field}: ${Array.isArray(messages) ? messages.join(' ') : messages}`
                ).join(' ') ||
                'Could not save announcement. Please try again.';
            this.showFormError(message);
        } finally {
            submitButton.disabled = false;
        }
    },

    showFormError(message) {
        const error = document.getElementById('announcement-form-error');
        error.textContent = message;
        error.hidden = false;
    },

    clearFormError() {
        const error = document.getElementById('announcement-form-error');
        error.textContent = '';
        error.hidden = true;
    }
};
