const Events = {
    state: {
        page: 1,
        isStudent: false,
        isPlatformAdmin: false,
        editingId: null,
        institutionId: '',
        institutions: [],
        roles: [],
        departments: [],
        sections: [],
        existingImages: [],
        removedImageIds: [],
        objectUrls: [],
        lightbox: null,
        eventCache: new Map(),
        search: '',
        status: '',
        fromDate: '',
        toDate: ''
    },

    init() {
        if (!Auth.requireAuth()) return;
        this.state.isStudent = Auth.hasRole('student');
        this.state.isPlatformAdmin = Auth.hasRole('platform_admin') || Auth.hasRole('super_admin');
        if (!this.state.isStudent) {
            const createButton = document.getElementById('createEventButton');
            if (createButton) createButton.style.display = 'inline-flex';
        }
        if (this.state.isPlatformAdmin) {
            const institutionFilter = document.getElementById('eventInstitutionFilter');
            if (institutionFilter) institutionFilter.style.display = 'block';
        }
        this.bindEvents();
        if (this.state.isStudent) {
            this.loadData();
        } else {
            this.loadDependencies();
        }
    },

    bindEvents() {
        const search = document.getElementById('eventSearch');
        if (search) {
            search.addEventListener('input', Utils.debounce(() => {
                this.state.search = search.value.trim();
                this.state.page = 1;
                this.loadData();
            }, 300));
        }
        const status = document.getElementById('eventStatusFilter');
        if (status) {
            status.addEventListener('change', () => {
                this.state.status = status.value;
                this.state.page = 1;
                this.loadData();
            });
        }
        const institution = document.getElementById('eventInstitutionFilter');
        if (institution) {
            institution.addEventListener('change', () => {
                this.state.institutionId = institution.value;
                this.state.page = 1;
                this.loadData();
            });
        }
        const fromDate = document.getElementById('eventFromDate');
        const toDate = document.getElementById('eventToDate');
        if (fromDate) {
            fromDate.addEventListener('change', () => {
                this.state.fromDate = fromDate.value;
                this.state.page = 1;
                this.loadData();
            });
        }
        if (toDate) {
            toDate.addEventListener('change', () => {
                this.state.toDate = toDate.value;
                this.state.page = 1;
                this.loadData();
            });
        }
        const reset = document.getElementById('resetEventFilters');
        if (reset) reset.addEventListener('click', () => this.resetFilters());
        const create = document.getElementById('createEventButton');
        if (create) create.addEventListener('click', () => this.openCreateModal());
        const closeDetail = document.getElementById('closeEventDetailModal');
        const closeDetailButton = document.getElementById('closeEventDetailButton');
        if (closeDetail) closeDetail.addEventListener('click', () => this.closeDetailModal());
        if (closeDetailButton) closeDetailButton.addEventListener('click', () => this.closeDetailModal());
        const closeForm = document.getElementById('closeEventFormModal');
        const cancelForm = document.getElementById('cancelEventForm');
        if (closeForm) closeForm.addEventListener('click', () => this.closeFormModal());
        if (cancelForm) cancelForm.addEventListener('click', () => this.closeFormModal());
        const save = document.getElementById('saveEventButton');
        if (save) save.addEventListener('click', () => this.saveEvent());
        const global = document.getElementById('eventIsGlobal');
        if (global) global.addEventListener('change', () => this.toggleAudienceFields());
        const images = document.getElementById('eventImages');
        if (images) images.addEventListener('change', () => this.renderImagePreview());
        const wall = document.getElementById('eventWall');
        if (wall) {
            wall.addEventListener('click', event => {
                const tile = event.target.closest('.event-wall-tile');
                if (!tile || !wall.contains(tile)) return;
                if (tile.dataset.empty) {
                    this.openEventWithoutImages(tile.dataset.eventId);
                    return;
                }
                this.openLightbox(tile.dataset.eventId, tile.dataset.lightboxIndex);
            });
        }
        const closeLightbox = document.getElementById('closeEventLightboxModal');
        if (closeLightbox) closeLightbox.addEventListener('click', () => this.closeLightbox());
        const lightboxActions = document.getElementById('eventLightboxActions');
        if (lightboxActions) {
            lightboxActions.addEventListener('click', event => {
                if (event.target.closest('#closeEventLightboxButton')) this.closeLightbox();
            });
        }
        const lightboxModal = document.getElementById('eventLightboxModal');
        if (lightboxModal) {
            lightboxModal.addEventListener('click', event => {
                if (event.target === lightboxModal) this.closeLightbox();
            });
        }
        const lightboxPrev = document.getElementById('eventLightboxPrev');
        const lightboxNext = document.getElementById('eventLightboxNext');
        if (lightboxPrev) lightboxPrev.addEventListener('click', () => this.lightboxStep(-1));
        if (lightboxNext) lightboxNext.addEventListener('click', () => this.lightboxStep(1));
        document.addEventListener('keydown', event => this.handleLightboxKeys(event));
    },

    handleLightboxKeys(event) {
        if (!this.state.lightbox) return;
        if (event.key === 'Escape') {
            event.stopPropagation();
            this.closeLightbox();
            return;
        }
        if (event.key === 'ArrowLeft') {
            event.preventDefault();
            this.lightboxStep(-1);
        } else if (event.key === 'ArrowRight') {
            event.preventDefault();
            this.lightboxStep(1);
        }
    },

    async loadDependencies() {
        try {
            const options = await Api.get('/events/audience-options/');
            this.state.roles = options.roles || [];
            this.state.departments = options.departments || [];
            this.state.sections = options.sections || [];
            this.renderAudienceOptions();
            if (this.state.isPlatformAdmin) {
                const institutions = await Api.get('/institutions/', { is_active: 'true', page_size: 100 });
                this.state.institutions = institutions.results || institutions || [];
                this.renderInstitutionOptions();
            }
        } catch (error) {
            this.renderError(error, 'Unable to load event options.');
        } finally {
            this.loadData();
        }
    },

    renderAudienceOptions() {
        this.renderOptions('eventRoleOptions', this.state.roles, 'role');
        this.renderOptions('eventDepartmentOptions', this.state.departments, 'department');
        this.renderOptions('eventSectionOptions', this.state.sections, 'section');
    },

    renderInstitutionOptions() {
        const filter = document.getElementById('eventInstitutionFilter');
        if (filter) {
            filter.innerHTML = '<option value="">All institutions</option>' + this.state.institutions.map(institution =>
                `<option value="${institution.id}">${Utils.escapeHtml(institution.name || institution.short_name)}</option>`
            ).join('');
            filter.value = this.state.institutionId;
        }
    },

    renderOptions(elementId, items, type) {
        const container = document.getElementById(elementId);
        if (!container) return;
        if (!items.length) {
            container.innerHTML = '<span class="text-secondary">No options available</span>';
            return;
        }
        container.innerHTML = items.map(item => {
            const label = item.display_name || item.name || item.year || item.code || `Option ${item.id}`;
            return `<label class="audience-option"><input type="checkbox" value="${item.id}" data-type="${type}"><span>${Utils.escapeHtml(label)}</span></label>`;
        }).join('');
    },

    resetFilters() {
        this.state.search = '';
        this.state.status = '';
        this.state.institutionId = '';
        this.state.fromDate = '';
        this.state.toDate = '';
        this.state.page = 1;
        document.getElementById('eventSearch').value = '';
        document.getElementById('eventInstitutionFilter').value = '';
        document.getElementById('eventStatusFilter').value = '';
        document.getElementById('eventFromDate').value = '';
        document.getElementById('eventToDate').value = '';
        this.loadData();
    },

    async loadData() {
        const wall = document.getElementById('eventWall');
        if (!wall) return;
        wall.innerHTML = '<div class="event-wall-status text-secondary">Loading...</div>';
        const params = { page: this.state.page };
        if (this.state.search) params.search = this.state.search;
        if (this.state.institutionId) params.institution_id = this.state.institutionId;
        if (this.state.status) params.status = this.state.status;
        if (this.state.fromDate) params.start_date = this.state.fromDate;
        if (this.state.toDate) params.end_date = this.state.toDate;
        try {
            const response = await Api.get('/events/', params);
            const events = response.results || response || [];
            this.renderEventGrid(events);
            const count = response.count || events.length;
            const totalPages = response.total_pages || Math.max(1, Math.ceil(count / 10));
            Utils.renderPagination('pagination-container', this.state.page, totalPages, 'Events.goToPage');
        } catch (error) {
            this.renderError(error, 'Unable to load events.');
        }
    },

    goToPage(page) {
        this.state.page = page;
        this.loadData();
    },

    renderEventGrid(events) {
        const wall = document.getElementById('eventWall');
        if (!wall) return;
        const cache = this.eventCache();
        cache.clear();
        if (!events.length) {
            wall.innerHTML = '<div class="event-wall-status text-secondary">No events found.</div>';
            return;
        }
        events.forEach(event => cache.set(Number(event.id), event));
        wall.innerHTML = this.wallHtml(this.wallTiles(events));
        this.refreshLightbox();
    },

    wallTiles(events) {
        const tiles = [];
        events.forEach(event => {
            const images = Array.isArray(event.images) ? event.images : [];
            if (!images.length) {
                tiles.push({ eventId: event.id, empty: true });
                return;
            }
            images.forEach((image, index) => {
                tiles.push({ eventId: event.id, image, index, total: images.length });
            });
        });
        return tiles;
    },

    wallHtml(tiles) {
        return tiles.map(tile => {
            if (tile.empty) {
                return `<button type="button" class="event-wall-tile event-wall-empty" data-event-id="${tile.eventId}" data-empty="true" title="This event has no images">
                    <i class="fas fa-image"></i>
                    <span>No images</span>
                </button>`;
            }
            const url = Utils.resolveMediaUrl(tile.image.image);
            return `<button type="button" class="event-wall-tile" data-event-id="${tile.eventId}" data-lightbox-index="${tile.index}" title="Open image ${tile.index + 1} of ${tile.total}">
                <img src="${Utils.escapeHtml(url)}" alt="Image ${tile.index + 1}" loading="lazy">
            </button>`;
        }).join('');
    },

    refreshLightbox() {
        const lightbox = this.state.lightbox;
        if (!lightbox) return;
        const event = this.eventCache().get(lightbox.eventId);
        if (!event) {
            this.closeLightbox();
            return;
        }
        lightbox.images = Array.isArray(event.images) ? event.images : [];
        lightbox.index = Math.min(lightbox.index, Math.max(lightbox.images.length - 1, 0));
        this.renderLightbox();
    },

    openLightbox(eventId, index) {
        const event = this.eventCache().get(Number(eventId));
        if (!event) return;
        const images = Array.isArray(event.images) ? event.images : [];
        if (!images.length) return;
        this.state.lightbox = {
            eventId: event.id,
            images,
            index: Math.min(Math.max(Number(index) || 0, 0), images.length - 1)
        };
        this.renderLightbox();
        document.getElementById('eventLightboxModal').classList.add('active');
    },

    openEventWithoutImages(eventId) {
        const event = this.eventCache().get(Number(eventId));
        if (!event) return;
        this.state.lightbox = { eventId: event.id, images: [], index: 0 };
        this.renderLightbox();
        document.getElementById('eventLightboxModal').classList.add('active');
    },

    lightboxEvent() {
        const lightbox = this.state.lightbox;
        if (!lightbox) return null;
        return this.eventCache().get(lightbox.eventId) || null;
    },

    eventCache() {
        if (!this.state.eventCache) this.state.eventCache = new Map();
        return this.state.eventCache;
    },

    renderLightbox() {
        const lightbox = this.state.lightbox;
        const event = this.lightboxEvent();
        if (!lightbox || !event) return;
        document.getElementById('eventLightboxTitle').textContent = event.title;
        const stage = document.getElementById('eventLightboxStage');
        const counter = document.getElementById('eventLightboxCounter');
        const hasImages = lightbox.images.length > 0;
        if (stage) stage.style.display = hasImages ? 'flex' : 'none';
        counter.style.display = hasImages ? 'block' : 'none';
        if (hasImages) {
            const image = lightbox.images[lightbox.index];
            const imageElement = document.getElementById('eventLightboxImage');
            imageElement.src = Utils.resolveMediaUrl(image.image);
            imageElement.alt = `${event.title} image ${lightbox.index + 1}`;
            counter.textContent = `Image ${lightbox.index + 1} of ${lightbox.images.length}`;
            const multiple = lightbox.images.length > 1;
            document.getElementById('eventLightboxPrev').style.display = multiple ? 'flex' : 'none';
            document.getElementById('eventLightboxNext').style.display = multiple ? 'flex' : 'none';
        }
        this.renderLightboxMessage(event);
        document.getElementById('eventLightboxActions').innerHTML = this.lightboxActionsHtml(event);
    },

    renderLightboxMessage(event) {
        const messageElement = document.getElementById('eventLightboxMessage');
        if (!messageElement) return;
        const message = (event.description || '').trim();
        if (!message) {
            messageElement.textContent = '';
            messageElement.style.display = 'none';
            return;
        }
        messageElement.textContent = message;
        messageElement.style.display = 'block';
    },

    lightboxActionsHtml(event) {
        const buttons = [
            `<button class="btn btn-sm btn-secondary" onclick="Events.viewEvent(${event.id})">Details</button>`
        ];
        if (!this.state.isStudent) {
            buttons.push(`<button class="btn btn-sm btn-primary" onclick="Events.editEvent(${event.id})">Edit</button>`);
            if (event.status === 'draft') {
                buttons.push(`<button class="btn btn-sm btn-success" onclick="Events.publishEvent(${event.id})">Publish</button>`);
            }
            buttons.push(`<button class="btn btn-sm btn-danger" onclick="Events.deleteEvent(${event.id})">Delete</button>`);
        }
        buttons.push('<button class="btn btn-secondary" id="closeEventLightboxButton">Close</button>');
        return buttons.join(' ');
    },

    lightboxStep(delta) {
        const lightbox = this.state.lightbox;
        if (!lightbox || lightbox.images.length < 2) return;
        const total = lightbox.images.length;
        lightbox.index = (lightbox.index + delta + total) % total;
        this.renderLightbox();
    },

    closeLightbox() {
        this.state.lightbox = null;
        const modal = document.getElementById('eventLightboxModal');
        if (modal) modal.classList.remove('active');
        const imageElement = document.getElementById('eventLightboxImage');
        if (imageElement) imageElement.removeAttribute('src');
        this.renderLightboxMessage({ description: '' });
    },

    galleryHtml(images, limit) {
        const list = Array.isArray(images) ? images : [];
        if (!list.length) return '<span class="event-gallery-empty">-</span>';
        const shown = list.slice(0, limit);
        const remaining = list.length - shown.length;
        const items = shown.map((image, index) => {
            const url = Utils.resolveMediaUrl(image.image);
            const more = index === shown.length - 1 && remaining > 0
                ? `<span class="event-gallery-more">+${remaining}</span>`
                : '';
            return `<a class="event-gallery-item" href="${Utils.escapeHtml(url)}" target="_blank" rel="noopener" title="Open image ${index + 1} of ${list.length}">
                <img src="${Utils.escapeHtml(url)}" alt="Event image ${index + 1}" loading="lazy">
                ${more}
            </a>`;
        }).join('');
        return `<div class="event-gallery">${items}</div>`;
    },

    audienceLabel(event) {
        if (event.is_global) return 'Everyone';
        const labels = [];
        if (event.target_role_names?.length) labels.push(`Roles: ${event.target_role_names.join(', ')}`);
        if (event.target_department_names?.length) labels.push(`Departments: ${event.target_department_names.join(', ')}`);
        if (event.target_section_names?.length) labels.push(`Sections: ${event.target_section_names.join(', ')}`);
        return labels.join(' | ') || 'No audience selected';
    },

    renderError(error, fallback) {
        const wall = document.getElementById('eventWall');
        if (!wall) return;
        const message = error?.data?.detail || error?.data?.message || fallback;
        wall.innerHTML = `<div class="event-wall-status text-danger">${Utils.escapeHtml(message)}</div>`;
    },

    async viewEvent(id) {
        this.closeLightbox();
        try {
            const event = await Api.get(`/events/${id}/`);
            const gallery = event.images?.length
                ? `<div class="event-gallery event-gallery-detail">${event.images.map((image, index) => {
                    const url = Utils.resolveMediaUrl(image.image);
                    return `<a class="event-gallery-item" href="${Utils.escapeHtml(url)}" target="_blank" rel="noopener" title="Open image ${index + 1} of ${event.images.length}"><img src="${Utils.escapeHtml(url)}" alt="Event image ${index + 1}"></a>`;
                }).join('')}</div>`
                : '';
            document.getElementById('eventDetailBody').innerHTML = `
                <h3>${Utils.escapeHtml(event.title)}</h3>
                <p>${Utils.escapeHtml(event.description || 'No description provided.')}</p>
                <div class="detail-grid">
                    <div><strong>Starts</strong><br>${Utils.formatDateTime(event.start_at)}</div>
                    <div><strong>Ends</strong><br>${event.end_at ? Utils.formatDateTime(event.end_at) : '-'}</div>
                    <div><strong>Venue</strong><br>${Utils.escapeHtml(event.venue || '-')}</div>
                    <div><strong>Audience</strong><br>${Utils.escapeHtml(this.audienceLabel(event))}</div>
                </div>
                ${gallery}`;
            document.getElementById('eventDetailModal').classList.add('active');
        } catch (error) {
            Utils.showToast(error?.data?.detail || 'Unable to load event details.', 'error');
        }
    },

    closeDetailModal() {
        document.getElementById('eventDetailModal').classList.remove('active');
    },

    openCreateModal() {
        this.state.editingId = null;
        document.getElementById('eventFormTitle').textContent = 'Create Event';
        document.getElementById('eventForm').reset();
        document.getElementById('eventId').value = '';
        document.getElementById('eventIsGlobal').checked = false;
        document.getElementById('eventFormError').style.display = 'none';
        this.resetImageSelection();
        this.clearAudienceSelections();
        this.toggleAudienceFields();
        document.getElementById('eventFormModal').classList.add('active');
    },

    async editEvent(id) {
        this.closeLightbox();
        try {
            const event = await Api.get(`/events/${id}/`);
            this.state.editingId = id;
            document.getElementById('eventFormTitle').textContent = 'Edit Event';
            document.getElementById('eventId').value = event.id;
            document.getElementById('eventTitle').value = event.title || '';
            document.getElementById('eventDescription').value = event.description || '';
            document.getElementById('eventStartAt').value = this.toDateTimeInput(event.start_at);
            document.getElementById('eventEndAt').value = this.toDateTimeInput(event.end_at);
            document.getElementById('eventVenue').value = event.venue || '';
            document.getElementById('eventIsGlobal').checked = !!event.is_global;
            this.setAudienceSelections(event);
            this.toggleAudienceFields();
            document.getElementById('eventImages').value = '';
            this.setExistingImages(event.images || []);
            document.getElementById('eventFormError').style.display = 'none';
            document.getElementById('eventFormModal').classList.add('active');
        } catch (error) {
            Utils.showToast(error?.data?.detail || 'Unable to load event.', 'error');
        }
    },

    setExistingImages(images) {
        this.state.removedImageIds = [];
        this.state.existingImages = images;
        this.renderImagePreview();
    },

    resetImageSelection() {
        this.releaseObjectUrls();
        this.state.removedImageIds = [];
        this.state.existingImages = [];
        this.state.newImageFiles = [];
        const preview = document.getElementById('eventImagePreview');
        if (preview) {
            preview.innerHTML = '';
            preview.style.display = 'none';
        }
    },

    releaseObjectUrls() {
        (this.state.objectUrls || []).forEach(url => URL.revokeObjectURL(url));
        this.state.objectUrls = [];
    },

    selectedNewImages() {
        const input = document.getElementById('eventImages');
        return input ? Array.from(input.files || []) : [];
    },

    renderImagePreview() {
        const preview = document.getElementById('eventImagePreview');
        if (!preview) return;
        this.releaseObjectUrls();
        const removed = new Set(this.state.removedImageIds || []);
        const keptExisting = (this.state.existingImages || []).filter(image => !removed.has(image.id));
        const newFiles = this.selectedNewImages();
        if (!keptExisting.length && !newFiles.length) {
            preview.innerHTML = '';
            preview.style.display = 'none';
            return;
        }
        const existingMarkup = keptExisting.map((image, index) => {
            const url = Utils.resolveMediaUrl(image.image);
            return `<div class="event-gallery-item">
                <img src="${Utils.escapeHtml(url)}" alt="Saved image ${index + 1}">
                <button type="button" class="event-gallery-remove" data-remove-image="${image.id}" title="Remove this image"><i class="fas fa-times"></i></button>
            </div>`;
        }).join('');
        const newMarkup = newFiles.map((file, index) => {
            const url = URL.createObjectURL(file);
            this.state.objectUrls.push(url);
            return `<div class="event-gallery-item">
                <img src="${Utils.escapeHtml(url)}" alt="New image ${index + 1}">
            </div>`;
        }).join('');
        preview.innerHTML = existingMarkup + newMarkup;
        preview.style.display = 'flex';
        preview.querySelectorAll('[data-remove-image]').forEach(button => {
            button.addEventListener('click', () => {
                const id = Number(button.dataset.removeImage);
                this.state.removedImageIds = this.state.removedImageIds || [];
                if (!this.state.removedImageIds.includes(id)) this.state.removedImageIds.push(id);
                this.renderImagePreview();
            });
        });
    },

    closeFormModal() {
        this.releaseObjectUrls();
        document.getElementById('eventFormModal').classList.remove('active');
    },

    toggleAudienceFields() {
        const global = document.getElementById('eventIsGlobal').checked;
        document.getElementById('eventAudienceFields').style.display = global ? 'none' : 'block';
    },

    toDateTimeInput(value) {
        if (!value) return '';
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return '';
        const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
        return localDate.toISOString().slice(0, 16);
    },

    selectedIds(elementId) {
        return Array.from(document.querySelectorAll(`#${elementId} input:checked`)).map(input => Number(input.value));
    },

    setAudienceSelections(event) {
        const selections = {
            eventRoleOptions: event.target_roles || [],
            eventDepartmentOptions: event.target_departments || [],
            eventSectionOptions: event.target_sections || []
        };
        Object.entries(selections).forEach(([elementId, ids]) => {
            const idSet = new Set(ids.map(Number));
            document.querySelectorAll(`#${elementId} input`).forEach(input => {
                input.checked = idSet.has(Number(input.value));
            });
        });
    },

    clearAudienceSelections() {
        document.querySelectorAll('#eventRoleOptions input, #eventDepartmentOptions input, #eventSectionOptions input').forEach(input => {
            input.checked = false;
        });
    },

    async saveEvent() {
        const button = document.getElementById('saveEventButton');
        const errorElement = document.getElementById('eventFormError');
        errorElement.style.display = 'none';
        button.disabled = true;
        const formData = new FormData();
        formData.append('title', document.getElementById('eventTitle').value.trim());
        formData.append('description', document.getElementById('eventDescription').value.trim());
        formData.append('start_at', document.getElementById('eventStartAt').value);
        const endAt = document.getElementById('eventEndAt').value;
        if (endAt) formData.append('end_at', endAt);
        formData.append('venue', document.getElementById('eventVenue').value.trim());
        formData.append('is_global', document.getElementById('eventIsGlobal').checked ? 'true' : 'false');
        formData.append('target_roles', JSON.stringify(this.selectedIds('eventRoleOptions')));
        formData.append('target_departments', JSON.stringify(this.selectedIds('eventDepartmentOptions')));
        formData.append('target_sections', JSON.stringify(this.selectedIds('eventSectionOptions')));
        this.selectedNewImages().forEach(file => formData.append('images_upload', file));
        if ((this.state.removedImageIds || []).length) {
            formData.append('remove_images', JSON.stringify(this.state.removedImageIds));
        }
        try {
            const id = this.state.editingId;
            if (id) {
                await Api.patch(`/events/${id}/`, formData);
                Utils.showToast('Event updated.', 'success');
            } else {
                await Api.post('/events/', formData);
                Utils.showToast('Event created.', 'success');
            }
            this.closeFormModal();
            this.state.page = 1;
            this.loadData();
        } catch (error) {
            const message = error?.data?.detail || Object.values(error?.data || {}).flat().join(' ') || 'Unable to save event.';
            errorElement.textContent = message;
            errorElement.style.display = 'block';
        } finally {
            button.disabled = false;
        }
    },

    async publishEvent(id) {
        const confirmed = await Utils.confirm('Publish this event and notify its audience?');
        if (!confirmed) return;
        try {
            const response = await Api.post(`/events/${id}/publish/`, {});
            Utils.showToast(response.message || 'Event published.', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast(error?.data?.detail || 'Unable to publish event.', 'error');
        }
    },

    async deleteEvent(id) {
        const confirmed = await Utils.confirm('Delete this event? Published notifications will be deactivated.');
        if (!confirmed) return;
        try {
            await Api.delete(`/events/${id}/`);
            Utils.showToast('Event deleted.', 'success');
            this.closeLightbox();
            this.loadData();
        } catch (error) {
            Utils.showToast(error?.data?.detail || 'Unable to delete event.', 'error');
        }
    }
};

document.addEventListener('DOMContentLoaded', () => Events.init());
