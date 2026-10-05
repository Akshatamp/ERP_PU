const Assignments = {
    state: {
        page: 1,
        isFaculty: false,
        isStudent: false,
        isAdmin: false,
        academicYearFilter: '',
        departmentFilter: '',
        programFilter: '',
        yearFilter: '',
        sectionFilter: '',
        subjectFilter: '',
        statusFilter: '',
        studentStatusFilter: '',
        studentSubjectFilter: '',
        studentTypeFilter: '',
        allStudentAssignments: null,
        academicYears: [],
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

        // Role-based UI visibility
        if (this.state.isFaculty || this.state.isAdmin) {
            const facultyFilters = document.getElementById('facultyFilters');
            if (facultyFilters) facultyFilters.style.display = 'flex';
            const createBtn = document.getElementById('createBtn');
            if (createBtn) createBtn.style.display = 'inline-flex';
        } else if (this.state.isStudent) {
            const studentFilters = document.getElementById('studentFilters');
            if (studentFilters) studentFilters.style.display = 'flex';
            const submissionsHeader = document.getElementById('submissionsHeader');
            if (submissionsHeader) submissionsHeader.style.display = 'none';
        }

        this.bindEvents();
        this.loadDependencies();
    },

    bindEvents() {
        // Faculty filter events (cascading: AY -> Department -> Program -> Year -> Section/Subject -> Status)
        if (document.getElementById('academicYearFilter')) {
            document.getElementById('academicYearFilter').addEventListener('change', (e) => {
                this.state.academicYearFilter = e.target.value;
                this.state.programFilter = '';
                this.state.yearFilter = '';
                this.state.sectionFilter = '';
                this.state.subjectFilter = '';
                this.state.page = 1;

                this.resetSelect('programFilter', 'All Programs', this.state.departmentFilter ? null : 'Select Department');
                this.resetSelect('yearFilter', 'All Years', 'Select Program');
                this.resetSelect('sectionFilter', 'All Sections', 'Select Year');
                this.resetSelect('subjectFilter', 'All Subjects', 'Select Year');

                // Program options are AY-dependent - reload if a department is already selected
                if (this.state.departmentFilter) {
                    this.loadPrograms(this.state.departmentFilter);
                }

                this.loadData();
            });

            document.getElementById('departmentFilter').addEventListener('change', (e) => {
                this.state.departmentFilter = e.target.value;
                this.state.programFilter = '';
                this.state.yearFilter = '';
                this.state.sectionFilter = '';
                this.state.subjectFilter = '';
                this.state.page = 1;

                this.resetSelect('programFilter', 'All Programs', e.target.value ? null : 'Select Department');
                this.resetSelect('yearFilter', 'All Years', 'Select Program');
                this.resetSelect('sectionFilter', 'All Sections', 'Select Year');
                this.resetSelect('subjectFilter', 'All Subjects', 'Select Year');

                if (e.target.value) {
                    this.loadPrograms(e.target.value);
                }

                this.loadData();
            });

            document.getElementById('programFilter').addEventListener('change', (e) => {
                this.state.programFilter = e.target.value;
                this.state.yearFilter = '';
                this.state.sectionFilter = '';
                this.state.subjectFilter = '';
                this.state.page = 1;

                this.resetSelect('yearFilter', 'All Years', e.target.value ? null : 'Select Program');
                this.resetSelect('sectionFilter', 'All Sections', 'Select Year');
                this.resetSelect('subjectFilter', 'All Subjects', 'Select Year');

                if (e.target.value) {
                    this.loadYears(e.target.value);
                }

                this.loadData();
            });

            document.getElementById('yearFilter').addEventListener('change', (e) => {
                this.state.yearFilter = e.target.value;
                this.state.sectionFilter = '';
                this.state.subjectFilter = '';
                this.state.page = 1;

                this.resetSelect('sectionFilter', 'All Sections', e.target.value ? null : 'Select Year');
                this.resetSelect('subjectFilter', 'All Subjects', e.target.value ? null : 'Select Year');

                if (e.target.value) {
                    this.loadSectionsAndSubjects(e.target.value);
                }

                this.loadData();
            });

            document.getElementById('sectionFilter').addEventListener('change', (e) => {
                this.state.sectionFilter = e.target.value;
                this.state.page = 1;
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
            document.getElementById('studentSubjectFilter').addEventListener('change', (e) => {
                this.state.studentSubjectFilter = e.target.value;
                this.state.page = 1;
                this.loadData();
            });

            document.getElementById('studentTypeFilter').addEventListener('change', (e) => {
                this.state.studentTypeFilter = e.target.value;
                this.state.page = 1;
                this.loadData();
            });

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

        // View assignment detail modal
        document.getElementById('viewAssignmentModalClose').addEventListener('click', () => this.closeViewAssignmentModal());
        document.getElementById('closeViewAssignmentBtn').addEventListener('click', () => this.closeViewAssignmentModal());
        document.getElementById('viewAssignmentModal').addEventListener('click', (e) => {
            if (e.target.id === 'viewAssignmentModal') this.closeViewAssignmentModal();
        });

        // Edit assignment modal
        document.getElementById('editAssignmentModalClose').addEventListener('click', () => this.closeEditModal());
        document.getElementById('cancelEditBtn').addEventListener('click', () => this.closeEditModal());
        document.getElementById('editAssignmentModal').addEventListener('click', (e) => {
            if (e.target.id === 'editAssignmentModal') this.closeEditModal();
        });
        document.getElementById('saveEditBtn').addEventListener('click', () => this.saveEditAssignment());
    },

    async loadDependencies() {
        try {
            // Academic years (auto-select current) - shared by faculty and admin
            const response = await Api.get('/academic/academic-years/');
            this.state.academicYears = response.results || response;

            const aySelect = document.getElementById('academicYearFilter');
            if (aySelect) {
                aySelect.innerHTML = '<option value="">Academic Year</option>';
                this.state.academicYears.forEach(year => {
                    const option = document.createElement('option');
                    option.value = year.id;
                    option.textContent = Utils.escapeHtml(year.year);
                    aySelect.appendChild(option);
                });

                const currentYear = this.state.academicYears.find(y => y.is_current);
                if (currentYear) {
                    aySelect.value = currentYear.id;
                    this.state.academicYearFilter = currentYear.id;
                }
            }

            await this.loadDepartments();
        } catch (error) {
            console.error('Failed to load dependencies:', error);
        }

        this.loadData();
    },

    resetSelect(id, placeholder, disabledText) {
        const select = document.getElementById(id);
        if (!select) return;
        select.innerHTML = disabledText
            ? `<option value="">${placeholder}</option><option value="" disabled>${disabledText}</option>`
            : `<option value="">${placeholder}</option>`;
        select.disabled = !!disabledText;
    },

    async loadDepartments() {
        try {
            const response = await Api.get('/academic/departments/', { is_active: true, page_size: 100 });
            const departments = response.results || response;

            const select = document.getElementById('departmentFilter');
            select.innerHTML = '<option value="">All Departments</option>';
            (Array.isArray(departments) ? departments : []).forEach(dept => {
                const option = document.createElement('option');
                option.value = dept.id;
                option.textContent = Utils.escapeHtml(dept.short_name || dept.name);
                select.appendChild(option);
            });
            select.disabled = false;
        } catch (error) {
            console.error('Failed to load departments:', error);
        }
    },

    async loadPrograms(departmentId) {
        if (!departmentId) return;
        try {
            const params = { department: departmentId, is_active: true, page_size: 100 };
            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;

            const response = await Api.get('/academic/programs/', params);
            const programs = response.results || response;

            const select = document.getElementById('programFilter');
            select.innerHTML = '<option value="">All Programs</option>';
            (Array.isArray(programs) ? programs : []).forEach(prog => {
                const option = document.createElement('option');
                option.value = prog.id;
                option.textContent = Utils.escapeHtml(prog.short_name || prog.name);
                select.appendChild(option);
            });
            select.disabled = false;
        } catch (error) {
            console.error('Failed to load programs:', error);
        }
    },

    async loadYears(programId) {
        if (!programId) return;
        try {
            const params = { program: programId, page_size: 100 };
            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;

            const response = await Api.get('/academic/course-years/', params);
            const years = response.results || response;

            const select = document.getElementById('yearFilter');
            select.innerHTML = '<option value="">All Years</option>';
            (Array.isArray(years) ? years : []).forEach(year => {
                const option = document.createElement('option');
                option.value = year.id;
                option.textContent = `Year ${year.year_number} - ${Utils.escapeHtml(year.name || '')}`;
                select.appendChild(option);
            });
            select.disabled = false;
        } catch (error) {
            console.error('Failed to load years:', error);
        }
    },

    async loadSectionsAndSubjects(courseYearId) {
        if (!courseYearId) return;
        try {
            const sectionParams = { course_year: courseYearId };
            if (this.state.academicYearFilter) sectionParams.academic_year_id = this.state.academicYearFilter;

            const subjectParams = { course_year: courseYearId, page_size: 100 };
            if (this.state.academicYearFilter) subjectParams.academic_year = this.state.academicYearFilter;

            const [sectionRes, subjectRes] = await Promise.all([
                Api.get('/academic/sections/', sectionParams),
                Api.get('/academic/course-subjects/', subjectParams)
            ]);

            const sections = sectionRes.results || sectionRes;
            const subjects = subjectRes.results || subjectRes;

            const sectionSelect = document.getElementById('sectionFilter');
            sectionSelect.innerHTML = '<option value="">All Sections</option>';
            (Array.isArray(sections) ? sections : []).forEach(section => {
                const option = document.createElement('option');
                option.value = section.id;
                option.textContent = Utils.escapeHtml(section.name || `#${section.id}`);
                sectionSelect.appendChild(option);
            });
            sectionSelect.disabled = false;

            const subjectSelect = document.getElementById('subjectFilter');
            subjectSelect.innerHTML = '<option value="">All Subjects</option>';
            (Array.isArray(subjects) ? subjects : []).forEach(subject => {
                const option = document.createElement('option');
                option.value = subject.id;
                option.textContent = `${Utils.escapeHtml(subject.subject_code || '')} - ${Utils.escapeHtml(subject.subject_name || '')}`;
                subjectSelect.appendChild(option);
            });
            subjectSelect.disabled = false;
        } catch (error) {
            console.error('Failed to load sections/subjects:', error);
        }
    },

    async loadData() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading...</td></tr>';

        try {
            if (this.state.isFaculty || this.state.isAdmin) {
                await this.loadFacultyAssignments();
            } else if (this.state.isStudent) {
                await this.loadStudentAssignments();
            } else {
                tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No assignments available for your role</td></tr>';
            }
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load assignments</td></tr>';
            console.error('Failed to load data:', error);
        }
    },

    async loadFacultyAssignments() {
        const tbody = document.getElementById('tableBody');

        try {
            const params = { page: this.state.page };
            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;
            if (this.state.departmentFilter) params.department = this.state.departmentFilter;
            if (this.state.programFilter) params.program = this.state.programFilter;
            if (this.state.yearFilter) params.course_year = this.state.yearFilter;
            if (this.state.sectionFilter) params.section = this.state.sectionFilter;
            if (this.state.subjectFilter) params.course_subject = this.state.subjectFilter;
            if (this.state.statusFilter) params.status = this.state.statusFilter;

            const response = await Api.get('/assignment/assignments/', params);
            this.state.assignments = response.results || [];

            this.renderFacultyTable();

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Assignments.goTo');
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load assignments</td></tr>';
            throw error;
        }
    },

    async loadStudentAssignments() {
        const tbody = document.getElementById('tableBody');

        try {
            const params = { page: this.state.page };
            if (this.state.studentSubjectFilter) {
                params.course_subject = this.state.studentSubjectFilter;
            }
            if (this.state.studentTypeFilter) {
                params.assignment_type = this.state.studentTypeFilter;
            }
            if (this.state.studentStatusFilter) {
                params.submission_status = this.state.studentStatusFilter;
            }

            const response = await Api.get('/assignment/my-assignments/', params);
            this.state.assignments = Array.isArray(response) ? response : (response.results || []);

            // Cache the unfiltered list to build the subject dropdown
            if (!this.state.studentSubjectFilter && !this.state.studentTypeFilter && !this.state.studentStatusFilter) {
                this.state.allStudentAssignments = this.state.assignments;
                this.populateStudentSubjects();
            }

            // Load my submissions
            const subResponse = await Api.get('/assignment/assignment-submissions/?student=' + Api.getUser().id);
            this.state.mySubmissions = {};
            (subResponse.results || subResponse).forEach(sub => {
                this.state.mySubmissions[sub.assignment] = sub;
            });

            this.renderStudentTable();

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Assignments.goTo');
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load assignments</td></tr>';
            throw error;
        }
    },

    renderFacultyTable() {
        const tbody = document.getElementById('tableBody');

        if (this.state.assignments.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No assignments found</td></tr>';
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
                        <button class="btn btn-sm btn-info" onclick="Assignments.viewAssignmentDetail('${assignment.id}')" title="View Details">
                            <i class="fas fa-eye"></i>
                        </button>
                        ${(this.state.isFaculty || this.state.isAdmin) ? `
                            <button class="btn btn-sm btn-primary" onclick="Assignments.openEditModal('${assignment.id}')" title="Edit">
                                <i class="fas fa-edit"></i>
                            </button>
                            ${(assignment.status === 'draft' || this.state.isAdmin) ? `
                                <button class="btn btn-sm btn-danger" onclick="Assignments.handleDelete('${assignment.id}')" title="Delete">
                                    <i class="fas fa-trash"></i>
                                </button>
                            ` : ''}
                        ` : ''}
                        <button class="btn btn-sm btn-info" onclick="Assignments.viewSubmissions('${assignment.id}')" style="margin-left: 4px;">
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
                    <td>
                        ${assignment.attachment ? `
                            <a href="${Utils.resolveMediaUrl(assignment.attachment)}" target="_blank" class="submitted-file-link" title="${Utils.escapeHtml(assignment.title)} - attachment">
                                <i class="fas fa-paperclip"></i>
                                <span>Download</span>
                            </a>
                        ` : '-'}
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
        // Restore the current academic year (matches initial page state)
        const currentYear = this.state.academicYears.find(y => y.is_current);
        this.state.academicYearFilter = currentYear ? currentYear.id : '';
        this.state.departmentFilter = '';
        this.state.programFilter = '';
        this.state.yearFilter = '';
        this.state.sectionFilter = '';
        this.state.subjectFilter = '';
        this.state.statusFilter = '';
        this.state.page = 1;

        document.getElementById('academicYearFilter').value = this.state.academicYearFilter;
        document.getElementById('statusFilter').value = '';

        this.resetSelect('programFilter', 'All Programs', 'Select Department');
        this.resetSelect('yearFilter', 'All Years', 'Select Program');
        this.resetSelect('sectionFilter', 'All Sections', 'Select Year');
        this.resetSelect('subjectFilter', 'All Subjects', 'Select Year');
        this.loadDepartments();

        this.loadData();
    },

    populateStudentSubjects() {
        const select = document.getElementById('studentSubjectFilter');
        if (!select) return;

        const seen = new Set();
        const options = ['<option value="">Subject</option>'];
        (this.state.allStudentAssignments || []).forEach(a => {
            if (a.course_subject && !seen.has(a.course_subject)) {
                seen.add(a.course_subject);
                options.push(`<option value="${a.course_subject}">${Utils.escapeHtml(a.subject_code || '')}${a.subject_name ? ' - ' + Utils.escapeHtml(a.subject_name) : ''}</option>`);
            }
        });

        select.innerHTML = options.join('');
        select.value = this.state.studentSubjectFilter || '';
    },

    resetStudentFilters() {
        document.getElementById('studentSubjectFilter').value = '';
        document.getElementById('studentTypeFilter').value = '';
        document.getElementById('studentStatusFilter').value = '';
        this.state.studentSubjectFilter = '';
        this.state.studentTypeFilter = '';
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
                <a href="${Utils.resolveMediaUrl(submission.attachment)}" target="_blank" class="submitted-file-link">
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
    },

    // ---- View Assignment Detail ----
    async viewAssignmentDetail(id) {
        try {
            const response = await Api.get(`/assignment/assignments/${id}/`);
            const a = response;
            const dueDate = a.due_date ? new Date(a.due_date) : null;
            const body = document.getElementById('viewAssignmentBody');
            body.innerHTML = `
                <div style="display: grid; gap: 16px;">
                    <div>
                        <h3 style="margin: 0 0 4px 0;">${Utils.escapeHtml(a.title)}</h3>
                        ${a.description ? `<p class="text-secondary" style="margin: 0;">${Utils.escapeHtml(a.description)}</p>` : ''}
                    </div>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px;">
                        <div><strong>Subject:</strong> <span class="badge badge-info">${Utils.escapeHtml(a.subject_code || '-')}</span> ${Utils.escapeHtml(a.subject_name || '')}</div>
                        <div><strong>Section:</strong> ${Utils.escapeHtml(a.section_name || '-')}</div>
                        <div><strong>Type:</strong> ${this.getAssignmentTypeBadge(a.assignment_type)}</div>
                        <div><strong>Status:</strong> ${Utils.getStatusBadge(a.status || 'draft')}</div>
                        <div><strong>Due Date:</strong> ${dueDate ? Utils.formatDateTime(a.due_date) : '-'}</div>
                        <div><strong>Max Marks:</strong> ${a.max_marks || '-'}</div>
                        <div><strong>Faculty:</strong> ${Utils.escapeHtml(a.faculty_name || '-')}</div>
                        <div><strong>Created:</strong> ${a.created_at ? Utils.formatDateTime(a.created_at) : '-'}</div>
                    </div>
                    ${a.attachment ? `
                        <div>
                            <strong>Attachment:</strong>
                            <a href="${Utils.resolveMediaUrl(a.attachment)}" target="_blank" class="submitted-file-link" style="margin-left: 8px;">
                                <i class="fas fa-download"></i> Download
                            </a>
                        </div>
                    ` : ''}
                    ${a.total_submissions !== undefined ? `<div><strong>Submissions:</strong> ${a.total_submissions}</div>` : ''}
                </div>
            `;
            document.getElementById('viewAssignmentModal').classList.add('active');
        } catch (error) {
            Utils.showToast('Failed to load assignment details', 'danger');
        }
    },

    closeViewAssignmentModal() {
        document.getElementById('viewAssignmentModal').classList.remove('active');
    },

    // ---- Edit Assignment ----
    async openEditModal(id) {
        try {
            const a = await Api.get(`/assignment/assignments/${id}/`);
            document.getElementById('editAssignmentId').value = a.id;
            document.getElementById('editTitle').value = a.title || '';
            document.getElementById('editDescription').value = a.description || '';
            document.getElementById('editMaxMarks').value = a.max_marks || 100;
            document.getElementById('editAssignmentType').value = a.assignment_type || 'homework';
            document.getElementById('editStatus').value = a.status || 'draft';
            const now = new Date();
            const dueMin = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
            document.getElementById('editDueDate').min = dueMin;
            if (a.due_date) {
                const d = new Date(a.due_date);
                const local = new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
                document.getElementById('editDueDate').value = local;
            }
            // Show current attachment
            const preview = document.getElementById('editAttachmentPreview');
            if (a.attachment) {
                preview.style.display = 'flex';
                const fname = a.attachment.split('/').pop();
                document.getElementById('editAttachmentName').textContent = fname;
            } else {
                preview.style.display = 'none';
            }
            document.getElementById('editAttachmentFile').value = '';
            // Load cascading dropdowns
            await this.loadEditYearDropdown(a);
            document.getElementById('editAssignmentModal').classList.add('active');
        } catch (error) {
            Utils.showToast('Failed to load assignment for editing', 'danger');
        }
    },

    async loadEditYearDropdown(assignment) {
        const yearSelect = document.getElementById('editYearSelect');
        const subjectSelect = document.getElementById('editSubjectSelect');
        const sectionSelect = document.getElementById('editSectionSelect');
        yearSelect.innerHTML = '<option value="">Loading...</option>';
        subjectSelect.innerHTML = '<option value="">-- Select Year First --</option>';
        subjectSelect.disabled = true;
        sectionSelect.innerHTML = '<option value="">-- Select Subject First --</option>';
        sectionSelect.disabled = true;
        try {
            let years = [];
            if (Auth.getRole() === 'faculty') {
                const response = await Api.get(`/academic/faculty-subject-allocations/?faculty=${Auth.getUser().id}&is_active=true`);
                const allocs = response.results || response;
                const seen = new Set();
                allocs.forEach(a => {
                    if (a.course_year && !seen.has(a.course_year)) {
                        seen.add(a.course_year);
                        years.push({ id: a.course_year, name: a.course_year_name || `Year ${a.course_year}`, academic_year: a.academic_year });
                    }
                });
            } else {
                const response = await Api.get('/academic/course-years/');
                years = (response.results || response).map(cy => ({ id: cy.id, name: `Year ${cy.year_number} - ${cy.program_name || ''}`, academic_year: cy.academic_year }));
            }
            yearSelect.innerHTML = '<option value="">-- Select Year --</option>';
            years.forEach(y => {
                const opt = document.createElement('option');
                opt.value = y.id;
                opt.textContent = y.name;
                opt.dataset.academicYear = y.academic_year || '';
                yearSelect.appendChild(opt);
            });
            // Pre-select year if assignment has course_subject
            if (assignment.course_subject) {
                try {
                    const cs = await Api.get(`/academic/course-subjects/${assignment.course_subject}/`);
                    if (cs.course_year) {
                        yearSelect.value = cs.course_year;
                        await this.loadEditSubjectDropdown(cs.course_year, assignment);
                    }
                } catch(e) {
                    // fallback: try to match by section
                    if (assignment.section) {
                        try {
                            const sec = await Api.get(`/academic/sections/${assignment.section}/`);
                            if (sec.course_year) {
                                yearSelect.value = sec.course_year;
                                await this.loadEditSubjectDropdown(sec.course_year, assignment);
                            }
                        } catch(e2) {}
                    }
                }
            }
            // Wire change events
            yearSelect.onchange = async () => {
                subjectSelect.innerHTML = '<option value="">Loading...</option>';
                subjectSelect.disabled = true;
                sectionSelect.innerHTML = '<option value="">-- Select Subject First --</option>';
                sectionSelect.disabled = true;
                if (yearSelect.value) await this.loadEditSubjectDropdown(yearSelect.value);
            };
        } catch (error) {
            yearSelect.innerHTML = '<option value="">Failed to load years</option>';
        }
    },

    async loadEditSubjectDropdown(yearId, assignment) {
        const subjectSelect = document.getElementById('editSubjectSelect');
        const sectionSelect = document.getElementById('editSectionSelect');
        subjectSelect.innerHTML = '<option value="">Loading...</option>';
        subjectSelect.disabled = true;
        try {
            const response = await Api.get(`/academic/course-subjects/?course_year=${yearId}`);
            const subjects = response.results || response;
            subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';
            subjects.forEach(s => {
                const opt = document.createElement('option');
                opt.value = s.id;
                opt.textContent = `${s.subject_code || ''} - ${s.subject_name || s.subject?.name || ''}`;
                subjectSelect.appendChild(opt);
            });
            subjectSelect.disabled = false;
            // Pre-select subject
            if (assignment && assignment.course_subject) {
                subjectSelect.value = assignment.course_subject;
                await this.loadEditSectionDropdown(yearId, assignment);
            }
            subjectSelect.onchange = async () => {
                sectionSelect.innerHTML = '<option value="">Loading...</option>';
                sectionSelect.disabled = true;
                if (subjectSelect.value) await this.loadEditSectionDropdown(yearId, assignment);
            };
        } catch (error) {
            subjectSelect.innerHTML = '<option value="">Failed to load subjects</option>';
        }
    },

    async loadEditSectionDropdown(yearId, assignment) {
        const sectionSelect = document.getElementById('editSectionSelect');
        sectionSelect.innerHTML = '<option value="">Loading...</option>';
        try {
            const response = await Api.get(`/academic/sections/?course_year=${yearId}`);
            const sections = response.results || response;
            sectionSelect.innerHTML = '<option value="">-- Select Section --</option>';
            sections.forEach(s => {
                const opt = document.createElement('option');
                opt.value = s.id;
                opt.textContent = `Section ${s.name}`;
                sectionSelect.appendChild(opt);
            });
            sectionSelect.disabled = false;
            // Pre-select section
            if (assignment && assignment.section) {
                sectionSelect.value = assignment.section;
            }
        } catch (error) {
            sectionSelect.innerHTML = '<option value="">Failed to load sections</option>';
        }
    },

    async saveEditAssignment() {
        const id = document.getElementById('editAssignmentId').value;
        const title = document.getElementById('editTitle').value.trim();
        const description = document.getElementById('editDescription').value.trim();
        const courseSubject = document.getElementById('editSubjectSelect').value;
        const section = document.getElementById('editSectionSelect').value;
        const assignmentType = document.getElementById('editAssignmentType').value;
        const maxMarks = document.getElementById('editMaxMarks').value;
        const dueDate = document.getElementById('editDueDate').value;
        const status = document.getElementById('editStatus').value;
        const attachmentFile = document.getElementById('editAttachmentFile').files[0];

        if (!title || !courseSubject || !section || !dueDate) {
            Utils.showToast('Please fill all required fields', 'warning');
            return;
        }

        const formData = new FormData();
        formData.append('title', title);
        formData.append('description', description);
        formData.append('course_subject', courseSubject);
        formData.append('section', section);
        formData.append('assignment_type', assignmentType);
        formData.append('max_marks', maxMarks);
        formData.append('due_date', dueDate);
        formData.append('status', status);
        formData.append('is_published', status === 'published');
        if (attachmentFile) formData.append('attachment', attachmentFile);

        try {
            await Api.put(`/assignment/assignments/${id}/`, formData);
            Utils.showToast('Assignment updated successfully', 'success');
            this.closeEditModal();
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to update assignment. ' + (error.data?.detail || ''), 'danger');
        }
    },

    closeEditModal() {
        document.getElementById('editAssignmentModal').classList.remove('active');
    },

    // ---- Delete Assignment ----
    async handleDelete(id) {
        const confirmed = await Utils.confirm('Are you sure you want to delete this assignment? This action cannot be undone.');
        if (!confirmed) return;
        try {
            await Api.delete(`/assignment/assignments/${id}/`);
            Utils.showToast('Assignment deleted successfully', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to delete assignment. ' + (error.data?.detail || ''), 'danger');
        }
    }
};
