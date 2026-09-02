const Documents = {

    state: {

        page: 1,

        search: '',

        docForFilter: '',

        documentTypeFilter: '',

        statusFilter: '',

        documentTypes: [

            'sslc_marksheet', 'puc_marksheet', 'aadhar_card', 'pan_card',

            'transfer_certificate', 'conduct_certificate', 'migration_certificate',

            'income_certificate', 'caste_certificate', 'passport', 'other'

        ]

    },



    init() {

        if (!Auth.requireAuth()) return;

        // Show upload button for admins only (students cannot upload)
        if (Auth.hasAnyRole('super_admin', 'admin_staff', 'hod', 'principal')) {

            document.getElementById('uploadBtn').style.display = 'inline-flex';

        }

        // Students only ever see their own (student) documents - hide the
        // doc-for filter for them
        if (Auth.hasRole('student')) {
            const docForFilter = document.getElementById('docForFilter');
            if (docForFilter) docForFilter.style.display = 'none';
        }

        this.bindEvents();

        this.loadData();

    },



    bindEvents() {

        document.getElementById('uploadBtn').addEventListener('click', () => this.openUploadModal());

        const searchInput = document.getElementById('searchInput');

        searchInput.addEventListener('input', Utils.debounce((e) => {

            this.state.search = e.target.value.trim();

            this.state.page = 1;

            this.loadData();

        }, 300));

        document.getElementById('docForFilter').addEventListener('change', (e) => {

            this.state.docForFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });

        document.getElementById('documentTypeFilter').addEventListener('change', (e) => {

            this.state.documentTypeFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {

            this.state.statusFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });

        document.getElementById('resetFilters').addEventListener('click', () => {

            document.getElementById('searchInput').value = '';

            document.getElementById('docForFilter').value = '';

            document.getElementById('documentTypeFilter').value = '';

            document.getElementById('statusFilter').value = '';

            this.state.search = '';

            this.state.docForFilter = '';

            this.state.documentTypeFilter = '';

            this.state.statusFilter = '';

            this.state.page = 1;

            this.loadData();

        });

        document.getElementById('modalClose').addEventListener('click', () => this.closeUploadModal());

        document.getElementById('cancelUpload').addEventListener('click', () => this.closeUploadModal());

        document.getElementById('uploadModal').addEventListener('click', (e) => {

            if (e.target.id === 'uploadModal') this.closeUploadModal();

        });

        document.getElementById('uploadForm').addEventListener('submit', (e) => this.handleUpload(e));

        document.getElementById('docForStudent').addEventListener('change', (e) => {

            if (e.target.checked) {

                document.getElementById('studentSearchGroup').style.display = 'block';

                document.getElementById('employeeSearchGroup').style.display = 'none';

                document.getElementById('entityIdInput').placeholder = 'Enter Student ID';

            }

        });

        document.getElementById('docForEmployee').addEventListener('change', (e) => {

            if (e.target.checked) {

                document.getElementById('studentSearchGroup').style.display = 'none';

                document.getElementById('employeeSearchGroup').style.display = 'block';

                document.getElementById('entityIdInput').placeholder = 'Enter Employee ID';

                this.setEntityLookupFeedback('', '');

            }

        });

        // Live student name feedback for the entered Student ID
        const entityIdInput = document.getElementById('entityIdInput');
        if (entityIdInput) {
            entityIdInput.addEventListener('input', Utils.debounce((e) => {
                this.lookupEntityFeedback(e.target.value.trim());
            }, 400));
        }

        this.setupFileUpload();

    },


    handleDocumentTypeChange(value) {
        const otherGroup = document.getElementById('otherDocumentTypeGroup');
        const otherInput = document.getElementById('otherDocumentTypeName');
        if (value === 'other') {
            otherGroup.style.display = 'block';
            otherInput.setAttribute('required', 'required');
        } else {
            otherGroup.style.display = 'none';
            otherInput.removeAttribute('required');
            otherInput.value = '';
        }
    },


    setupFileUpload() {

        const uploadZone = document.getElementById('fileUploadZone');

        const fileInput = document.getElementById('documentFile');

        const fileNameDisplay = document.getElementById('fileNameDisplay');

        uploadZone.addEventListener('click', () => fileInput.click());

        fileInput.addEventListener('change', (e) => {

            if (e.target.files[0]) {

                fileNameDisplay.textContent = e.target.files[0].name;

                fileNameDisplay.style.display = 'block';

            }

        });

        uploadZone.addEventListener('dragover', (e) => {

            e.preventDefault();

            uploadZone.classList.add('dragover');

        });

        uploadZone.addEventListener('dragleave', () => {

            uploadZone.classList.remove('dragover');

        });

        uploadZone.addEventListener('drop', (e) => {

            e.preventDefault();

            uploadZone.classList.remove('dragover');

            if (e.dataTransfer.files[0]) {

                fileInput.files = e.dataTransfer.files;

                fileNameDisplay.textContent = e.dataTransfer.files[0].name;

                fileNameDisplay.style.display = 'block';

            }

        });

    },



    setupStudentUpload() {
        // For students: pre-fill their own student ID and simplify the form
        const user = Api.getUser();
        const studentProfile = user?.student_profile;
        const studentId = studentProfile?.student_id;

        if (studentId) {
            // Pre-fill student ID (read-only)
            const entityIdInput = document.getElementById('entityIdInput');
            if (entityIdInput) {
                entityIdInput.value = studentId;
                entityIdInput.readOnly = true;
            }

            // Hide employee option and doc_for radio buttons
            const docForStudent = document.getElementById('docForStudent');
            const docForEmployee = document.getElementById('docForEmployee');
            const studentSearchGroup = document.getElementById('studentSearchGroup');
            const employeeSearchGroup = document.getElementById('employeeSearchGroup');

            // Force student mode
            if (docForStudent) docForStudent.checked = true;
            if (docForEmployee) docForEmployee.disabled = true;
            if (docForStudent) docForStudent.disabled = true;

            // Show only student input group
            if (studentSearchGroup) studentSearchGroup.style.display = 'block';
            if (employeeSearchGroup) employeeSearchGroup.style.display = 'none';

            // Change label to indicate it's pre-filled
            const label = studentSearchGroup?.querySelector('label');
            if (label) label.textContent = 'Your Student ID';

            // Show the student's own name under the read-only ID
            const ownName = `${user.first_name || ''} ${user.last_name || ''}`.trim();
            if (ownName) {
                this.setEntityLookupFeedback(`<i class="fas fa-check-circle"></i> ${Utils.escapeHtml(ownName)}`, 'var(--success)');
            }
        }
    },

    setEntityLookupFeedback(html, color) {
        const feedback = document.getElementById('entityLookupFeedback');
        if (!feedback) return;
        feedback.innerHTML = html || '';
        feedback.style.color = color || '';
    },

    async lookupEntityFeedback(query) {
        const feedback = document.getElementById('entityLookupFeedback');
        if (!feedback) return;

        // Only student mode supports live lookup
        const docForStudent = document.getElementById('docForStudent');
        if (!docForStudent || !docForStudent.checked) {
            this.setEntityLookupFeedback('', '');
            return;
        }

        // Students' own read-only ID - nothing to look up
        const input = document.getElementById('entityIdInput');
        if (input && input.readOnly) return;

        if (!query) {
            this.setEntityLookupFeedback('', '');
            return;
        }

        this.state.lookupSeq = (this.state.lookupSeq || 0) + 1;
        const seq = this.state.lookupSeq;

        this.setEntityLookupFeedback('<i class="fas fa-spinner fa-spin"></i> Searching...', 'var(--text-secondary)');

        try {
            const resp = await Api.get('/student/students/', { search: query });
            // Ignore stale responses if the user kept typing
            if (seq !== this.state.lookupSeq) return;

            const students = resp.results || resp;
            const match = students.find(s => s.student_id && s.student_id.toLowerCase() === query.toLowerCase());

            if (match) {
                const fullName = `${match.first_name || ''} ${match.last_name || ''}`.trim() || 'Unknown name';
                const program = match.program_short_name || match.program_name || '';
                this.setEntityLookupFeedback(
                    `<i class="fas fa-check-circle"></i> ${Utils.escapeHtml(fullName)}${program ? ' — ' + Utils.escapeHtml(program) : ''}`,
                    'var(--success)'
                );
            } else {
                this.setEntityLookupFeedback('<i class="fas fa-times-circle"></i> No student found with this ID', 'var(--danger)');
            }
        } catch (error) {
            if (seq === this.state.lookupSeq) this.setEntityLookupFeedback('', '');
        }
    },



    async loadData() {

        Utils.showLoading('table-body');

        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.docForFilter) params.doc_for = this.state.docForFilter;

            if (this.state.documentTypeFilter) params.document_type = this.state.documentTypeFilter;

            if (this.state.statusFilter !== '') params.is_verified = this.state.statusFilter === 'verified';

            const response = await Api.get('/student/documents/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Documents.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load documents. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');

        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No documents found</td></tr>';

            return;

        }

        tbody.innerHTML = data.map(item => `

            <tr>

                <td>${item.id || '-'}</td>

                <td>

                    <div class="font-weight-bold">${Utils.escapeHtml(item.entity_name || '-')}</div>

                    <div class="text-secondary" style="font-size: 12px;">${item.doc_for === 'student' ? 'Student ID: ' + Utils.escapeHtml(item.entity_id || '-') : 'Employee ID: ' + Utils.escapeHtml(item.entity_id || '-')}</div>

                </td>

                <td>${this.formatDocumentType(item.document_type)}</td>

                <td>${Utils.escapeHtml(item.file_name || '-')}</td>

                <td>${item.file_size ? this.formatFileSize(item.file_size) : '-'}</td>

                <td>${Utils.formatDate(item.uploaded_at)}</td>

                <td>

                    <button class="btn btn-sm btn-secondary" onclick="Documents.downloadDocument('${item.id}')">

                        <i class="fas fa-download"></i>

                    </button>

                    <button class="btn btn-sm btn-danger" onclick="Documents.deleteDocument('${item.id}')" title="Delete">

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>

        `).join('');

    },



    formatDocumentType(type) {

        const labels = {

            'sslc_marksheet': 'SSLC Marksheet',

            'puc_marksheet': 'PUC/Diploma Marksheet',

            'aadhar_card': 'Aadhar Card',

            'pan_card': 'PAN Card',

            'transfer_certificate': 'Transfer Certificate',

            'conduct_certificate': 'Conduct Certificate',

            'migration_certificate': 'Migration Certificate',

            'income_certificate': 'Income Certificate',

            'caste_certificate': 'Caste Certificate',

            'passport': 'Passport',

            'other': 'Other'

        };

        return Utils.escapeHtml(labels[type] || type || '-');

    },



    formatFileSize(bytes) {

        if (!bytes) return '-';

        const sizes = ['Bytes', 'KB', 'MB', 'GB'];

        const i = Math.floor(Math.log(bytes) / Math.log(1024));

        return Math.round(bytes / Math.pow(1024, i) * 100) / 100 + ' ' + sizes[i];

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    openUploadModal() {

        const modal = document.getElementById('uploadModal');

        modal.classList.add('active');

        // Set up document type change event listener
        const documentTypeSelect = document.getElementById('documentType');
        if (documentTypeSelect) {
            // Remove any existing event listeners to avoid duplicates
            documentTypeSelect.removeEventListener('change', this.handleDocumentTypeChangeBound);
            // Create bound function
            this.handleDocumentTypeChangeBound = (e) => this.handleDocumentTypeChange(e.target.value);
            // Add event listener
            documentTypeSelect.addEventListener('change', this.handleDocumentTypeChangeBound);
        }

    },



    closeUploadModal() {

        const modal = document.getElementById('uploadModal');

        modal.classList.remove('active');

        document.getElementById('uploadForm').reset();

        document.getElementById('fileNameDisplay').style.display = 'none';

        document.getElementById('studentSearchGroup').style.display = 'block';

        document.getElementById('employeeSearchGroup').style.display = 'none';

        this.setEntityLookupFeedback('', '');

    },



    async handleUpload(e) {

        e.preventDefault();

        const form = e.target;

        const fileInput = document.getElementById('documentFile');

        const submitBtn = form.querySelector('button[type="submit"]');

        const btnText = submitBtn.querySelector('.btn-text');

        if (!fileInput.files[0]) {

            Utils.showToast('Please select a file to upload', 'warning');

            return;

        }

        const file = fileInput.files[0];
        const allowedExts = ['pdf', 'jpg', 'jpeg', 'png'];
        const ext = file.name.split('.').pop().toLowerCase();
        if (!allowedExts.includes(ext)) {
            Utils.showToast('Invalid file type. Only PDF, JPG, JPEG, and PNG are allowed.', 'danger');
            return;
        }
        if (file.size > 5 * 1024 * 1024) {
            Utils.showToast('File size cannot exceed 5MB.', 'danger');
            return;
        }

        const docFor = document.getElementById('docForStudent').checked ? 'student' : 'employee';

        const entityId = document.getElementById('entityIdInput').value.trim();

        if (!entityId) {

            Utils.showToast('Please enter Student/Employee ID', 'warning');

            return;

        }

        // Resolve entity_id string to a database FK ID before uploading

        let resolvedId = null;

        submitBtn.disabled = true;

        btnText.textContent = 'Resolving...';

        try {

            // For students uploading their own documents, use the current user's student profile
            if (Auth.hasRole('student') && docFor === 'student') {
                const user = Api.getUser();
                const studentProfileId = user?.student_profile?.id;
                if (studentProfileId) {
                    resolvedId = studentProfileId;
                } else {
                    // Fallback: search by student ID
                    const resp = await Api.get('/student/students/', { search: entityId });
                    const students = resp.results || resp;
                    if (students.length === 0) {
                        Utils.showToast('Student profile not found', 'danger');
                        return;
                    }
                    resolvedId = students[0].id;
                }
            } else if (docFor === 'student') {
                // Admin uploading for a student
                const resp = await Api.get('/student/students/', { search: entityId });
                const students = resp.results || resp;
                if (students.length === 0) {
                    Utils.showToast('Student not found with that ID', 'danger');
                    return;
                }
                resolvedId = students[0].id;
            } else {
                // For employees, search via the employee/hr endpoint
                const resp = await Api.get('/hr/employees/', { search: entityId });
                const employees = resp.results || resp;
                if (employees.length === 0) {
                    Utils.showToast('Employee not found with that ID', 'danger');
                    return;
                }
                resolvedId = employees[0].user_id || employees[0].id;
            }

        } catch (error) {

            Utils.showToast('Failed to look up ' + docFor, 'danger');

            submitBtn.disabled = false;

            btnText.textContent = 'Upload';

            return;

        }

        const formData = new FormData();

        formData.append('file', fileInput.files[0]);

        formData.append('doc_for', docFor);

        formData.append(docFor === 'student' ? 'student' : 'employee', resolvedId);

        const documentType = document.getElementById('documentType').value;
        formData.append('document_type', documentType);

        // If "other" is selected, include the custom document type name
        if (documentType === 'other') {
            const otherDocType = document.getElementById('otherDocumentTypeName').value.trim();
            if (!otherDocType) {
                Utils.showToast('Please specify the document type', 'warning');
                submitBtn.disabled = false;
                btnText.textContent = 'Upload';
                return;
            }
            formData.append('custom_document_type', otherDocType);
        }

        formData.append('file_name', fileInput.files[0].name);

        btnText.textContent = 'Uploading...';

        try {

            await Api.post('/student/documents/', formData);

            Utils.showToast('Document uploaded successfully', 'success');

            this.closeUploadModal();

            this.loadData();

        } catch (error) {

            Utils.showToast(error.data?.detail || 'Failed to upload document', 'danger');

        } finally {

            submitBtn.disabled = false;

            btnText.textContent = 'Upload';

        }

    },



    downloadDocument(docId) {
        const token = localStorage.getItem('access_token');
        if (!token) {
            Utils.showToast('Session expired. Please login again.', 'danger');
            return;
        }
        // Use direct navigation for reliable download
        window.location.href = `/api/student/documents/${docId}/download/?token=${encodeURIComponent(token)}`;
    },



    async verifyDocument(docId) {

        try {

            await Api.patch(`/student/documents/${docId}/`, { is_verified: true });

            Utils.showToast('Document verified successfully', 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast('Failed to verify document', 'danger');

        }

    },



    async deleteDocument(docId) {

        const confirmed = await Utils.confirm('Are you sure you want to delete this document?');

        if (!confirmed) return;

        try {

            await Api.delete(`/student/documents/${docId}/`);

            Utils.showToast('Document deleted successfully', 'success');

            this.loadData();

        } catch (error) {

            Utils.showToast('Failed to delete document', 'danger');

        }

    }

};