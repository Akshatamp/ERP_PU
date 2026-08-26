const StudentDetail = {

    state: {

        studentId: null,

        student: null,

        subjectRegistrations: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Extract student ID from URL path

        const pathParts = window.location.pathname.split('/').filter(Boolean);

        this.state.studentId = pathParts[pathParts.length - 1] || pathParts[pathParts.length - 2];



        if (!this.state.studentId || this.state.studentId === 'create') {

            window.location.href = '/students/';

            return;

        }



        this.bindEvents();

        this.loadStudentData();

    },



    bindEvents() {

        // Tab switching

        document.querySelectorAll('.tab-btn').forEach(btn => {

            btn.addEventListener('click', (e) => {

                const tabName = e.target.dataset.tab;

                this.switchTab(tabName);

                // Smooth scroll to active tab on mobile

                this.scrollToActiveTab(btn);

            });

        });



        // Back button

        document.getElementById('backBtn').addEventListener('click', () => {

            window.location.href = '/students/';

        });



        // Edit button

        const editBtn = document.getElementById('editBtn');

        if (editBtn) {

            editBtn.addEventListener('click', () => {

                window.location.href = `/students/create/?edit_id=${this.state.studentId}`;

            });

        }



        // Upload document button

        const uploadDocBtn = document.getElementById('uploadDocBtn');

        if (uploadDocBtn) {

            uploadDocBtn.addEventListener('click', () => this.openUploadModal());

        }



        // Modal events

        document.getElementById('modalClose').addEventListener('click', () => this.closeUploadModal());

        document.getElementById('cancelUpload').addEventListener('click', () => this.closeUploadModal());

        document.getElementById('uploadModal').addEventListener('click', (e) => {

            if (e.target.id === 'uploadModal') this.closeUploadModal();

        });

        document.getElementById('uploadForm').addEventListener('submit', (e) => this.handleUpload(e));



        // File upload zone

        this.setupFileUpload();

    },


    handleDocumentTypeChange(value) {
        console.log('handleDocumentTypeChange called with value:', value);
        const otherGroup = document.getElementById('otherDocumentTypeGroup');
        const otherInput = document.getElementById('otherDocumentTypeName');
        console.log('otherGroup element:', otherGroup);
        console.log('otherInput element:', otherInput);

        if (value === 'other') {
            console.log('Showing other document type input');
            if (otherGroup) otherGroup.style.display = 'block';
            if (otherInput) otherInput.setAttribute('required', 'required');
        } else {
            console.log('Hiding other document type input');
            if (otherGroup) otherGroup.style.display = 'none';
            if (otherInput) {
                otherInput.removeAttribute('required');
                otherInput.value = '';
            }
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



    async loadStudentData() {

        try {

            const student = await Api.get(`/student/students/${this.state.studentId}/`);



            console.log('=== LOAD STUDENT DATA DEBUG ===');
            console.log('Loading student with ID:', this.state.studentId);
            console.log('Type of this.state.studentId:', typeof this.state.studentId);
            console.log("Student received from API:", student);
            console.log("Student ID:", student.id);
            console.log("Student structure:", JSON.stringify(student, null, 2));
            console.log('=== END STUDENT DEBUG ===');



            this.student = student;



            console.log("Before render");



            this.renderStudentInfo(student);

        this.loadSubjectRegistrations();



            console.log("After render");



        } catch (error) {

            console.error(error);

            console.error(error.stack);

            Utils.showError('studentDetailContent', 'Failed to load student details', () => window.location.href = '/students/');

        }

    },



    async loadSubjectRegistrations() {

        try {

            const response = await Api.get(`/student/student-subject-registrations/?student_id=${this.state.studentId}`);

            this.state.subjectRegistrations = response.results || response;

            this.renderSubjectRegistrations();

        } catch (error) {

            console.error('Failed to load subject registrations:', error);

        }

    },



    async loadDocuments() {

        try {

            // Use the actual student database ID from the student object
            const studentDbId = this.student?.id || this.state.studentId;
            console.log('=== LOAD DOCUMENTS DEBUG ===');
            console.log('this.student:', this.student);
            console.log('this.state.studentId:', this.state.studentId);
            console.log('Using studentDbId:', studentDbId);
            console.log('Type of studentDbId:', typeof studentDbId);
            console.log('API URL:', `/student/documents/?doc_for=student&student=${studentDbId}`);

            const response = await Api.get(`/student/documents/?doc_for=student&student=${studentDbId}`);
            console.log('Documents API response:', response);
            console.log('Response structure:', JSON.stringify(response, null, 2));

            const documents = response.results || response;
            console.log('Documents to render:', documents);
            console.log('Number of documents:', documents ? documents.length : 0);
            console.log('=== END DEBUG ===');

            this.renderDocuments(documents);

        } catch (error) {

            console.error('Failed to load documents:', error);
            console.error('Error response:', error.response);

        }

    },



    renderStudentInfo(student) {

        // Update page header

        document.getElementById('studentName').textContent = `${student.user?.first_name || ''} ${student.user?.last_name || ''}`.trim() || 'N/A';

        document.getElementById('studentIdDisplay').textContent = student.student_id || 'N/A';

        document.getElementById('studentStatus').innerHTML = Utils.getStatusBadge(student.status || 'active');



        // Show edit button for admins - but never for graduated students:
        // their record is final/read-only once they have passed
        const canEdit = Auth.hasAnyRole('super_admin', 'admin_staff', 'hod')
            && student.status !== 'passed';

        document.getElementById('editBtn').style.display = canEdit ? 'inline-flex' : 'none';

        // Set quick link URLs with student_id parameter
        document.getElementById('attendanceLink').href = `/attendance/summary/?student_id=${this.state.studentId}`;
        document.getElementById('feeSummaryLink').href = `/fees/summary/?student_id=${this.state.studentId}`;



        // Render Profile tab

        this.renderProfileTab(student);



        // Render Academics tab

        this.renderAcademicsTab(student);



        // Render Parent Info tab

        this.renderParentTab(student);

    },



    renderProfileTab(student) {

        const profileHTML = `

            <div class="detail-grid">

                <div class="detail-group">

                    <h4 style="margin-bottom: 12px;">Personal Information</h4>

                    <div class="detail-item">

                        <span class="detail-label">Full Name</span>

                        <span class="detail-value">${Utils.escapeHtml((student.user?.first_name || '') + ' ' + (student.user?.last_name || '')).trim() || 'N/A'}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Student ID</span>

                        <span class="detail-value">${Utils.escapeHtml(student.student_id || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Email</span>

                        <span class="detail-value">${Utils.escapeHtml(student.user?.email || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Phone</span>

                        <span class="detail-value">${Utils.escapeHtml(student.phone || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Date of Birth</span>

                        <span class="detail-value">${Utils.formatDate(student.date_of_birth)}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Gender</span>

                        <span class="detail-value">${student.gender ? Utils.escapeHtml(student.gender.charAt(0).toUpperCase() + student.gender.slice(1)) : 'N/A'}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Blood Group</span>

                        <span class="detail-value">${student.blood_group ? Utils.escapeHtml(student.blood_group.toUpperCase()) : 'N/A'}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Category</span>

                        <span class="detail-value">${student.category ? Utils.escapeHtml(student.category.charAt(0).toUpperCase() + student.category.slice(1)) : 'N/A'}</span>

                    </div>

                </div>

                <div class="detail-group">

                    <h4 style="margin-bottom: 12px;">Contact & Address</h4>

                    <div class="detail-item">

                        <span class="detail-label">Nationality</span>

                        <span class="detail-value">${Utils.escapeHtml(student.nationality || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Religion</span>

                        <span class="detail-value">${student.religion ? Utils.escapeHtml(student.religion.charAt(0).toUpperCase() + student.religion.slice(1)) : 'N/A'}</span>

                    </div>

                    <div class="detail-item" style="flex-direction: column; align-items: flex-start;">

                        <span class="detail-label" style="margin-bottom: 8px;">Address</span>

                        <span class="detail-value" style="text-align: left; max-width: 100%;">${Utils.escapeHtml(student.address || 'N/A')}</span>

                    </div>

                    ${student.parent_info && student.parent_info.emergency_contact_name ? `

                    <div style="margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--border-color);">

                        <h5 style="margin-bottom: 8px;">Emergency Contact</h5>

                        <div class="detail-item">

                            <span class="detail-label">Name</span>

                            <span class="detail-value">${Utils.escapeHtml(student.parent_info.emergency_contact_name)}</span>

                        </div>

                        <div class="detail-item">

                            <span class="detail-label">Phone</span>

                            <span class="detail-value">${Utils.escapeHtml(student.parent_info.emergency_contact_phone)}</span>

                        </div>

                    </div>

                    ` : ''}

                </div>

            </div>

        `;

        document.getElementById('profileContent').innerHTML = profileHTML;

    },



    renderAcademicsTab(student) {

        const academicsHTML = `
            <div class="detail-grid">
                <div class="detail-group">
                    <h4 style="margin-bottom: 12px;">Academic Information</h4>
                    <div class="detail-item">
                        <span class="detail-label">Department</span>
                        <span class="detail-value">${Utils.escapeHtml(student.department_name || 'N/A')}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">Program</span>
                        <span class="detail-value">${Utils.escapeHtml(student.program_name || 'N/A')}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">Current Year</span>
                        <span class="detail-value">${Utils.escapeHtml(student.current_year_name || 'N/A')}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">Section</span>
                        <span class="detail-value">${Utils.escapeHtml(student.current_section_name || 'N/A')}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">Admission Date</span>
                        <span class="detail-value">${Utils.formatDate(student.admission_date)}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">Admission Type</span>
                        <span class="detail-value">${student.admission_type ? Utils.escapeHtml(student.admission_type.charAt(0).toUpperCase() + student.admission_type.slice(1)) : 'N/A'}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">Academic Year</span>
                        <span class="detail-value">${student.academic_year_name ? 'Year ' + student.academic_year_name : 'N/A'}</span>
                    </div>
                </div>
                <div class="detail-group">
                    <h4 style="margin-bottom: 12px;">Registered Subjects</h4>
                    <div id="subjectsList">
                        ${this.state.subjectRegistrations.length > 0 ? '' : '<p class="text-secondary">No subjects registered yet.</p>'}
                    </div>
                </div>
            </div>
        `;
        document.getElementById('academicsContent').innerHTML = academicsHTML;
        this.renderSubjectRegistrations();
    },



    renderSubjectRegistrations() {

        const container = document.getElementById('subjectsList');

        if (!container) return;



        if (this.state.subjectRegistrations.length === 0) {

            container.innerHTML = '<p class="text-secondary">No subjects registered yet.</p>';

            return;

        }



        const tableHTML = `

            <table class="table" style="margin-top: 12px;">

                <thead>

                    <tr>

                        <th>Code</th>

                        <th>Subject Name</th>

                        <th>Credits</th>

                        <th>Status</th>

                    </tr>

                </thead>

                <tbody>

                    ${this.state.subjectRegistrations.map(reg => `

                        <tr>

                            <td><span class="badge badge-info">${Utils.escapeHtml(reg.subject_code || '-')}</span></td>

                            <td>${Utils.escapeHtml(reg.subject_name || '-')}</td>

                            <td>${reg.credits || '-'}</td>

                            <td>${Utils.getStatusBadge(reg.status || 'active')}</td>

                        </tr>

                    `).join('')}

                </tbody>

            </table>

        `;

        container.innerHTML = tableHTML;

    },



    renderParentTab(student) {

        if (!student.parent_info) {

            document.getElementById('parentContent').innerHTML = '<p class="text-secondary">No parent information available.</p>';

            return;

        }



        const parent = student.parent_info;

        const parentHTML = `

            <div class="detail-grid">

                <div class="detail-group">

                    <h4 style="margin-bottom: 12px;">Father Information</h4>

                    <div class="detail-item">

                        <span class="detail-label">Name</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.father_name || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Occupation</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.father_occupation || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Phone</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.father_phone || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Email</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.father_email || 'N/A')}</span>

                    </div>

                </div>

                <div class="detail-group">

                    <h4 style="margin-bottom: 12px;">Mother & Guardian Information</h4>

                    <div class="detail-item">

                        <span class="detail-label">Mother Name</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.mother_name || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Mother Occupation</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.mother_occupation || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Mother Phone</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.mother_phone || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Guardian Name</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.guardian_name || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Guardian Phone</span>

                        <span class="detail-value">${Utils.escapeHtml(parent.guardian_phone || 'N/A')}</span>

                    </div>

                    <div class="detail-item">

                        <span class="detail-label">Annual Income</span>

                        <span class="detail-value">${parent.annual_income ? '₹' + Number(parent.annual_income).toLocaleString('en-IN') : 'N/A'}</span>

                    </div>

                </div>

            </div>

        `;

        document.getElementById('parentContent').innerHTML = parentHTML;

    },



    renderDocuments(documents) {

        const container = document.getElementById('documentsTableBody');

        if (!container) return;



        if (!documents || documents.length === 0) {

            container.innerHTML = '<tr><td colspan="5" class="text-center text-secondary">No documents uploaded</td></tr>';

            return;

        }



        container.innerHTML = documents.map(doc => `

            <tr>

                <td>${Utils.escapeHtml(doc.document_type || '-')}</td>

                <td>${Utils.escapeHtml(doc.file_name || '-')}</td>

                <td>${doc.file_size ? doc.file_size + ' KB' : '-'}</td>

                <td>${Utils.formatDate(doc.uploaded_at)}</td>

                <td>

                    <button class="btn btn-sm btn-secondary" onclick="StudentDetail.downloadDocument('${doc.id}')">

                        <i class="fas fa-download"></i>

                    </button>

                </td>

            </tr>

        `).join('');

    },



    formatFileSize(bytes) {

        if (!bytes) return '-';

        const sizes = ['Bytes', 'KB', 'MB', 'GB'];

        const i = Math.floor(Math.log(bytes) / Math.log(1024));

        return Math.round(bytes / Math.pow(1024, i) * 100) / 100 + ' ' + sizes[i];

    },



    switchTab(tabName) {

        // Update tab buttons

        document.querySelectorAll('.tab-btn').forEach(btn => {

            btn.classList.remove('active');

            if (btn.dataset.tab === tabName) {

                btn.classList.add('active');

            }

        });



        // Update tab content

        document.querySelectorAll('.tab-content').forEach(content => {

            content.classList.remove('active');

            if (content.id === `${tabName}Content`) {

                content.classList.add('active');

            }

        });

        // Load documents when switching to documents tab
        if (tabName === 'documents') {
            this.loadDocuments();
        }

    },



    scrollToActiveTab(activeTabBtn) {
        // On mobile, scroll the active tab into view
        if (window.innerWidth < 768 && activeTabBtn) {
            const tabsNav = activeTabBtn.closest('.tabs-nav');
            if (tabsNav) {
                const scrollLeft = activeTabBtn.offsetLeft - (tabsNav.offsetWidth / 2) + (activeTabBtn.offsetWidth / 2);
                tabsNav.scrollTo({
                    left: scrollLeft,
                    behavior: 'smooth'
                });
            }
        }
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
            console.log('Document type event listener set up');
        }

    },



    closeUploadModal() {

        const modal = document.getElementById('uploadModal');

        modal.classList.remove('active');

        document.getElementById('uploadForm').reset();

        document.getElementById('fileNameDisplay').style.display = 'none';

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



        const formData = new FormData();

        formData.append('file', fileInput.files[0]);

        formData.append('doc_for', 'student');

        const studentId = this.student?.id || this.state.studentId;
        formData.append('student', studentId);
        console.log('=== UPLOAD DOCUMENT DEBUG ===');
        console.log('this.student:', this.student);
        console.log('this.state.studentId:', this.state.studentId);
        console.log('Using studentId for upload:', studentId);
        console.log('Type of studentId:', typeof studentId);
        console.log('FormData student value:', studentId);

        const documentType = document.getElementById('documentType').value;
        formData.append('document_type', documentType);
        console.log('Document type:', documentType);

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
            console.log('Custom document type:', otherDocType);
        }

        formData.append('file_name', fileInput.files[0].name);
        console.log('File name:', fileInput.files[0].name);



        submitBtn.disabled = true;

        btnText.textContent = 'Uploading...';



        try {

            console.log('Sending document upload request...');
            console.log('FormData contents:');
            for (let [key, value] of formData.entries()) {
                console.log(`${key}:`, value);
            }

            const response = await Api.post('/student/documents/', formData);
            console.log('Upload response:', response);
            console.log('Upload response structure:', JSON.stringify(response, null, 2));
            console.log('=== END UPLOAD DEBUG ===');

            Utils.showToast('Document uploaded successfully', 'success');

            this.closeUploadModal();

            this.loadDocuments();

        } catch (error) {

            console.error('Upload error:', error);
            console.error('Error response:', error.response);
            console.error('Error data:', error.data);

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
    }

};

