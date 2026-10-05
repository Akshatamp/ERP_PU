const ElectiveSelections = {

    state: {
        selections: [],
        filter: 'pending',
        inFlight: false
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['hod', 'admin_staff', 'super_admin', 'principal'].includes(role)) {
            document.getElementById('accessDenied').style.display = 'block';
            return;
        }

        document.getElementById('approvalsSection').style.display = 'block';
        this.bindTabs();
        this.loadSelections();
    },

    bindTabs() {
        document.querySelectorAll('#selectionTabs .tab-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('#selectionTabs .tab-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this.state.filter = btn.dataset.status;
                this.renderSelections();
            });
        });
    },

    async loadSelections() {
        try {
            const response = await Api.get('/enrollment/elective-selections/');
            this.state.selections = response.results || response || [];
            this.renderSelections();
        } catch (error) {
            Utils.showToast('Failed to load elective selections', 'danger');
        }
    },

    renderSelections() {
        const tbody = document.getElementById('selectionsBody');
        let filtered = this.state.selections;
        if (this.state.filter === 'pending') {
            filtered = filtered.filter(s => !s.is_approved);
        }

        if (!filtered.length) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No elective selections found.</td></tr>';
            return;
        }

        tbody.innerHTML = filtered.map(sel => {
            const statusHtml = sel.is_approved
                ? '<span class="badge badge-success">Approved</span>'
                : '<span class="badge badge-warning">Pending</span>';

            const actionHtml = sel.is_approved
                ? '<span class="text-secondary">—</span>'
                : `
                    <div style="display: flex; gap: 8px;">
                        <button class="btn btn-sm btn-success" onclick="ElectiveSelections.approve(${sel.id})">
                            <i class="fas fa-check"></i> Approve
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="ElectiveSelections.reject(${sel.id})">
                            <i class="fas fa-times"></i> Reject
                        </button>
                    </div>`;

            return `
                <tr>
                    <td>${Utils.escapeHtml(sel.student_id || '')}</td>
                    <td>${Utils.escapeHtml(sel.student_name || '')}</td>
                    <td>${Utils.escapeHtml(sel.year_name || '')}</td>
                    <td>${Utils.escapeHtml(sel.elective_subject_name || '')}</td>
                    <td>${statusHtml}</td>
                    <td>${sel.created_at ? new Date(sel.created_at).toLocaleDateString() : '-'}</td>
                    <td>${actionHtml}</td>
                </tr>`;
        }).join('');
    },

    async approve(id) {
        if (this.state.inFlight) return;
        this.state.inFlight = true;
        try {
            await Api.patch(`/enrollment/elective-selections/${id}/approve/`, { is_approved: true });
            Utils.showToast('Elective selection approved', 'success');
            await this.loadSelections();
        } catch (error) {
            Utils.showToast('Failed to approve: ' + (error.data?.detail || error.message), 'danger');
        } finally {
            this.state.inFlight = false;
        }
    },

    async reject(id) {
        if (this.state.inFlight) return;
        const remarks = prompt('Remarks for rejection (optional):');
        if (remarks === null) return;

        this.state.inFlight = true;
        try {
            await Api.patch(`/enrollment/elective-selections/${id}/approve/`, {
                is_approved: false,
                remarks: remarks || ''
            });
            Utils.showToast('Elective selection rejected', 'success');
            await this.loadSelections();
        } catch (error) {
            Utils.showToast('Failed to reject: ' + (error.data?.detail || error.message), 'danger');
        } finally {
            this.state.inFlight = false;
        }
    }
};
