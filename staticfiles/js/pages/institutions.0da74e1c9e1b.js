const Institutions = {

    state: {
        page: 1,
        search: '',
        isActive: '',
        editingId: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        if (Auth.hasAnyRole('platform_admin', 'super_admin')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }

        this.bindEvents();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('addBtn').addEventListener('click', () => this.openModal());

        const searchInput = document.getElementById('searchInput');
        searchInput.addEventListener('input', Utils.debounce((e) => {
            this.state.search = e.target.value.trim();
            this.state.page = 1;
            this.loadData();
        }, 300));

        document.getElementById('activeFilter').addEventListener('change', (e) => {
            this.state.isActive = e.target.value;
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('resetFilters').addEventListener('click', () => {
            document.getElementById('searchInput').value = '';
            document.getElementById('activeFilter').value = '';
            this.state.search = '';
            this.state.isActive = '';
            this.state.page = 1;
            this.loadData();
        });

        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
        document.getElementById('modal').addEventListener('click', (e) => {
            if (e.target.id === 'modal') this.closeModal();
        });
        document.getElementById('modalForm').addEventListener('submit', (e) => this.handleSubmit(e));
    },

    async loadData() {
        Utils.showLoading('table-body');

        try {
            const params = { page: this.state.page, search: this.state.search };
            if (this.state.isActive !== '') {
                params.is_active = this.state.isActive === 'true';
            }

            const response = await Api.get('/institutions/', params);
            this.renderTable(response.results || []);
            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Institutions.goTo');
        } catch (error) {
            Utils.showError('table-body', 'Failed to load institutions. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());
        }
    },

    renderTable(data) {
        const tbody = document.getElementById('table-body');

        if (!data || data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No institutions found</td></tr>';
            return;
        }

        const canManage = Auth.hasAnyRole('platform_admin', 'super_admin');
        const canViewQR = Auth.hasRole('platform_admin');

        tbody.innerHTML = data.map(item => `
            <tr>
                <td>${Utils.escapeHtml(item.name)}</td>
                <td>${Utils.escapeHtml(item.short_name)}</td>
                <td>${item.email ? Utils.escapeHtml(item.email) : '-'}</td>
                <td>${item.address ? Utils.escapeHtml(item.address) : '-'}</td>
                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>
                <td>${Utils.formatDate(item.created_at)}</td>
                <td class="actions-cell">
                    ${canViewQR ? `
                    <button class="btn btn-sm btn-info" onclick="Institutions.showQR('${Utils.escapeHtml(item.short_name)}', '${Utils.escapeHtml(item.name)}')" title="View Application Form QR">
                        <i class="fas fa-qrcode"></i>
                    </button>
                    ` : '-'}
                </td>
                <td class="actions-cell">
                    ${canManage ? `
                    <button class="btn btn-sm btn-primary" onclick="Institutions.openModal(${item.id})" title="Edit">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="Institutions.handleDelete(${item.id})" title="Delete">
                        <i class="fas fa-trash"></i>
                    </button>
                    ` : `
                    <button class="btn btn-sm btn-info" onclick="Institutions.openModal(${item.id})" title="View">
                        <i class="fas fa-eye"></i>
                    </button>
                    `}
                    ${Auth.hasRole('platform_admin') ? `
                    <button class="btn btn-sm btn-warning" onclick="Institutions.handleResetPassword(${item.id})" title="Reset Admin Password">
                        <i class="fas fa-key"></i>
                    </button>
                    ` : ''}
                </td>
            </tr>
        `).join('');
    },

    goTo(page) {
        this.state.page = page;
        this.loadData();
    },

    async showQR(shortName, name) {
        if (!Auth.hasRole('platform_admin')) return;

        let data;
        try {
            data = await Api.get('/admissions/qr/' + encodeURIComponent(shortName) + '/');
        } catch (error) {
            Utils.showToast(error.data?.detail || 'Failed to load QR code', 'danger');
            return;
        }

        const formUrl = data.form_url;

        const overlay = document.createElement('div');
        overlay.className = 'confirm-overlay';
        overlay.innerHTML = `
            <div class="confirm-box" style="max-width: 420px; text-align: center;">
                <h3 style="margin-bottom: 4px; color: var(--primary);">${Utils.escapeHtml(name)}</h3>
                <p style="font-size: 12px; color: var(--text-secondary); margin-bottom: 16px;">Application Form QR Code</p>
                <img src="${data.qr_data_url}" alt="Application form QR code for ${Utils.escapeHtml(name)}"
                     style="width: 240px; height: 240px; object-fit: contain; background: #fff; padding: 8px; border: 1px solid var(--border-soft); border-radius: 8px;">
                <p style="font-size: 12px; color: var(--text-secondary); margin-top: 16px; word-break: break-all;">${Utils.escapeHtml(formUrl)}</p>
                <div class="confirm-actions" style="justify-content: center; margin-top: 12px;">
                    <button class="btn btn-primary" id="qr-download">
                        <i class="fas fa-download"></i> Download QR
                    </button>
                    <button class="btn btn-secondary" id="qr-close">Close</button>
                </div>
            </div>
        `;
        document.body.appendChild(overlay);

        overlay.querySelector('#qr-download').onclick = () => {
            const token = Api.getAccessToken() || '';
            const url = '/api/admissions/qr/' + encodeURIComponent(data.short_name) + '/download/?token=' + encodeURIComponent(token);
            window.open(url, '_blank');
        };
        overlay.querySelector('#qr-close').onclick = () => overlay.remove();
        overlay.onclick = (e) => { if (e.target === overlay) overlay.remove(); };
    },

    async openModal(id = null) {
        const isFullEdit = Auth.hasAnyRole('platform_admin', 'super_admin');

        this.clearErrors();
        const modal = document.getElementById('modal');
        const form = document.getElementById('modalForm');
        const title = document.getElementById('modal-title');

        form.reset();
        document.getElementById('is_active').checked = true;
        this.state.editingId = id;

        if (id) {
            title.textContent = 'Edit Institution';
            try {
                const data = await Api.get('/institutions/' + id + '/');
                document.getElementById('name').value = data.name || '';
                document.getElementById('short_name').value = data.short_name || '';
                document.getElementById('email').value = data.email || '';
                document.getElementById('address').value = data.address || '';
                document.getElementById('is_active').checked = data.is_active !== false;
                const previewWrap = document.getElementById('logoPreviewWrap');
                const previewImg = document.getElementById('logoPreview');
                if (data.logo) {
                    previewImg.src = data.logo;
                    previewWrap.style.display = 'flex';
                } else {
                    previewImg.src = '';
                    previewWrap.style.display = 'none';
                }
                document.getElementById('modalForm').querySelector('.btn-text').textContent = 'Update';
            } catch (error) {
                Utils.showToast('Failed to load institution details', 'danger');
                return;
            }
        } else {
            title.textContent = 'Add Institution';
            document.getElementById('modalForm').querySelector('.btn-text').textContent = 'Save';
            document.getElementById('logoPreviewWrap').style.display = 'none';
            document.getElementById('logoPreview').src = '';
        }

        const inputs = form.querySelectorAll('input, textarea, button[type="submit"]');
        inputs.forEach(input => {
            if (id && !isFullEdit) {
                input.disabled = true;
            } else {
                input.disabled = false;
            }
        });

        modal.classList.add('active');
    },

    closeModal() {
        document.getElementById('modal').classList.remove('active');
        this.state.editingId = null;
        this.clearErrors();
    },

    clearErrors() {
        document.querySelectorAll('.error-text').forEach(el => el.textContent = '');
    },

    async handleSubmit(e) {
        e.preventDefault();
        if (!Auth.hasAnyRole('platform_admin', 'super_admin')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        const form = document.getElementById('modalForm');
        const btnText = form.querySelector('.btn-text');
        const submitBtn = form.querySelector('button[type="submit"]');
        submitBtn.disabled = true;
        btnText.textContent = 'Saving...';

        this.clearErrors();

        // Send as multipart FormData so the logo file can be uploaded
        const payload = new FormData();
        payload.append('name', document.getElementById('name').value.trim());
        payload.append('short_name', document.getElementById('short_name').value.trim());
        payload.append('email', document.getElementById('email').value.trim());
        payload.append('address', document.getElementById('address').value.trim());
        payload.append('is_active', document.getElementById('is_active').checked ? 'true' : 'false');

        const logoFile = document.getElementById('logo').files[0];
        if (logoFile) payload.append('logo', logoFile);

        try {
            if (this.state.editingId) {
                await Api.put('/institutions/' + this.state.editingId + '/', payload);
                Utils.showToast('Institution updated successfully', 'success');
            } else {
                const response = await Api.post('/institutions/', payload);
                if (response.admin_credentials) {
                    this.showCredentialsModal(response.admin_credentials);
                } else {
                    Utils.showToast('Institution created successfully', 'success');
                }
            }
            this.closeModal();
            this.state.page = 1;
            this.loadData();
        } catch (error) {
            if (error.data) {
                Object.keys(error.data).forEach(key => {
                    const errorEl = document.getElementById(key + '-error');
                    if (errorEl) {
                        errorEl.textContent = Array.isArray(error.data[key]) ? error.data[key].join(', ') : error.data[key];
                    }
                });
            } else {
                Utils.showToast('Failed to save institution', 'danger');
            }
        } finally {
            submitBtn.disabled = false;
            btnText.textContent = this.state.editingId ? 'Update' : 'Save';
        }
    },

    async handleResetPassword(id) {
        if (!Auth.hasRole('platform_admin')) {
            Utils.showToast('Only platform admin can reset admin passwords', 'danger');
            return;
        }

        const confirmed = await Utils.confirm('Reset the super admin password for this institution? The new password will be shown once.');
        if (!confirmed) return;

        try {
            const data = await Api.post('/institutions/' + id + '/reset-admin-password/');
            this.showCredentialsModal(data);
        } catch (error) {
            Utils.showToast(error.data?.error || 'Failed to reset password', 'danger');
        }
    },

    showCredentialsModal(creds) {
        const overlay = document.createElement('div');
        overlay.className = 'confirm-overlay';
        overlay.innerHTML = `
            <div class="confirm-box" style="max-width: 440px;">
                <h3 style="margin-bottom: 16px; color: var(--primary);">Admin Credentials</h3>
                <div style="background: var(--bg-secondary, #f5f5f5); padding: 16px; border-radius: 8px; margin-bottom: 16px;">
                    <p style="margin: 4px 0;"><strong>Email:</strong> ${Utils.escapeHtml(creds.email)}</p>
                    <p style="margin: 4px 0;"><strong>Username:</strong> ${Utils.escapeHtml(creds.username)}</p>
                    <p style="margin: 4px 0;"><strong>Password:</strong> <code style="font-size: 1.1em; background: #fff; padding: 2px 8px; border-radius: 4px;">${Utils.escapeHtml(creds.password)}</code></p>
                </div>
                <div class="confirm-actions">
                    <button class="btn btn-primary" id="creds-ok">OK</button>
                </div>
            </div>
        `;
        document.body.appendChild(overlay);
        overlay.querySelector('#creds-ok').onclick = () => overlay.remove();
        overlay.onclick = (e) => { if (e.target === overlay) overlay.remove(); };
    },

    async handleDelete(id) {
        if (!Auth.hasAnyRole('platform_admin', 'super_admin')) {
            Utils.showToast('You do not have permission to delete institutions', 'danger');
            return;
        }

        // Show custom delete options dialog
        const overlay = document.createElement('div');
        overlay.className = 'confirm-overlay';
        overlay.innerHTML = `
            <div class="confirm-box" style="max-width: 480px;">
                <h3 style="margin-bottom: 16px; color: var(--primary);">Delete Institution</h3>
                <p style="margin-bottom: 20px;">Choose delete option:</p>
                <div style="display: flex; flex-direction: column; gap: 12px; margin-bottom: 20px;">
                    <button class="btn btn-warning" id="temp-delete" style="width: 100%;">
                        <i class="fas fa-pause"></i> Temporary Delete (Deactivate)
                    </button>
                    <p style="font-size: 12px; color: var(--text-secondary); margin: 0;">Sets institution to inactive. Can be reactivated later.</p>
                    ${Auth.hasRole('platform_admin') ? `
                    <button class="btn btn-danger" id="perm-delete" style="width: 100%;">
                        <i class="fas fa-trash"></i> Permanent Delete
                    </button>
                    <p style="font-size: 12px; color: var(--text-secondary); margin: 0;">Completely removes institution and all data. Cannot be undone.</p>
                    ` : ''}
                </div>
                <div class="confirm-actions">
                    <button class="btn btn-secondary" id="cancel-delete">Cancel</button>
                </div>
            </div>
        `;
        document.body.appendChild(overlay);

        overlay.querySelector('#cancel-delete').onclick = () => overlay.remove();
        overlay.onclick = (e) => { if (e.target === overlay) overlay.remove(); };

        overlay.querySelector('#temp-delete').onclick = async () => {
            overlay.remove();
            try {
                await Api.delete('/institutions/' + id + '/');
                Utils.showToast('Institution deactivated successfully', 'success');
                this.loadData();
            } catch (error) {
                Utils.showToast('Failed to deactivate institution', 'danger');
            }
        };

        if (Auth.hasRole('platform_admin')) {
            overlay.querySelector('#perm-delete').onclick = async () => {
                overlay.remove();
                const confirmed = await Utils.confirm('Are you absolutely sure? This will permanently delete the institution and ALL associated data. This action cannot be undone!');
                if (!confirmed) return;

                try {
                    await Api.delete('/institutions/' + id + '/?permanent=true');
                    Utils.showToast('Institution permanently deleted successfully', 'success');
                    this.loadData();
                } catch (error) {
                    Utils.showToast(error.data?.error || 'Failed to permanently delete institution', 'danger');
                }
            };
        }
    }

};
