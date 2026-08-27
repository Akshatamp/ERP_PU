const Assignments = {
    state: {
        page: 1,
        isFaculty: false,
        isStudent: false,
        isAdmin: false,
        academicYearFilter: '',
        subjectFilter: '',
        statusFilter: '',
        studentStatusFilter: '',
        academicYears: [],
        facultyAllocations: [],
        assignments: [],
        mySubmissions: {},
        selectedAssignmentForSubmit: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Determine user role
        this.state.isFaculty = Auth.hasRole('faculty');
        this.state.isAdmin = Auth.hasAnyRole('super_admin', 'admin_staff', 'principal', 'hod');
        this.state.isStudent = Auth.hasRole('student');

        this.bindEvents();
        this.loadDependencies();
    },

    bindEvents() {
        // Faculty filter events
        if (document.getElementById('academicYearFilter')) {
            document.getElementById('academicYearFilter').addEventListener('change', (e) => {
                this.state.academicYearFilter = e.target.value;
                this.state.subjectFilter = '';
                this.state.page = 1;

                const subjectSelect = document.getElementById('subjectFilter');
                subjectSelect.innerHTML = '<option value="">Subject</option>';
                subjectSelect.disabled = !e.target.value;

                if (e.target.value) {
                    this.loadFacultySubjects(e.target.value);
                }

                this.loadData();
            });

            document.getElementById('subjectFilter').addEventListener('change', (e) => {
                this.state.subjectFilter = e.target.value;
                this.state.page = 1;
                this.loadData();
            });

            document.getElementById('statusFilter').addEventListener('change', (e) => {
                this.state.statusFilter = e.target.value;
                this.state.page = 1;
                this.loadData();
            });

            document.getElementById('resetFilters').addEventListener('click', () => this.resetFacultyFilters());
        }

        // Student filter events
        if (document.getElementById('studentStatusFilter')) {
            document.getElementById('studentStatusFilter').addEventListener('change', (e) => {
                this.state.studentStatusFilter = e.target.value;
                this.state.page = 1;
                this.loadData();
            });

            document.getElementById('resetStudentFilters').addEventListener('click', () => this.resetStudentFilters());
        }

        // Create button
        if (document.getElementById('createBtn')) {
            document.getElementById('createBtn').addEventListener('click', () => {
                window.location.href = '/assignments/create/';
            });
        }

        // Submit modal events
        document.getElementById('submitModalClose').addEventListener('click', () => this.closeSubmitModal());
        document.getElementById('cancelSubmitBtn').addEventListener('click', () => this.closeSubmitModal());
        document.getElementById('submitModal').addEventListener('click', (e) => {
            if (e.target.id === 'submitModal') this.closeSubmitModal();
        });
        document.getElementById('submitAssignmentBtn').addEventListener('click', () => this.submitAssignment());

        // File upload for submission
        const fileZone = document.getElementById('submissionFileZone');
        if (fileZone) {
            fileZone.addEventListener('click', () => document.getElementById('submissionFile').click());
            fileZone.addEventListener('dragover', (e) => {
                e.preventDefault();
                fileZone.style.borderColor = 'var(--primary)';
                fileZone.style.background = '#f0f7ff';
            });
            fileZone.addEventListener('dragleave', () => {
                fileZone.style.borderColor = '';
                fileZone.style.background = '';
            });
            fileZone.addEventListener('drop', (e) => {
                e.preventDefault();
                fileZone.style.borderColor = '';
                fileZone.style.background = '';
                if (e.dataTransfer.files.length > 0) {
                    document.getElementById('submissionFile').files = e.dataTransfer.files;
                    this.handleFileSelection();
                }
            });
        }

        document.getElementById('submissionFile').addEventListener('change', () => this.handleFileSelection());
        document.getElementById('removeSubmissionFile').addEventListener('click', () => {
            document.getElementById('submissionFile').value = '';
            document.getElementById('submissionFilePreview').style.display = 'none';
            document.getElementById('submissionFileZone').style.display = 'block';
        });

        // View submission modal
        document.getElementById('viewModalClose').addEventListener('click', () => this.closeViewModal());
        document.getElementById('closeViewBtn').addEventListener('click', () => this.closeViewModal());
        document.getElementById('viewSubmissionModal').addEventListener('click', (e) => {
            if (e.target.id === 'viewSubmissionModal') this.closeViewModal();
        });
    },

    async loadDependencies() {
        try {
            if (this.state.isFaculty) {
                // Faculty: hide the AY filter and load subjects from ALL their
                // active allocations (allocations may sit in a different
                // academic year than the auto-selected "current" one)
                const ayFilter = document.getElementById('academicYearFilter');
                if (ayFilter) ayFilter.style.display = 'none';
                this.loadFacultySubjects(null);
            } else {
                const response = await Api.get('/academic/academic-years/');
                this.state.academicYears = response.results || response;

                // Populate academic year filters (for admin view)
                const facultyYearSelect = document.getElementById('academicYearFilter');
                if (facultyYearSelect) {
                    facultyYearSelect.innerHTML = '<option value="">Academic Year</option>';
                    this.state.academicYears.forEach(year => {
                        const option = document.createElement('option');
                        option.value = year.id;
                        option.textContent = Utils.escapeHtml(year.year);
                        facultyYearSelect.appendChild(option);
                    });

                    // Auto-select current academic year
                    const currentYear = this.state.academicYears.find(y => y.is_current);
                    if (currentYear) {
                        facultyYearSelect.value = currentYear.id;
                        this.state.academicYearFilter = currentYear.id;
                        if (this.state.isAdmin) {
                            this.loadFacultySubjects(currentYear.id);
                        }
                    }
                }
            }
        } catch (error) {
            console.error('Failed to load dependencies:', error);
        }

        this.loadData();
    },

    async loadFacultySubjects(academicYearId) {
        try {
            const user = Api.getUser();
            let url = `/academic/faculty-subject-allocations/?faculty=${user.id}&is_active=true`;
            if (academicYearId) {
                url += `&academic_year=${academicYearId}`;
            }
            const response = await Api.get(url);
            this.state.facultyAllocations = response.results || response;

            // Get unique course subjects
            const uniqueSubjects = [];
            const subjectIds = new Set();
            this.state.facultyAllocations.forEach(alloc => {
                if (!subjectIds.has(alloc.course_subject)) {
                    subjectIds.add(alloc.course_subject);
                    uniqueSubjects.push({
                        id: alloc.course_subject,
                        subject_code: alloc.subject_code,
                        subject_name: alloc.subject_name,
                        section_name: alloc.section_name
                    });
                }
            });

            const select = document.getElementById('subjectFilter');
            select.innerHTML = '<option value="">Subject</option>';
            select.disabled = false;

            uniqueSubjects.forEach(subject => {
                const option = document.createElement('option');
                option.value = subject.id;
                option.textContent = `${Utils.escapeHtml(subject.subject_code)} - ${Utils.escapeHtml(subject.subject_name)}`;
                select.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load subjects:', error);
        }
    },

    async loadData() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">Loading...</td></tr>';

        try {
            if (this.state.isFaculty || this.state.isAdmin) {
                await this.loadFacultyAssignments();
            } else if (this.state.isStudent) {
                await this.loadStudentAssignments();
            } else {
                tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No assignments available for your role</td></tr>';
            }
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load assignments</td></tr>';
            console.error('Failed to load data:', error);
        }
    },

    async loadFacultyAssignments() {
        const tbody = document.getElementById('tableBody');

        try {
            const params = { page: this.state.page };
            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;
            if (this.state.subjectFilter) params.course_subject = this.state.subjectFilter;
            if (this.state.statusFilter) params.status = this.state.statusFilter;

            const response = await Api.get('/assignment/assignments/', params);
            this.state.assignments = response.results || [];

            this.renderFacultyTable();

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Assignments.goTo');
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load assignments</td></tr>';
            throw error;
        }
    },

    async loadStudentAssignments() {
        const tbody = document.getElementById('tableBody');

        try {
            const params = { page: this.state.page };
            if (this.state.studentStatusFilter) {
                params.submission_status = this.state.studentStatusFilter;
            }

            const response = await Api.get('/assignment/my-assignments/', params);
            this.state.assignments = Array.isArray(response) ? response : (response.results || []);

            // Load my submissions
            const subResponse = await Api.get('/assignment/assignment-submissions/?student=' + Api.getUser().id);
            this.state.mySubmissions = {};
            (subResponse.results || subResponse).forEach(sub => {
                this.state.mySubmissions[sub.assignment] = sub;
            });

            this.renderStudentTable();

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Assignments.goTo');
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-danger">Failed to load assignments</td></tr>';
            throw error;
        }
    },

    renderFacultyTable() {
        const tbody = document.getElementById('tableBody');

        if (this.state.assignments.length === 0) {
            tbody.innerHTML = '<tr><td colspan="9" class="text-center text-secondary">No assignments found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.assignments.map(assignment => {
            const dueDate = assignment.due_date ? new Date(assignment.due_date) : null;
            const isPastDue = dueDate && dueDate < new Date();

            return `
                <tr>
                    <td>
                        <div class="font-weight-bold">${Utils.escapeHtml(assignment.title)}</div>
                        ${assignment.description ? `<div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(assignment.description.substring(0, 60))}${assignment.description.length > 60 ? '...' : ''}</div>` : ''}
                    </td>
                    <td>
                        <span class="badge badge-info">${Utils.escapeHtml(assignment.subject_code || '-')}</span>
                        ${assignment.section_name ? `<span style="margin-left: 8px;" class="text-secondary">Sec ${Utils.escapeHtml(assignment.section_name)}</span>` : ''}
                    </td>
                    <td>${this.getAssignmentTypeBadge(assignment.assignment_type)}</td>
                    <td>
                        ${dueDate ? Utils.formatDateTime(assignment.due_date) : '-'}
                        ${isPastDue ? '<br><span class="late-warning-badge">PAST DUE</span>' : ''}
                    </td>
                    <td>${assignment.total_submissions || 0}</td>
                    <td>${Utils.getStatusBadge(assignment.status || 'draft')}</td>
                    <td>${assignment.max_marks || '-'}</td>
                    <td>
                        <button class="btn btn-sm btn-info" onclick="Assignments.viewSubmissions('${assignment.id}')">
                            <i class="fas fa-users"></i> Submissions
                        </button>
                        ${assignment.status === 'draft' ? `
                            <button class="btn btn-sm btn-success" onclick="Assignments.publishAssignment('${assignment.id}')">
                                <i class="fas fa-paper-plane"></i> Publish
                            </button>
                        ` : ''}
                    </td>
                </tr>
            `;
        }).join('');
    },

    renderStudentTable() {
        const tbody = document.getElementById('tableBody');

        if (this.state.assignments.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No assignments found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.assignments.map(assignment => {
            const submission = this.state.mySubmissions[assignment.id];
            const dueDate = assignment.due_date ? new Date(assignment.due_date) : null;
            const isPastDue = dueDate && dueDate < new Date();
            const isLate = submission && new Date(submission.submitted_at) > dueDate;

            const submissionStatus = this.getSubmissionStatus(assignment, submission);
            const isLateRow = isPastDue && !submission;

            // Determine if submission is still allowed
            const canSubmit = !submission || (submission.status === 'reverted');

            return `
                <tr class="${isLateRow ? 'late-submission-row' : ''}">
                    <td>
                        <div class="font-weight-bold">${Utils.escapeHtml(assignment.title)}</div>
                        ${assignment.description ? `<div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(assignment.description.substring(0, 60))}${assignment.description.length > 60 ? '...' : ''}</div>` : ''}
                    </td>
                    <td><span class="badge badge-info">${Utils.escapeHtml(assignment.subject_code || '-')}</span></td>
                    <td>${this.getAssignmentTypeBadge(assignment.assignment_type)}</td>
                    <td>
                        ${dueDate ? Utils.formatDateTime(assignment.due_date) : '-'}
                        ${isLate ? '<span class="late-warning-badge" style="margin-left: 8px;">LATE</span>' : ''}
                    </td>
                    <td>${submissionStatus}</td>
                    <td>${submission && submission.marks !== null && submission.marks !== undefined ? `<strong>${submission.marks}</strong>/${assignment.max_marks}` : '-'}</td>
                    <td class="actions-cell">
                        <div class="action-buttons">
                            ${canSubmit ? `
                                <button class="btn btn-sm btn-primary" onclick="Assignments.openSubmitModal('${assignment.id}')" title="Submit Assignment">
                                    <i class="fas fa-upload"></i>
                                    <span>Submit</span>
                                </button>
                            ` : ''}
                            ${submission ? `
                                <button class="btn btn-sm btn-secondary" onclick="Assignments.viewMySubmission('${assignment.id}')" title="View Submission">
                                    <i class="fas fa-eye"></i>
                                    <span>View</span>
                                </button>
                            ` : ''}
                        </div>
                    </td>
                </tr>
            `;
        }).join('');
    },

    getAssignmentTypeBadge(type) {
        const typeMap = {
            'homework': 'assignment-type-homework',
            'lab': 'assignment-type-lab',
            'project': 'assignment-type-project',
            'presentation': 'assignment-type-presentation',
            'quiz': 'assignment-type-quiz',
            'other': 'assignment-type-other'
        };
        const cssClass = typeMap[type] || 'assignment-type-other';
        const label = type ? type.charAt(0).toUpperCase() + type.slice(1) : 'Other';
        return `<span class="badge ${cssClass}">${label}</span>`;
    },

    getSubmissionStatus(assignment, submission) {
        const dueDate = assignment.due_date ? new Date(assignment.due_date) : null;

        if (!submission) {
            if (dueDate && dueDate < new Date()) {
                return '<span class="badge badge-danger">Not Submitted (Late)</span>';
            }
            return '<span class="badge badge-warning">Not Submitted</span>';
        }

        if (submission.marks !== null && submission.marks !== undefined) {
            return '<span class="badge badge-success">Evaluated</span>';
        }

        const submittedAt = new Date(submission.submitted_at);
        if (dueDate && submittedAt > dueDate) {
            return '<span class="badge badge-warning">Late</span>';
        }

        return '<span class="badge badge-info">Submitted</span>';
    },

    goTo(page) {
        this.state.page = page;
        this.loadData();
    },

    resetFacultyFilters() {
        document.getElementById('academicYearFilter').value = '';
        document.getElementById('subjectFilter').innerHTML = '<option value="">Subject</option>';
        document.getElementById('subjectFilter').disabled = true;
        document.getElementById('statusFilter').value = '';

        this.state.academicYearFilter = '';
        this.state.subjectFilter = '';
        this.state.statusFilter = '';
        this.state.page = 1;

        this.loadData();
    },

    resetStudentFilters() {
        document.getElementById('studentStatusFilter').value = '';
        this.state.studentStatusFilter = '';
        this.state.page = 1;
        this.loadData();
    },

    async publishAssignment(id) {
        const confirmed = await Utils.confirm('Are you sure you want to publish this assignment? Students will be able to see it.');
        if (!confirmed) return;

        try {
            await Api.post(`/assignment/assignments/${id}/publish/`, {});
            Utils.showToast('Assignment published successfully', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to publish assignment. ' + (error.data?.detail || ''), 'danger');
        }
    },

    viewSubmissions(id) {
        window.location.href = `/assignments/${id}/submissions/`;
    },

    openSubmitModal(assignmentId) {
        const assignment = this.state.assignments.find(a => a.id === Number(assignmentId));
        if (!assignment) return;

        this.state.selectedAssignmentForSubmit = assignment;

        // Populate modal
        document.getElementById('submitAssignmentTitle').textContent = assignment.title;
        document.getElementById('submitSubject').textContent = `${assignment.subject_code || ''} - ${assignment.subject_name || ''}`;
        document.getElementById('submitDueDate').textContent = assignment.due_date ? Utils.formatDateTime(assignment.due_date) : '-';
        document.getElementById('submitMaxMarks').textContent = assignment.max_marks || 0;
        document.getElementById('submitAssignmentId').value = assignmentId;

        // Reset form
        document.getElementById('submissionText').value = '';
        document.getElementById('submissionFile').value = '';
        document.getElementById('submissionFilePreview').style.display = 'none';
        document.getElementById('submissionFileZone').style.display = 'block';

        // Check if already submitted
        const existingSubmission = this.state.mySubmissions[assignmentId];
        if (existingSubmission) {
            document.getElementById('submissionText').value = existingSubmission.submission_text || '';
        }

        document.getElementById('submitModal').classList.add('active');
    },

    closeSubmitModal() {
        document.getElementById('submitModal').classList.remove('active');
        this.state.selectedAssignmentForSubmit = null;
    },

    handleFileSelection() {
        const fileInput = document.getElementById('submissionFile');
        if (fileInput.files.length > 0) {
            const file = fileInput.files[0];
            document.getElementById('submissionFileName').textContent = file.name;
            document.getElementById('submissionFilePreview').style.display = 'block';
            document.getElementById('submissionFileZone').style.display = 'none';
        }
    },

    async submitAssignment() {
        const assignmentId = document.getElementById('submitAssignmentId').value;
        const text = document.getElementById('submissionText').value.trim();
        const fileInput = document.getElementById('submissionFile');

        if (!text && !fileInput.files.length) {
            Utils.showToast('Please enter submission text or attach a file', 'warning');
            return;
        }

        const btn = document.getElementById('submitAssignmentBtn');
        const btnText = btn.querySelector('.btn-text');
        btn.disabled = true;
        btnText.textContent = 'Submitting...';

        try {
            const formData = new FormData();
            formData.append('assignment', assignmentId);
            formData.append('submission_text', text);

            if (fileInput.files.length > 0) {
                formData.append('attachment', fileInput.files[0]);
            }

            await Api.post('/assignment/assignment-submissions/', formData);

            Utils.showToast('Assignment submitted successfully', 'success');
            this.closeSubmitModal();
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to submit assignment. ' + (error.data?.detail || ''), 'danger');
        } finally {
            btn.disabled = false;
            btnText.textContent = 'Submit Assignment';
        }
    },

    async viewMySubmission(assignmentId) {
        const id = Number(assignmentId);
        const submission = this.state.mySubmissions[id];
        const assignment = this.state.assignments.find(a => a.id === id);

        if (!submission || !assignment) return;

        const modalBody = document.getElementById('viewSubmissionBody');

        modalBody.innerHTML = `
            <div class="assignment-info-header">
                <h3>${Utils.escapeHtml(assignment.title)}</h3>
                <div class="assignment-info-meta">
                    <span><i class="fas fa-book"></i> ${Utils.escapeHtml(assignment.subject_code || '')} - ${Utils.escapeHtml(assignment.subject_name || '')}</span>
                    <span><i class="fas fa-calendar"></i> Submitted: ${Utils.formatDateTime(submission.submitted_at)}</span>
                </div>
            </div>

            ${submission.submission_text ? `
                <h4 style="margin: 20px 0 10px 0;">Submission Text</h4>
                <div class="submission-text-content">${Utils.escapeHtml(submission.submission_text)}</div>
            ` : ''}

            ${submission.attachment ? `
                <h4 style="margin: 20px 0 10px 0;">Attachment</h4>
                <a href="${window.location.origin}${submission.attachment}" target="_blank" class="submitted-file-link">
                    <i class="fas fa-download"></i>
                    <span>Download File</span>
                </a>
            ` : ''}

            ${submission.marks !== null && submission.marks !== undefined ? `
                <div style="margin-top: 24px; padding: 16px; background: #dcfce7; border-radius: 8px; border-left: 4px solid #22C55E;">
                    <h4 style="margin: 0 0 8px 0; color: #166534;">Evaluation Result</h4>
                    <div style="font-size: 24px; font-weight: bold; color: #166534;">
                        ${submission.marks} / ${assignment.max_marks}
                    </div>
                    ${submission.feedback ? `
                        <div style="margin-top: 12px;">
                            <strong>Feedback:</strong>
                            <div class="feedback-box" style="background: white; margin-top: 8px;">${Utils.escapeHtml(submission.feedback)}</div>
                        </div>
                    ` : ''}
                </div>
            ` : `
                <div style="margin-top: 24px; padding: 16px; background: #fef3c7; border-radius: 8px; border-left: 4px solid #F59E0B;">
                    <p style="margin: 0; color: #92400E;">
                        <i class="fas fa-clock"></i>
                        Your submission is being evaluated. Marks will be updated once reviewed.
                    </p>
                </div>
            `}
        `;

        document.getElementById('viewSubmissionModal').classList.add('active');
    },

    closeViewModal() {
        document.getElementById('viewSubmissionModal').classList.remove('active');
    }
};
