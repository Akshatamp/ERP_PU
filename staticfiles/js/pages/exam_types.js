const ExamTypes = {
    state: {
        examTypes: [],
        editingId: null,
        deletingId: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (role !== 'super_admin' && role !== 'principal') {
            document.querySelector('.page-header').innerHTML = `
                <div class="card" style="padding: 40px; text-align: center;">
                    <i class="fas fa-exclamation-triangle" style="font-size: 48px; color: var(--warning);"></i>
                    <p style="margin-top: 16px;">Access Denied. You don't have permission to view this page.</p>
                </div>
            `;
            return;
        }

        this.bindEvents();
        this.loadExamTypes();
    },

    bindEvents() {
        document.getElementById('addExamTypeBtn').addEventListener('click', () => this.openAddModal());
        document.getElementById('saveBtn').addEventListener('click', () => this.saveExamType());
        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());
        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('confirmDeleteBtn').addEventListener('click', () => this.confirmDelete());
        document.getElementById('cancelDeleteBtn').addEventListener('click', () => this.closeDeleteModal());
        document.getElementById('deleteModalClose').addEventListener('click', () => this.closeDeleteModal());

        // Close modals on outside click
        document.getElementById('examTypeModal').addEventListener('click', (e) => {
            if (e.target.id === 'examTypeModal') this.closeModal();
        });
        document.getElementById('deleteModal').addEventListener('click', (e) => {
            if (e.target.id === 'deleteModal') this.closeDeleteModal();
        });
    },

    async loadExamTypes() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading exam types...</td></tr>';

        try {
            const response = await Api.get('/examination/exam-types/');
            this.state.examTypes = response.results || response;

            if (this.state.examTypes.length === 0) {
                tbody.innerHTML = `
                    <tr>
                        <td colspan="7" class="text-center text-secondary">
                            <div style="padding: 40px;">
                                <i class="fas fa-inbox" style="font-size: 48px; opacity: 0.5;"></i>
                                <p style="margin-top: 16px;">No exam types found</p>
                                <p style="font-size: 13px;">Click "Add Exam Type" to create one</p>
                            </div>
                        </td>
                    </tr>
                `;
                return;
            }

            tbody.innerHTML = this.state.examTypes.map(type => this.renderRow(type)).join('');
        } catch (error) {
            console.error('Failed to load exam types:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load exam types</td></tr>';
        }
    },

    renderRow(type) {
        return `
            <tr>
                <td><span class="badge badge-info">${Utils.escapeHtml(type.code)}</span></td>
                <td>${Utils.escapeHtml(type.name)}</td>
                <td>${type.max_marks}</td>
                <td>${type.pass_marks}</td>
                <td>${type.exam_duration_minutes}</td>
                <td>
                    ${type.is_active
                        ? '<span class="badge badge-success">Active</span>'
                        : '<span class="badge badge-secondary">Inactive</span>'
                    }
                </td>
                <td>
                    <button class="btn btn-sm btn-secondary" onclick="ExamTypes.openEditModal('${type.id}')">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="ExamTypes.openDeleteModal('${type.id}')">
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>
        `;
    },

    openAddModal() {
        this.state.editingId = null;
        document.getElementById('modalTitle').textContent = 'Add Exam Type';
        document.getElementById('examTypeForm').reset();
        document.getElementById('examTypeId').value = '';
        document.getElementById('is_active').checked = true;
        document.getElementById('examTypeModal').classList.add('active');
    },

    openEditModal(id) {
        const type = this.state.examTypes.find(t => t.id == id);
        if (!type) return;

        this.state.editingId = id;
        document.getElementById('modalTitle').textContent = 'Edit Exam Type';
        document.getElementById('examTypeId').value = type.id;
        document.getElementById('code').value = type.code;
        document.getElementById('name').value = type.name;
        document.getElementById('max_marks').value = type.max_marks;
        document.getElementById('pass_marks').value = type.pass_marks;
        document.getElementById('exam_duration_minutes').value = type.exam_duration_minutes;
        document.getElementById('description').value = type.description || '';
        document.getElementById('is_active').checked = type.is_active;
        document.getElementById('examTypeModal').classList.add('active');
    },

    async saveExamType() {
        const form = document.getElementById('examTypeForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const data = {
            code: document.getElementById('code').value.trim(),
            name: document.getElementById('name').value.trim(),
            max_marks: parseInt(document.getElementById('max_marks').value),
            pass_marks: parseInt(document.getElementById('pass_marks').value),
            exam_duration_minutes: parseInt(document.getElementById('exam_duration_minutes').value),
            description: document.getElementById('description').value.trim(),
            is_active: document.getElementById('is_active').checked
        };

        // Validation
        if (data.pass_marks > data.max_marks) {
            Utils.showToast('Pass marks cannot exceed max marks', 'danger');
            return;
        }

        const btn = document.getElementById('saveBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';

        try {
            if (this.state.editingId) {
                await Api.put(`/examination/exam-types/${this.state.editingId}/`, data);
                Utils.showToast('Exam type updated successfully', 'success');
            } else {
                await Api.post('/examination/exam-types/', data);
                Utils.showToast('Exam type created successfully', 'success');
            }
            this.closeModal();
            await this.loadExamTypes();
        } catch (error) {
            console.error('Failed to save exam type:', error);
            const errorMsg = error.data?.code?.[0] || error.data?.detail || 'Failed to save exam type';
            Utils.showToast(errorMsg, 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-save"></i> <span>Save</span>';
        }
    },

    closeModal() {
        document.getElementById('examTypeModal').classList.remove('active');
    },

    openDeleteModal(id) {
        this.state.deletingId = id;
        document.getElementById('deleteModal').classList.add('active');
    },

    closeDeleteModal() {
        document.getElementById('deleteModal').classList.remove('active');
        this.state.deletingId = null;
    },

    async confirmDelete() {
        if (!this.state.deletingId) return;

        const btn = document.getElementById('confirmDeleteBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Deleting...';

        try {
            await Api.delete(`/examination/exam-types/${this.state.deletingId}/`);
            Utils.showToast('Exam type deleted successfully', 'success');
            this.closeDeleteModal();
            await this.loadExamTypes();
        } catch (error) {
            console.error('Failed to delete exam type:', error);
            const errorMsg = error.data?.detail || error.data?.error || 'Failed to delete exam type';
            Utils.showToast(errorMsg, 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-trash"></i> <span>Delete</span>';
        }
    }
};
