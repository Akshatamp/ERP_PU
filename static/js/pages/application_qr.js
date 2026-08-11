const ApplicationQR = {

    _items: [],

    init() {
        if (!Auth.requireAuth()) return;
        this.loadData();
    },

    async loadData() {
        const container = document.getElementById('qr-cards');
        container.innerHTML = '<div class="text-center text-secondary" style="padding: 40px;">Loading QR codes...</div>';

        try {
            const data = await Api.get('/admissions/qr/');
            this.render(Array.isArray(data) ? data : (data.results || []));
        } catch (error) {
            container.innerHTML = `
                <div class="card">
                    <div class="card-body">
                        <p class="text-center text-secondary">Failed to load QR codes. ${Utils.escapeHtml(error.data?.detail || 'Please try again.')}</p>
                    </div>
                </div>
            `;
        }
    },

    render(items) {
        this._items = items || [];
        const container = document.getElementById('qr-cards');

        if (!items || items.length === 0) {
            container.innerHTML = `
                <div class="card">
                    <div class="card-body">
                        <p>No active institutions found.</p>
                    </div>
                </div>
            `;
            return;
        }

        container.innerHTML = `
            <div class="row" style="gap: 1rem;">
                ${items.map((item, index) => `
                    <div class="card" style="max-width: 340px; flex: 1 1 300px;">
                        <div class="card-header">
                            <h3>${Utils.escapeHtml(item.name)}</h3>
                            <span class="text-secondary">${Utils.escapeHtml(item.short_name)}</span>
                        </div>
                        <div class="card-body" style="text-align: center;">
                            <img src="${item.qr_data_url}"
                                 alt="Application form QR code for ${Utils.escapeHtml(item.name)}"
                                 style="width: 220px; height: 220px; object-fit: contain; background: #fff; padding: 8px; border: 1px solid var(--border-soft); border-radius: 8px;">
                            <p class="text-secondary" style="margin-top: 1rem; word-break: break-all;">
                                ${Utils.escapeHtml(item.form_url)}
                            </p>
                            <button type="button" class="btn btn-primary" onclick="ApplicationQR.downloadQR(${index})"
                                    style="margin-top: 0.5rem;">
                                <i class="fas fa-download"></i> Download QR
                            </button>
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    },

    downloadQR(index) {
        const item = this._items[index];
        if (!item) return;
        const token = Api.getAccessToken() || '';
        const url = '/api/admissions/qr/' + encodeURIComponent(item.short_name) + '/download/?token=' + encodeURIComponent(token);
        window.open(url, '_blank');
    }
};
