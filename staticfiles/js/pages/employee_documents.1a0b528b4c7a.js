const EmployeeDocuments = {

    state: {
        documents: [],
        currentEmployee: null,
        employees: [],
        documentTypes: [
            { value: 'educational', label: 'Educational Certificate' },
            { value: 'experience', label: 'Experience Certificate' },
            { value: 'pan', label: 'PAN Card' },
            { value: 'aadhar', label: 'Aadhar Card' },
            { value: 'bank_proof', label: 'Bank Proof' },
            { value: 'joining_letter', label: 'Joining Letter' },
            { value: 'nd_a', label: 'NDA/Agreement' },
            { value: 'other', label: 'Other' }
        ]
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['super_admin', 'admin_staff', 'hr_manager', 'principal'].includes(role)) {
            Utils.showToast('Access denied', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        document.getElementById('uploadDocBtn').addEventListener('click', () => this.openUploadModal());
        document.getElementById('docSubmitBtn').addEventListener('click', () => this.submitDocument());
        document.getElementById('documentFile').addEventListener('change', (e) => this.handleFileSelect(e));

        // Filter listeners
        document.getElementById('employeeFilter').addEventListener('change', () => this.loadDocuments());
        document.getElementById('typeFilter').addEventListener('change', () => this.loadDocuments());
        document.getElementById('statusFilter').addEventListener('change', () => this.loadDocuments());
    },

    async loadInitialData() {
        try {
            // Load employees if HR or Admin
            const role = Auth.getRole();
            if (['hr_manager', 'super_admin', 'admin_staff'].includes(role)) {
                const empResponse = await Api.get('/hr/employees/', { limit: 100 });
                this.state.employees = empResponse.results || empResponse;
                this.populateEmployeeSelect();
            }

            await this.loadDocuments();
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    },

    populateEmployeeSelect() {
        const select = document.getElementById('employeeFilter');
        const uploadSelect = document.getElementById('docEmployee');
        select.innerHTML = '<option value="">All Employees</option>';
        uploadSelect.innerHTML = '<option value="">Select Employee</option>';

        this.state.employees.forEach(emp => {
            const name = `${emp.user_details?.first_name || ''} ${emp.user_details?.last_name || ''}`.trim() || emp.employee_id;
            select.innerHTML += `<option value="${emp.id}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
            uploadSelect.innerHTML += `<option value="${emp.id}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
        });
    },

    async loadDocuments() {
        const tbody = document.getElementById('documentsTableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading documents...</td></tr>';

        try {
            const params = {};
            const empFilter = document.getElementById('employeeFilter').value;
            const typeFilter = document.getElementById('typeFilter').value;
            const statusFilter = document.getElementById('statusFilter').value;

            if (empFilter) params.employee_id = empFilter;
            if (typeFilter) params.document_type = typeFilter;
            if (statusFilter) params.is_verified = statusFilter === 'verified';

            const response = await Api.get('/hr/documents/', params);
            this.state.documents = response.results || response;
            this.renderDocuments();
        } catch (error) {
            console.error('Failed to load documents:', error);
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load documents</td></tr>';
        }
    },

    renderDocuments() {
        const tbody = document.getElementById('documentsTableBody');

        if (!this.state.documents || this.state.documents.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No documents found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.documents.map(doc => {
            const docTypeLabel = this.state.documentTypes.find(t => t.value === doc.document_type)?.label || doc.document_type;

            return `
                <tr>
                    <td>${Utils.escapeHtml(doc.employee_name || '-')}</td>
                    <td><code>${Utils.escapeHtml(doc.employee_id || '-')}</code></td>
                    <td>${Utils.escapeHtml(docTypeLabel)}</td>
                    <td>${Utils.escapeHtml(doc.file_name || '-')}</td>
                    <td>${Utils.formatBytes(doc.file_size * 1024)}</td>
                    <td>${Utils.getStatusBadge(doc.is_verified ? 'Verified' : 'Pending')}</td>
                    <td>
                        <button type="button" class="btn btn-sm btn-light" onclick="EmployeeDocuments.downloadDocument(${doc.id})">
                            <i class="fas fa-download"></i>
                        </button>
                        ${!doc.is_verified ? `
                            <button type="button" class="btn btn-sm btn-success" onclick="EmployeeDocuments.verifyDocument(${doc.id})">
                                <i class="fas fa-check"></i> Verify
                            </button>
                        ` : ''}
                    </td>
                </tr>
            `;
        }).join('');
    },

    openUploadModal() {
        document.getElementById('uploadDocForm').reset();
        document.getElementById('fileNameDisplay').textContent = '';
        document.getElementById('uploadDocumentModal').classList.add('active');
    },

    handleFileSelect(e) {
        const file = e.target.files[0];
        if (file) {
            document.getElementById('fileNameDisplay').textContent = file.name;
        }
    },

    async submitDocument() {
        const form = document.getElementById('uploadDocForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const fileInput = document.getElementById('documentFile');
        if (!fileInput.files[0]) {
            Utils.showToast('Please select a file', 'warning');
            return;
        }

        const formData = new FormData();
        formData.append('file', fileInput.files[0]);
        formData.append('employee', document.getElementById('docEmployee').value);
        formData.append('document_type', document.getElementById('docType').value);
        formData.append('file_name', fileInput.files[0].name);
        formData.append('remarks', document.getElementById('docRemarks').value.trim());

        const btn = document.getElementById('docSubmitBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Uploading...';

        try {
            await Api.post('/hr/documents/', formData);
            Utils.showToast('Document uploaded successfully', 'success');
            document.getElementById('uploadDocumentModal').classList.remove('active');
            await this.loadDocuments();
        } catch (error) {
            Utils.showToast('Failed to upload document. ' + (error.data?.detail || ''), 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = 'Upload Document';
        }
    },

    async verifyDocument(id) {
        const confirmed = await Utils.confirm('Are you sure you want to verify this document?');
        if (!confirmed) return;

        try {
            await Api.post(`/hr/documents/${id}/verify/`, {});
            Utils.showToast('Document verified successfully', 'success');
            await this.loadDocuments();
        } catch (error) {
            Utils.showToast('Failed to verify document', 'danger');
        }
    },

    downloadDocument(id) {
        const token = Api.getAccessToken();
        if (!token) {
            Utils.showToast('Session expired. Please login again.', 'danger');
            return;
        }
        window.location.href = `/api/hr/documents/${id}/download/?token=${encodeURIComponent(token)}`;
    }
};
