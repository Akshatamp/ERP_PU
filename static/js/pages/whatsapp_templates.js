const WhatsAppTemplatesPage = {
    state: { items: [], editingId: null },
    init() {
        if (!Auth.requireAuth()) return;
        this.bindEvents();
        this.load();
    },
    bindEvents() {
        const btn = document.getElementById('createTemplateBtn');
        if (btn) btn.addEventListener('click', () => this.openModal());
    },
    async load() {
        try {
            const res = await Api.get('/notifications/whatsapp-templates/');
            this.state.items = res.results || res;
            this.render();
        } catch (e) {
            console.error(e);
        }
    },
    render() {
        const c = document.getElementById('templatesList');
        if (!this.state.items.length) {
            c.innerHTML = '<p class="text-secondary">No templates yet.</p>';
            return;
        }
        c.innerHTML = `<table class="table"><thead><tr>
            <th>Name</th><th>Lang</th><th>Category</th><th>Params</th><th>Active</th><th></th>
        </tr></thead><tbody>` + this.state.items.map(t => `
            <tr>
                <td>${Utils.escapeHtml(t.name)}</td>
                <td>${Utils.escapeHtml(t.language_code)}</td>
                <td>${Utils.escapeHtml(t.category)}</td>
                <td>${t.body_param_count}</td>
                <td>${t.is_active ? 'Yes' : 'No'}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="WhatsAppTemplatesPage.openModal(${t.id})">Edit</button>
                    <button class="btn btn-sm btn-danger" onclick="WhatsAppTemplatesPage.remove(${t.id})">Delete</button>
                </td>
            </tr>`).join('') + `</tbody></table>`;
    },
    openModal(id = null) {
        const modal = document.getElementById('templateModal');
        this.state.editingId = id;
        if (id) {
            const t = this.state.items.find(x => x.id === id);
            document.getElementById('tmplName').value = t.name;
            document.getElementById('tmplLang').value = t.language_code;
            document.getElementById('tmplCategory').value = t.category;
            document.getElementById('tmplParams').value = t.body_param_count;
            document.getElementById('tmplHeader').value = t.header_type;
            document.getElementById('tmplDesc').value = t.description || '';
            document.getElementById('tmplActive').checked = t.is_active;
            document.getElementById('tmplSubmitText').textContent = 'Update';
        } else {
            document.getElementById('templateForm').reset();
            document.getElementById('tmplLang').value = 'en_US';
            document.getElementById('tmplParams').value = 0;
            document.getElementById('tmplSubmitText').textContent = 'Save';
        }
        modal.classList.add('active');
    },
    closeModal() {
        document.getElementById('templateModal').classList.remove('active');
        this.state.editingId = null;
    },
    async handleSave(e) {
        e.preventDefault();
        const data = {
            name: document.getElementById('tmplName').value.trim(),
            language_code: document.getElementById('tmplLang').value.trim(),
            category: document.getElementById('tmplCategory').value,
            body_param_count: parseInt(document.getElementById('tmplParams').value || '0', 10),
            header_type: document.getElementById('tmplHeader').value,
            description: document.getElementById('tmplDesc').value.trim(),
            is_active: document.getElementById('tmplActive').checked,
        };
        try {
            if (this.state.editingId) {
                await Api.put(`/notifications/whatsapp-templates/${this.state.editingId}/`, data);
            } else {
                await Api.post('/notifications/whatsapp-templates/', data);
            }
            Utils.showToast('Saved', 'success');
            this.closeModal();
            this.load();
        } catch (err) {
            console.error(err);
            Utils.showToast('Save failed', 'danger');
        }
    },
    async remove(id) {
        if (!confirm('Delete template?')) return;
        try {
            await Api.delete(`/notifications/whatsapp-templates/${id}/`);
            this.load();
        } catch (e) {
            console.error(e);
        }
    }
};