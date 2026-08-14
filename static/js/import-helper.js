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
 */

const ImportHelper = {
    config: null,
    file: null,

    init(config) {
        this.config = config;
        const btn = document.getElementById('importBtn');
        if (!btn) return;

        if (config.roles && !Auth.hasAnyRole(...config.roles)) return;
        btn.style.display = 'inline-flex';
        this.bindEvents();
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
            this.resetResults();
        });
        document.getElementById('importValidateBtn').addEventListener('click', () => this.validate());
        document.getElementById('importConfirmBtn').addEventListener('click', () => this.importNow());

        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && modal.classList.contains('active')) this.closeModal();
        });
    },

    openModal() {
        const input = document.getElementById('importFileInput');
        input.value = '';
        this.file = null;
        this.resetResults();
        document.getElementById('importModal').classList.add('active');
    },

    closeModal() {
        document.getElementById('importModal').classList.remove('active');
    },

    resetResults() {
        const result = document.getElementById('importPreviewResult');
        result.style.display = 'none';
        result.innerHTML = '';
        document.getElementById('importConfirmBtn').style.display = 'none';
    },

    getFile() {
        if (!this.file) {
            Utils.showToast('Please select an .xlsx file first.', 'warning');
            return null;
        }
        return this.file;
    },

    downloadTemplate() {
        const token = Api.getAccessToken();
        const url = API_BASE_URL + this.config.templateUrl + '?token=' + encodeURIComponent(token || '');
        window.location.href = url;
    },

    async validate() {
        const file = this.getFile();
        if (!file) return;
        const result = await this.upload(file, true);
        this.renderResult(result, true);
    },

    async importNow() {
        const file = this.getFile();
        if (!file) return;
        const confirmed = await Utils.confirm('Import these rows now? This cannot be undone.');
        if (!confirmed) return;
        const result = await this.upload(file, false);
        this.renderResult(result, false);
    },

    async upload(file, preview) {
        const url = this.config.importUrl + (preview ? '?preview=true' : '');
        const validateBtn = document.getElementById('importValidateBtn');
        const confirmBtn = document.getElementById('importConfirmBtn');
        validateBtn.disabled = true;
        confirmBtn.disabled = true;
        this.showProgress(true, 0);
        try {
            const result = await Api.upload(url, file, 'file', {}, (pct) => this.setProgress(pct));
            this.showProgress(false);
            return result;
        } catch (error) {
            this.showProgress(false);
            Utils.showToast('Upload failed. ' + (error.data?.detail || 'Please try again.'), 'danger');
            return null;
        } finally {
            validateBtn.disabled = false;
            confirmBtn.disabled = false;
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

        container.innerHTML = html;
        container.style.display = 'block';

        if (preview) {
            confirmBtn.style.display = errors.length ? 'none' : 'inline-flex';
        } else {
            confirmBtn.style.display = 'none';
            if (this.config.onComplete) this.config.onComplete();
        }
    },
};
