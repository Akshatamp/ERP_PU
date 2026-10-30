/**
 * Shared helper for the two-step Excel bulk-import flow.
 *
 * Usage from a page script:
 *   ImportHelper.init({
 *       importUrl: '/student/students/import/',
 *       templateUrl: '/student/students/import/template/',
 *       filename: 'students_import_template.xlsx',
 *       roles: ['super_admin', 'admin_staff'],
 *       onComplete: () => Page.loadData(),
 *   });
 *
 * The page template must include templates/partials/import_modal.html.
 *
 * Opt-in source documents (image + pdf) for importers that support them:
 *   ImportHelper.init({ ..., attachments: true, attachmentsUrl: '/app/import/batches/' });
 * For those importers the workbook stops being mandatory: any one of the workbook,
 * an image, or a PDF is enough. With no workbook there are no rows to import, so the
 * two-step Validate -> Confirm flow is replaced by a single Upload button and the
 * document is filed against the academic year and section chosen in the modal.
 * Importers that omit `attachments` keep the plain workbook-only modal.
 */

const ImportHelper = {
    config: null,
    file: null,
    image: null,
    pdf: null,
    docAcademicYear: null,
    docSection: null,
    uploading: false,
    attachmentBatches: [],

    init(config) {
        this.config = config;
        const btn = document.getElementById('importBtn');
        if (!btn) return;

        if (config.roles && !Auth.hasAnyRole(...config.roles)) return;
        btn.style.display = 'inline-flex';
        this.bindEvents();
    },

    hasAttachments() {
        return !!(this.config && this.config.attachments && this.config.attachmentsUrl);
    },

    hasAnyAttachment() {
        return this.hasAttachments() && !!(this.image || this.pdf);
    },

    /**
     * Single re-entrancy gate for the footer actions. The confirm dialog is
     * awaited before the request is sent, so without this a second click would
     * pass validation and stack a second dialog, then post an emptied form.
     */
    setBusy(busy) {
        this.uploading = busy;
        ['importValidateBtn', 'importConfirmBtn', 'importUploadOnlyBtn']
            .map(id => document.getElementById(id))
            .filter(Boolean)
            .forEach(btn => { btn.disabled = busy; });
    },

    bindEvents() {
        const modal = document.getElementById('importModal');

        document.getElementById('importBtn').addEventListener('click', () => this.openModal());
        document.getElementById('importModalClose').addEventListener('click', () => this.closeModal());
        document.getElementById('importCancelBtn').addEventListener('click', () => this.closeModal());
        modal.addEventListener('click', (e) => {
            if (e.target === modal) this.closeModal();
        });
        document.getElementById('importDownloadTemplate').addEventListener('click', () => this.downloadTemplate());
        document.getElementById('importFileInput').addEventListener('change', (e) => {
            this.file = e.target.files[0] || null;
            this.onSourceChanged();
        });
        document.getElementById('importValidateBtn').addEventListener('click', () => this.validate());
        document.getElementById('importConfirmBtn').addEventListener('click', () => this.importNow());

        if (this.hasAttachments()) {
            const block = document.getElementById('importAttachments');
            if (block) block.style.display = 'block';
            document.getElementById('importImageInput').addEventListener('change', (e) => {
                this.image = e.target.files[0] || null;
                this.onSourceChanged();
            });
            document.getElementById('importPdfInput').addEventListener('change', (e) => {
                this.pdf = e.target.files[0] || null;
                this.onSourceChanged();
            });
            document.getElementById('importUploadOnlyBtn').addEventListener('click', () => this.uploadDocument());
            document.getElementById('importDocAcademicYear').addEventListener('change', (e) => {
                this.docAcademicYear = e.target.value || null;
                this.docSection = null;
                this.loadDocSections();
            });
            document.getElementById('importDocSection').addEventListener('change', (e) => {
                this.docSection = e.target.value || null;
            });
        }

        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && modal.classList.contains('active')) this.closeModal();
        });
    },

    openModal() {
        const input = document.getElementById('importFileInput');
        input.value = '';
        this.file = null;
        this.resetAttachmentInputs();
        this.resetDocTarget();
        this.resetResults();
        document.getElementById('importModal').classList.add('active');
        if (this.hasAttachments()) {
            this.syncSourceMode();
            this.loadDocAcademicYears();
            this.loadAttachmentHistory();
        }
    },

    closeModal() {
        document.getElementById('importModal').classList.remove('active');
    },

    onSourceChanged() {
        this.resetResults();
        if (this.hasAttachments()) this.syncSourceMode();
    },

    /**
     * With no workbook there is nothing to preview, so the modal drops to a
     * single Upload action and asks which section the document belongs to.
     */
    syncSourceMode() {
        const documentOnly = !this.file;
        const target = document.getElementById('importDocTarget');
        if (target) target.style.display = documentOnly ? 'block' : 'none';

        const validateBtn = document.getElementById('importValidateBtn');
        const confirmBtn = document.getElementById('importConfirmBtn');
        const uploadBtn = document.getElementById('importUploadOnlyBtn');
        if (validateBtn) validateBtn.style.display = documentOnly ? 'none' : 'inline-flex';
        if (confirmBtn) confirmBtn.style.display = 'none';
        if (uploadBtn) uploadBtn.style.display = documentOnly ? 'inline-flex' : 'none';
    },

    resetResults() {
        const result = document.getElementById('importPreviewResult');
        result.style.display = 'none';
        result.innerHTML = '';
        document.getElementById('importConfirmBtn').style.display = 'none';
    },

    resetAttachmentInputs() {
        this.image = null;
        this.pdf = null;
        ['importImageInput', 'importPdfInput'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.value = '';
        });
    },

    resetDocTarget() {
        this.docAcademicYear = null;
        this.docSection = null;
        const yearSelect = document.getElementById('importDocAcademicYear');
        if (yearSelect) yearSelect.value = '';
        const sectionSelect = document.getElementById('importDocSection');
        if (!sectionSelect) return;
        sectionSelect.disabled = true;
        sectionSelect.innerHTML = '<option value="">-- Select Academic Year First --</option>';
    },

    /** Deselect the section after a successful store, keeping the file, the
     *  year and the already-loaded section options, so filing the same
     *  document against the next section is a single click. */
    clearDocSectionSelection() {
        this.docSection = null;
        const sectionSelect = document.getElementById('importDocSection');
        if (sectionSelect) sectionSelect.value = '';
    },

    async loadDocAcademicYears() {
        const select = document.getElementById('importDocAcademicYear');
        if (!select) return;
        try {
            const response = await Api.get('/academic/academic-years/');
            const years = response.results || response || [];
            select.innerHTML = '<option value="">-- Select Academic Year --</option>';
            years.forEach(year => {
                const option = document.createElement('option');
                option.value = year.id;
                option.textContent = Utils.escapeHtml(year.year);
                select.appendChild(option);
            });
        } catch (error) {
            select.innerHTML = '<option value="">Could not load academic years</option>';
        }
    },

    async loadDocSections() {
        const select = document.getElementById('importDocSection');
        const yearId = this.docAcademicYear;
        if (!select) return;
        if (!yearId) {
            select.disabled = true;
            select.innerHTML = '<option value="">-- Select Academic Year First --</option>';
            return;
        }
        select.disabled = false;
        select.innerHTML = '<option value="">Loading...</option>';
        try {
            const response = await Api.get('/academic/sections/?academic_year_id=' + encodeURIComponent(yearId));
            const sections = response.results || response || [];
            select.innerHTML = '<option value="">-- Select Section --</option>';
            if (!sections.length) {
                select.innerHTML = '<option value="">No sections for this academic year</option>';
                return;
            }
            sections.forEach(section => {
                const label = [
                    section.program_name,
                    'Year ' + section.year_number,
                    'Section ' + section.name
                ].filter(Boolean).join(' - ');
                const option = document.createElement('option');
                option.value = section.id;
                option.textContent = Utils.escapeHtml(label);
                select.appendChild(option);
            });
        } catch (error) {
            select.innerHTML = '<option value="">Could not load sections</option>';
        }
    },

    /**
     * Guard for the shared action buttons. Importers without attachments still
     * require the workbook; attachment-aware ones accept any single input.
     */
    canSubmit() {
        if (!this.hasAttachments()) {
            if (!this.file) {
                Utils.showToast('Please select an .xlsx file first.', 'warning');
                return false;
            }
            return true;
        }
        if (!this.file && !this.hasAnyAttachment()) {
            Utils.showToast('Choose at least one: the Excel file, an image, or a PDF.', 'warning');
            return false;
        }
        if (!this.file && (!this.docAcademicYear || !this.docSection)) {
            Utils.showToast('Select the academic year and section for this document.', 'warning');
            return false;
        }
        return true;
    },

    downloadTemplate() {
        const token = Api.getAccessToken();
        const url = API_BASE_URL + this.config.templateUrl + '?token=' + encodeURIComponent(token || '');
        window.location.href = url;
    },

    async validate() {
        if (this.uploading || !this.file) return;
        this.setBusy(true);
        try {
            if (!this.canSubmit()) return;
            const result = await this.upload(this.file, true);
            this.renderResult(result, true);
        } finally {
            this.setBusy(false);
        }
    },

    async importNow() {
        if (this.uploading || !this.file) return;
        this.setBusy(true);
        try {
            if (!this.canSubmit()) return;
            const confirmed = await Utils.confirm('Import these rows now? This cannot be undone.');
            if (!confirmed) return;
            const result = await this.upload(this.file, false);
            this.renderResult(result, false);
        } finally {
            this.setBusy(false);
        }
    },

    async uploadDocument() {
        if (this.uploading) return;
        this.setBusy(true);
        try {
            if (!this.canSubmit()) return;

            // Snapshot before awaiting: the file inputs stay editable during the
            // dialog and the request, and the in-flight payload must not follow them.
            const entries = [];
            if (this.image) entries.push({ field: 'image', file: this.image });
            if (this.pdf) entries.push({ field: 'pdf', file: this.pdf });
            const data = {
                academic_year_id: this.docAcademicYear,
                section_id: this.docSection,
            };
            const label = this.image ? this.image.name : (this.pdf ? this.pdf.name : 'Source document');

            const confirmed = await Utils.confirm(this.documentConfirmMessage());
            if (!confirmed) return;

            const result = await this.runUpload(entries, data);
            if (!result) return;

            this.renderDocumentResult(result, label);
            this.clearDocSectionSelection();
            this.loadAttachmentHistory();
        } finally {
            this.setBusy(false);
        }
    },

    /** Warn when the chosen section already has a stored document, which is
     *  easy to do now that the same file stays attached between uploads. */
    documentConfirmMessage() {
        const base = 'Store this source document now? It will be shown on the View Timetable page for the selected section.';
        const duplicate = (this.attachmentBatches || []).some(batch =>
            (batch.sections || []).map(String).includes(String(this.docSection))
        );
        if (!duplicate) return base;
        return 'A source document is already stored for this section. Store another one anyway?';
    },

    async upload(file, preview) {
        const url = this.config.importUrl + (preview ? '?preview=true' : '');
        const entries = [{ field: 'file', file }];
        if (this.hasAttachments()) {
            if (this.image) entries.push({ field: 'image', file: this.image });
            if (this.pdf) entries.push({ field: 'pdf', file: this.pdf });
        }
        return this.runUpload(entries, {}, url);
    },

    async runUpload(entries, data, url) {
        const target = url || this.config.importUrl;
        this.showProgress(true, 0);
        try {
            const result = await Api.uploadFiles(
                target, entries, data, (pct) => this.setProgress(pct)
            );
            this.showProgress(false);
            return result;
        } catch (error) {
            this.showProgress(false);
            const detail = error.data?.detail || error.data?.attachment_errors?.[0]?.message || 'Please try again.';
            Utils.showToast('Upload failed. ' + detail, 'danger');
            return null;
        }
    },

    showProgress(show, pct) {
        document.getElementById('importProgressWrap').style.display = show ? 'block' : 'none';
        if (show) this.setProgress(pct);
    },

    setProgress(pct) {
        document.getElementById('importProgressBar').style.width = pct + '%';
        document.getElementById('importProgressText').textContent = pct >= 100 ? 'Processing...' : 'Uploading... ' + pct + '%';
    },

    renderResult(result, preview) {
        const container = document.getElementById('importPreviewResult');
        const confirmBtn = document.getElementById('importConfirmBtn');

        if (!result) {
            container.style.display = 'none';
            confirmBtn.style.display = 'none';
            return;
        }

        const created = result.created || 0;
        const skipped = result.skipped || 0;
        const errors = result.errors || [];

        const heading = preview ? 'Validation Summary' : 'Import Result';
        const state = errors.length ? 'danger' : 'success';
        const stateText = errors.length
            ? errors.length + ' row(s) with errors - fix them and re-upload.'
            : 'All rows are valid.';

        let html = `
            <div class="alert alert-${state}" style="display: block; padding: 12px; border-radius: 6px;">
                <strong>${heading}:</strong> ${result.total || 0} row(s) processed.
                ${created} ready to be created, ${skipped} skipped, ${stateText}
            </div>`;

        if (errors.length) {
            html += `<div style="margin-top: 12px; max-height: 220px; overflow-y: auto; border: 1px solid var(--border-color); border-radius: 6px; background: var(--input-bg);">
                <div style="padding: 8px 12px; font-weight: 600; border-bottom: 1px solid var(--border-color);">Errors</div>`;
            errors.forEach(err => {
                const rowLabel = err.row ? 'Row ' + err.row : 'File';
                html += `<div style="padding: 8px 12px; border-bottom: 1px solid var(--border-color); font-size: 13px;">
                    <strong>${rowLabel}:</strong> ${Utils.escapeHtml(err.message)}
                </div>`;
            });
            html += `</div>`;
        }

        if (!preview && result.batch_id) {
            html += `<div class="alert alert-info" style="display: block; margin-top: 12px; padding: 12px; border-radius: 6px;">
                <strong>Source document stored.</strong> It is now shown on the View Timetable
                page for the section(s) this import populated.
            </div>`;
        } else if (!preview && result.attachment_stored === false) {
            html += `<div class="alert alert-warning" style="display: block; margin-top: 12px; padding: 12px; border-radius: 6px;">
                <strong>Source document was not stored.</strong> No timetable rows were imported,
                so there was no section to attach it to. The file is still selected below: fix the
                errors and import again, or add it on its own with the Upload button.
            </div>`;
        }

        container.innerHTML = html;
        container.style.display = 'block';

        if (preview) {
            confirmBtn.style.display = errors.length ? 'none' : 'inline-flex';
        } else {
            confirmBtn.style.display = 'none';
            if (result.batch_id) {
                this.resetAttachmentInputs();
                this.loadAttachmentHistory();
            }
            if (this.config.onComplete) this.config.onComplete();
        }
    },

    renderDocumentResult(result, label) {
        const container = document.getElementById('importPreviewResult');
        container.innerHTML = `
            <div class="alert alert-success" style="display: block; padding: 12px; border-radius: 6px;">
                <strong>Source document stored.</strong> ${Utils.escapeHtml(label)} is now shown on the
                View Timetable page for the section you selected.
            </div>
            <p class="text-secondary" style="margin: 10px 0 0; font-size: 13px;">
                The file is still attached. Pick another section and press Upload to file the same
                document against it, or close this window.
            </p>`;
        container.style.display = 'block';
        if (this.config.onComplete) this.config.onComplete();
    },

    async loadAttachmentHistory() {
        const container = document.getElementById('importAttachmentHistory');
        if (!container) return;

        container.style.display = 'block';
        container.innerHTML = '<div class="text-secondary" style="font-size: 13px;">Loading source documents...</div>';

        this.attachmentBatches = [];
        try {
            const result = await Api.get(this.config.attachmentsUrl);
            const batches = result.results || result || [];
            // Staff payloads carry section ids, which the duplicate warning needs.
            this.attachmentBatches = batches;
            if (!batches.length) {
                container.style.display = 'none';
                return;
            }

            let html = '<div style="border: 1px solid var(--border-color); border-radius: 6px; overflow: hidden;">'
                + '<div style="padding: 8px 12px; font-weight: 600; border-bottom: 1px solid var(--border-color);">'
                + 'Source documents from previous imports</div>';

            batches.forEach(batch => {
                const label = batch.source_filename || 'Timetable import';
                const created = batch.created_count || 0;
                const documentOnly = !batch.total_rows && !created;
                const summary = documentOnly
                    ? 'Source document only'
                    : created + ' entr' + (created === 1 ? 'y' : 'ies') + ' created';
                const meta = [
                    batch.academic_year_label,
                    summary,
                    (batch.section_names || []).join(', ')
                ].filter(Boolean).join(' &middot; ');

                html += '<div style="display: flex; gap: 12px; align-items: center; justify-content: space-between;'
                    + ' padding: 8px 12px; border-bottom: 1px solid var(--border-color); flex-wrap: wrap;">'
                    + '<div style="font-size: 13px; min-width: 0;">'
                    + '<strong>' + Utils.escapeHtml(label) + '</strong>'
                    + '<div class="text-secondary" style="font-size: 12px;">' + meta + '</div>'
                    + '</div><div style="display: flex; gap: 8px;">';

                if (batch.has_image) {
                    html += '<button type="button" class="btn btn-secondary" style="padding: 4px 10px; font-size: 12px;"'
                        + ' data-attachment-image="' + batch.id + '">'
                        + '<i class="fas fa-image"></i> <span>Image</span></button>';
                }
                if (batch.has_pdf) {
                    html += '<button type="button" class="btn btn-secondary" style="padding: 4px 10px; font-size: 12px;"'
                        + ' data-attachment-pdf="' + batch.id + '">'
                        + '<i class="fas fa-file-pdf"></i> <span>PDF</span></button>';
                }
                html += '<button type="button" class="btn btn-danger" style="padding: 4px 10px; font-size: 12px;"'
                    + ' data-attachment-delete="' + batch.id + '">'
                    + '<i class="fas fa-trash-can"></i> <span>Delete</span></button>';

                html += '</div></div>';
            });

            html += '</div>';
            container.innerHTML = html;

            container.querySelectorAll('[data-attachment-image]').forEach(btn => {
                btn.addEventListener('click', () => this.openAttachment(btn.dataset.attachmentImage, 'image'));
            });
            container.querySelectorAll('[data-attachment-pdf]').forEach(btn => {
                btn.addEventListener('click', () => this.openAttachment(btn.dataset.attachmentPdf, 'pdf'));
            });
            container.querySelectorAll('[data-attachment-delete]').forEach(btn => {
                btn.addEventListener('click', () => this.deleteAttachment(btn.dataset.attachmentDelete));
            });
        } catch (error) {
            container.style.display = 'none';
        }
    },

    openAttachment(batchId, kind) {
        const endpoint = this.config.attachmentsUrl + batchId + '/' + kind + '/';
        Api.openFile(endpoint).catch(() => {
            Utils.showToast('Could not open the attachment. Please try again.', 'danger');
        });
    },

    async deleteAttachment(batchId) {
        const confirmed = await Utils.confirm(
            'Delete this import record and its source documents? The imported timetable entries are kept.'
        );
        if (!confirmed) return;

        try {
            await Api.delete(this.config.attachmentsUrl + batchId + '/');
            Utils.showToast('Source document deleted.', 'success');
            this.loadAttachmentHistory();
        } catch (error) {
            Utils.showToast('Could not delete. ' + (error.data?.detail || 'Please try again.'), 'danger');
        }
    },
};
