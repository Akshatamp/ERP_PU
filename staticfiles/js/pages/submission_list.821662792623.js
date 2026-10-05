const SubmissionList = {
    state: {
        assignmentId: null,
        assignment: null,
        submissions: [],
        maxMarks: 100,
        isHOD: false,
        isAdmin: false
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Only faculty and admin can view submissions
        const role = Auth.getRole();
        if (!Auth.hasRole('faculty') && !['super_admin', 'admin_staff', 'principal', 'hr_manager', 'accountant', 'hod'].includes(role)) {
            Utils.showToast('Access denied', 'danger');
            window.location.href = '/assignments/';
            return;
        }

        // Check if HOD for read-only access
        this.state.isHOD = Auth.hasRole('hod') && !Auth.hasRole('faculty');
        this.state.isAdmin = ['super_admin', 'admin_staff', 'principal'].includes(role);
        this.state.canEvaluate = Auth.hasRole('faculty') || this.state.isAdmin;

        // Update page subtitle based on permissions
        const pageSubtitle = document.getElementById('pageSubtitle');
        if (this.state.canEvaluate) {
            pageSubtitle.textContent = 'Evaluate and grade student submissions';
        } else {
            pageSubtitle.textContent = 'View student submissions (Read Only)';
        }

        // Extract assignment ID from URL
        const pathParts = window.location.pathname.split('/');
        const assignmentsIndex = pathParts.indexOf('assignments');
        if (assignmentsIndex !== -1 && pathParts[assignmentsIndex + 1]) {
            this.state.assignmentId = pathParts[assignmentsIndex + 1];
        }

        if (!this.state.assignmentId) {
            Utils.showToast('Invalid assignment', 'danger');
            window.location.href = '/assignments/';
            return;
        }

        this.bindEvents();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('backBtn').addEventListener('click', () => {
            window.location.href = '/assignments/';
        });

        // Evaluate modal events
        document.getElementById('evaluateModalClose').addEventListener('click', () => this.closeEvaluateModal());
        document.getElementById('cancelEvaluateBtn').addEventListener('click', () => this.closeEvaluateModal());
        document.getElementById('evaluateModal').addEventListener('click', (e) => {
            if (e.target.id === 'evaluateModal') this.closeEvaluateModal();
        });
        document.getElementById('submitEvaluationBtn').addEventListener('click', () => this.submitEvaluation());

        // Live-clamp the Marks Obtained field so it can never exceed max marks
        const marksInput = document.getElementById('marksObtained');
        if (marksInput) {
            marksInput.addEventListener('input', () => {
                const raw = marksInput.value;
                if (raw === '') return;
                let v = parseFloat(raw);
                if (isNaN(v)) { marksInput.value = ''; return; }
                const max = this.state.maxMarks;
                if (v > max) marksInput.value = max;
                else if (v < 0) marksInput.value = 0;
            });
        }
    },

    async loadData() {
        try {
            // Load assignment details
            const assignmentResponse = await Api.get(`/assignment/assignments/${this.state.assignmentId}/`);
            this.state.assignment = assignmentResponse;
            this.state.maxMarks = assignmentResponse.max_marks || 100;

            this.renderAssignmentHeader();

            // Load submissions
            const submissionsResponse = await Api.get(`/assignment/assignment-submissions/?assignment=${this.state.assignmentId}`);
            this.state.submissions = submissionsResponse.results || submissionsResponse;

            this.renderSubmissions();
        } catch (error) {
            Utils.showToast('Failed to load data', 'danger');
            console.error('Failed to load data:', error);
        }
    },

    renderAssignmentHeader() {
        const assignment = this.state.assignment;

        document.getElementById('assignmentTitle').textContent = assignment.title || 'Untitled Assignment';
        document.getElementById('assignmentStatus').innerHTML = Utils.getStatusBadge(assignment.status || 'draft');
        document.getElementById('assignmentSubject').textContent = `${assignment.subject_code || ''} - ${assignment.subject_name || ''}`;
        document.getElementById('assignmentSection').textContent = assignment.section_name || '-';
        document.getElementById('assignmentType').innerHTML = this.getAssignmentTypeBadge(assignment.assignment_type);
        document.getElementById('assignmentDueDate').textContent = assignment.due_date ? Utils.formatDateTime(assignment.due_date) : '-';
        document.getElementById('assignmentMaxMarks').textContent = assignment.max_marks || 0;
        document.getElementById('submissionCount').textContent = this.state.submissions.length || 0;
    },

    renderSubmissions() {
        const container = document.getElementById('submissionsContainer');
        const noSubmissions = document.getElementById('noSubmissions');
        const submissionsCard = document.getElementById('submissionsCard');

        if (this.state.submissions.length === 0) {
            submissionsCard.style.display = 'none';
            noSubmissions.style.display = 'block';
            return;
        }

        submissionsCard.style.display = 'block';
        noSubmissions.style.display = 'none';

        // Sort by submitted date (newest first)
        const sortedSubmissions = [...this.state.submissions].sort((a, b) => {
            return new Date(b.submitted_at) - new Date(a.submitted_at);
        });

        container.innerHTML = sortedSubmissions.map(submission => {
            const isLate = this.state.assignment.due_date && new Date(submission.submitted_at) > new Date(this.state.assignment.due_date);
            const isEvaluated = submission.marks !== null && submission.marks !== undefined;
            const initials = (submission.student_name || 'AA').split(' ').map(s => s[0]).join('').substring(0, 2).toUpperCase();

            return `
                <div class="submission-card">
                    <div class="submission-student-info">
                        <div class="submission-avatar">${Utils.escapeHtml(initials)}</div>
                        <div class="submission-details">
                            <h4>${Utils.escapeHtml(submission.student_name || 'Unknown')}</h4>
                            <div class="submission-meta">
                                <span><i class="fas fa-user"></i> ${Utils.escapeHtml(submission.student_id || '')}</span>
                                <span><i class="fas fa-calendar"></i> ${Utils.formatDateTime(submission.submitted_at)}</span>
                                ${isLate ? '<span class="late-warning-badge">LATE</span>' : ''}
                            </div>
                        </div>
                    </div>
                    <div class="submission-actions">
                        ${isEvaluated ? `
                            <div class="marks-display">${submission.marks}/${this.state.maxMarks}</div>
                        ` : `
                            <div class="marks-display">Not Evaluated</div>
                        `}
                        ${Auth.hasRole('faculty') || this.state.isAdmin ? `
                        <button class="btn btn-sm btn-primary" onclick="SubmissionList.openEvaluateModal('${submission.id}')">
                            <i class="fas fa-edit"></i> ${isEvaluated ? 'Edit' : 'Evaluate'}
                        </button>
                        ` : ''}
                        ${this.state.isHOD ? `
                        <button class="btn btn-sm btn-secondary" onclick="SubmissionList.viewSubmission('${submission.id}')">
                            <i class="fas fa-eye"></i> View
                        </button>
                        ` : ''}
                    </div>
                </div>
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

    openEvaluateModal(submissionId) {
        const submission = this.state.submissions.find(s => s.id == submissionId);
        if (!submission) return;

        const isLate = this.state.assignment.due_date && new Date(submission.submitted_at) > new Date(this.state.assignment.due_date);
        const initials = (submission.student_name || 'AA').split(' ').map(s => s[0]).join('').substring(0, 2).toUpperCase();

        // Populate modal
        document.getElementById('evaluateSubmissionId').value = submissionId;
        document.getElementById('evaluateStudentAvatar').textContent = initials;
        document.getElementById('evaluateStudentName').textContent = Utils.escapeHtml(submission.student_name || 'Unknown');
        document.getElementById('evaluateSubmittedAt').textContent = Utils.formatDateTime(submission.submitted_at);
        document.getElementById('evaluateLateBadge').innerHTML = isLate ? '<span class="late-warning-badge">LATE</span>' : '';

        // Set max attribute and hint
        const marksInput = document.getElementById('marksObtained');
        marksInput.max = this.state.maxMarks;
        document.getElementById('maxMarksHint').textContent = this.state.maxMarks;

        // Pre-fill if already evaluated
        if (submission.marks !== null && submission.marks !== undefined) {
            marksInput.value = submission.marks;
        } else {
            marksInput.value = this.state.maxMarks;
        }
        document.getElementById('feedback').value = submission.feedback || '';

        // Render submission content
        const contentDiv = document.getElementById('evaluateSubmissionContent');
        let contentHtml = '';

        if (submission.submission_text) {
            contentHtml += `
                <div style="margin-bottom: 16px;">
                    <label style="font-weight: 600; font-size: 13px;">Submission Text:</label>
                    <div class="submission-text-content">${Utils.escapeHtml(submission.submission_text)}</div>
                </div>
            `;
        }

        if (submission.attachment) {
            contentHtml += `
                <div>
                    <label style="font-weight: 600; font-size: 13px;">Attachment:</label>
                    <div style="margin-top: 8px;">
                        <a href="${Utils.resolveMediaUrl(submission.attachment)}" target="_blank" class="assignment-file-download">
                            <i class="fas fa-download"></i>
                            <span>Download Attachment</span>
                        </a>
                    </div>
                </div>
            `;
        }

        contentDiv.innerHTML = contentHtml || '<p class="text-secondary">No content submitted</p>';

        // Clear errors
        this.clearEvaluateErrors();

        document.getElementById('evaluateModal').classList.add('active');
    },

    closeEvaluateModal() {
        document.getElementById('evaluateModal').classList.remove('active');
        document.getElementById('evaluateSubmissionId').value = '';
        this.clearEvaluateErrors();

        // Reset modal state
        document.getElementById('marksObtained').disabled = false;
        document.getElementById('feedback').disabled = false;
        document.getElementById('submitEvaluationBtn').style.display = 'inline-flex';
        document.getElementById('cancelEvaluateBtn').textContent = 'Cancel';
        document.querySelector('#evaluateModal .modal-header h2').textContent = 'Evaluate Submission';
    },

    viewSubmission(submissionId) {
        const submission = this.state.submissions.find(s => s.id == submissionId);
        if (!submission) return;

        const isLate = this.state.assignment.due_date && new Date(submission.submitted_at) > new Date(this.state.assignment.due_date);
        const initials = (submission.student_name || 'AA').split(' ').map(s => s[0]).join('').substring(0, 2).toUpperCase();
        const isEvaluated = submission.marks !== null && submission.marks !== undefined;

        // Evaluators (faculty, super admin, admin staff, principal) can enter
        // marks from this modal too; only non-evaluators (e.g. HOD) get read-only
        const readOnly = !this.state.canEvaluate;

        // Populate modal (similar to evaluate modal but read-only)
        document.getElementById('evaluateSubmissionId').value = submissionId;
        document.getElementById('evaluateStudentAvatar').textContent = initials;
        document.getElementById('evaluateStudentName').textContent = Utils.escapeHtml(submission.student_name || 'Unknown');
        document.getElementById('evaluateSubmittedAt').textContent = Utils.formatDateTime(submission.submitted_at);
        document.getElementById('evaluateLateBadge').innerHTML = isLate ? '<span class="late-warning-badge">LATE</span>' : '';

        // Set max attribute and hint
        const marksInput = document.getElementById('marksObtained');
        marksInput.max = this.state.maxMarks;
        marksInput.disabled = readOnly;
        document.getElementById('maxMarksHint').textContent = this.state.maxMarks;
        document.getElementById('feedback').disabled = readOnly;

        // Pre-fill if already evaluated
        if (isEvaluated) {
            marksInput.value = submission.marks;
        } else {
            marksInput.value = this.state.maxMarks;
        }
        document.getElementById('feedback').value = submission.feedback || (readOnly ? 'No feedback provided' : '');

        // Hide submit button only for read-only viewers
        document.getElementById('submitEvaluationBtn').style.display = readOnly ? 'none' : 'inline-flex';
        document.getElementById('cancelEvaluateBtn').textContent = readOnly ? 'Close' : 'Cancel';

        // Render submission content
        const contentDiv = document.getElementById('evaluateSubmissionContent');
        let contentHtml = '';

        if (submission.submission_text) {
            contentHtml += `
                <div style="margin-bottom: 16px;">
                    <label style="font-weight: 600; font-size: 13px;">Submission Text:</label>
                    <div class="submission-text-content">${Utils.escapeHtml(submission.submission_text)}</div>
                </div>
            `;
        }

        if (submission.attachment) {
            contentHtml += `
                <div>
                    <label style="font-weight: 600; font-size: 13px;">Attachment:</label>
                    <div style="margin-top: 8px;">
                        <a href="${Utils.resolveMediaUrl(submission.attachment)}" target="_blank" class="assignment-file-download">
                            <i class="fas fa-download"></i>
                            <span>Download Attachment</span>
                        </a>
                    </div>
                </div>
            `;
        }

        contentDiv.innerHTML = contentHtml || '<p class="text-secondary">No content submitted</p>';

        // Clear errors
        this.clearEvaluateErrors();

        // Update modal title
        document.querySelector('#evaluateModal .modal-header h2').textContent = readOnly
            ? 'View Submission (Read Only)'
            : (isEvaluated ? 'Edit Evaluation' : 'Evaluate Submission');

        document.getElementById('evaluateModal').classList.add('active');
    },

    clearEvaluateErrors() {
        document.getElementById('marksObtained').closest('.form-group').classList.remove('has-error');
        document.getElementById('marksObtained-error').textContent = '';
        document.getElementById('feedback').closest('.form-group').classList.remove('has-error');
        document.getElementById('feedback-error').textContent = '';
    },

    async submitEvaluation() {
        this.clearEvaluateErrors();

        const submissionId = document.getElementById('evaluateSubmissionId').value;
        const marksObtained = parseFloat(document.getElementById('marksObtained').value);
        const feedback = document.getElementById('feedback').value.trim();

        // Validation
        if (isNaN(marksObtained) || marksObtained < 0) {
            document.getElementById('marksObtained').closest('.form-group').classList.add('has-error');
            document.getElementById('marksObtained-error').textContent = 'Please enter valid marks';
            return;
        }

        if (marksObtained > this.state.maxMarks) {
            document.getElementById('marksObtained').closest('.form-group').classList.add('has-error');
            document.getElementById('marksObtained-error').textContent = `Marks cannot exceed ${this.state.maxMarks}`;
            return;
        }

        const btn = document.getElementById('submitEvaluationBtn');
        const btnText = btn.querySelector('.btn-text');
        btn.disabled = true;
        btnText.textContent = 'Submitting...';

        try {
            await Api.post(`/assignment/assignment-submissions/${submissionId}/evaluate/`, {
                marks: marksObtained,
                feedback: feedback
            });

            Utils.showToast('Evaluation submitted successfully', 'success');
            this.closeEvaluateModal();

            // Reload submissions to update the UI
            await this.loadData();
        } catch (error) {
            Utils.showToast('Failed to submit evaluation. ' + (error.data?.detail || ''), 'danger');

            if (error.data) {
                if (error.data.marks) {
                    document.getElementById('marksObtained').closest('.form-group').classList.add('has-error');
                    document.getElementById('marksObtained-error').textContent = Array.isArray(error.data.marks) ? error.data.marks[0] : error.data.marks;
                }
                if (error.data.feedback) {
                    document.getElementById('feedback').closest('.form-group').classList.add('has-error');
                    document.getElementById('feedback-error').textContent = Array.isArray(error.data.feedback) ? error.data.feedback[0] : error.data.feedback;
                }
            }
        } finally {
            btn.disabled = false;
            btnText.textContent = 'Submit Evaluation';
        }
    }
};
