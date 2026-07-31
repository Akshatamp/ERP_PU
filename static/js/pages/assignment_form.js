const AssignmentForm = {
    state: {
        isEditMode: false,
        editId: null,
        facultyAllocations: [],
        years: [],
        selectedYear: null
    },

    init() {
        if (!Auth.requireAuth()) return;

        // Only faculty and admin can create assignments
        const role = Auth.getRole();
        if (!Auth.hasRole('faculty') && !['super_admin', 'admin_staff', 'principal', 'hr_manager', 'accountant', 'hod'].includes(role)) {
            Utils.showToast('Only faculty can create assignments', 'danger');
            window.location.href = '/assignments/';
            return;
        }

        this.bindEvents();
        this.loadFacultyAllocations();
    },

    bindEvents() {
        document.getElementById('backToListBtn').addEventListener('click', () => {
            window.location.href = '/assignments/';
        });

        document.getElementById('cancelBtn').addEventListener('click', () => {
            window.location.href = '/assignments/';
        });

        document.getElementById('assignmentForm').addEventListener('submit', (e) => this.handleSubmit(e));

        // Year selection change
        document.getElementById('yearSelect').addEventListener('change', (e) => {
            this.state.selectedYear = e.target.value;
            this.loadSubjectsByYear(e.target.value);
        });

        // File upload handling
        const attachmentZone = document.getElementById('attachmentZone');
        attachmentZone.addEventListener('click', () => document.getElementById('attachmentFile').click());

        attachmentZone.addEventListener('dragover', (e) => {
            e.preventDefault();
            attachmentZone.style.borderColor = 'var(--primary)';
            attachmentZone.style.background = '#f0f7ff';
        });

        attachmentZone.addEventListener('dragleave', () => {
            attachmentZone.style.borderColor = '';
            attachmentZone.style.background = '';
        });

        attachmentZone.addEventListener('drop', (e) => {
            e.preventDefault();
            attachmentZone.style.borderColor = '';
            attachmentZone.style.background = '';

            if (e.dataTransfer.files.length > 0) {
                document.getElementById('attachmentFile').files = e.dataTransfer.files;
                this.handleFileSelection();
            }
        });

        document.getElementById('attachmentFile').addEventListener('change', () => this.handleFileSelection());
        document.getElementById('removeAttachment').addEventListener('click', () => {
            document.getElementById('attachmentFile').value = '';
            document.getElementById('attachmentPreview').style.display = 'none';
            document.getElementById('attachmentZone').style.display = 'block';
        });
    },

    async loadFacultyAllocations() {
        try {
            const user = Api.getUser();
            const role = Auth.getRole();
            let url;
            if (role === 'faculty') {
                url = `/academic/faculty-subject-allocations/?faculty=${user.id}&is_active=true`;
            } else {
                url = `/academic/faculty-subject-allocations/?is_active=true`;
            }
            const response = await Api.get(url);
            this.state.facultyAllocations = response.results || response;

            // Extract unique years from allocations with program info
            const yearsMap = new Map();
            this.state.facultyAllocations.forEach(alloc => {
                const yearId = alloc.course_year;
                const yearNumber = alloc.year_number;
                const yearName = alloc.year_name;
                const programName = alloc.program_name;

                if (yearId && !yearsMap.has(yearId)) {
                    yearsMap.set(yearId, {
                        id: yearId,
                        number: yearNumber,
                        name: yearName,
                        program: programName
                    });
                }
            });

            // Populate years dropdown with program info
            const yearSelect = document.getElementById('yearSelect');
            yearSelect.innerHTML = '<option value="">-- Select Year --</option>';

            const yearsArray = Array.from(yearsMap.values()).sort((a, b) => a.number - b.number);
            yearsArray.forEach(year => {
                const option = document.createElement('option');
                option.value = year.id;
                // Display: Year 1 - PCMB (Program name)
                option.textContent = `Year ${year.number} - ${Utils.escapeHtml(year.program || year.name || '')}`;
                yearSelect.appendChild(option);
            });

            this.state.years = yearsArray;
        } catch (error) {
            console.error('Failed to load faculty allocations:', error);
            Utils.showToast('Failed to load subjects', 'danger');
        }
    },

    loadSubjectsByYear(yearId) {
        const select = document.getElementById('courseSubject');

        if (!yearId) {
            select.innerHTML = '<option value="">-- Select Year First --</option>';
            select.disabled = true;
            return;
        }

        // Filter allocations by selected year
        const filteredAllocations = this.state.facultyAllocations.filter(
            alloc => alloc.course_year == yearId
        );

        select.innerHTML = '<option value="">-- Select Subject & Section --</option>';
        select.disabled = false;

        filteredAllocations.forEach(alloc => {
            const option = document.createElement('option');
            option.value = alloc.id;
            option.dataset.subjectId = alloc.course_subject;
            option.dataset.sectionId = alloc.section;
            option.dataset.sectionName = alloc.section_name || '';
            option.dataset.academicYear = alloc.academic_year;
            option.dataset.courseYearId = alloc.course_year;
            // Use year_name from the allocation
            option.textContent = `${Utils.escapeHtml(alloc.course_subject_code)} - ${Utils.escapeHtml(alloc.course_subject_name)} (Section ${Utils.escapeHtml(alloc.section_name || '')})`;
            select.appendChild(option);
        });
    },

    handleFileSelection() {
        const fileInput = document.getElementById('attachmentFile');
        if (fileInput.files.length > 0) {
            const file = fileInput.files[0];
            document.getElementById('attachmentFileName').textContent = file.name;
            document.getElementById('attachmentPreview').style.display = 'block';
            document.getElementById('attachmentZone').style.display = 'none';
        }
    },

    clearErrors() {
        document.querySelectorAll('.form-group').forEach(group => group.classList.remove('has-error'));
        document.querySelectorAll('.error-text').forEach(span => span.textContent = '');
    },

    showError(field, message) {
        const group = document.getElementById(field)?.closest('.form-group');
        const errorSpan = document.getElementById(`${field}-error`);
        if (group && errorSpan) {
            group.classList.add('has-error');
            errorSpan.textContent = message;
        }
    },

    async handleSubmit(e) {
        e.preventDefault();

        this.clearErrors();

        // Get selected allocation data
        const allocationSelect = document.getElementById('courseSubject');
        const selectedOption = allocationSelect.options[allocationSelect.selectedIndex];

        const title = document.getElementById('title').value.trim();
        const description = document.getElementById('description').value.trim();
        const courseSubject = selectedOption?.dataset.subjectId;
        const section = selectedOption?.dataset.sectionId;
        const academicYear = selectedOption?.dataset.academicYear;
        const assignmentType = document.getElementById('assignmentType').value;
        const maxMarks = parseInt(document.getElementById('maxMarks').value);
        const dueDate = document.getElementById('dueDate').value;
        const publishNow = document.getElementById('publishNow').checked;
        const attachmentFile = document.getElementById('attachmentFile').files[0];

        // Validation
        if (!title) {
            this.showError('title', 'Title is required');
            return;
        }
        if (!this.state.selectedYear) {
            this.showError('yearSelect', 'Please select a year');
            return;
        }
        if (!courseSubject) {
            this.showError('courseSubject', 'Please select a subject and section');
            return;
        }
        if (!assignmentType) {
            this.showError('assignmentType', 'Assignment type is required');
            return;
        }
        if (!maxMarks || maxMarks < 1) {
            this.showError('maxMarks', 'Maximum marks must be at least 1');
            return;
        }
        if (!dueDate) {
            this.showError('dueDate', 'Due date is required');
            return;
        }

        const dueDateTime = new Date(dueDate);
        if (dueDateTime <= new Date()) {
            this.showError('dueDate', 'Due date must be in the future');
            return;
        }

        try {
            const btn = document.getElementById('submitBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = true;
            btnText.textContent = 'Creating...';

            const formData = new FormData();
            formData.append('title', title);
            formData.append('description', description || '');
            formData.append('course_subject', courseSubject);
            formData.append('section', section);
            formData.append('academic_year', academicYear)
            formData.append('assignment_type', assignmentType);
            formData.append('max_marks', maxMarks);
            formData.append('due_date', dueDate);
            formData.append('is_published', publishNow);

            if (attachmentFile) {
                formData.append('attachment', attachmentFile);
            }

            await Api.post('/assignment/assignments/', formData);

            Utils.showToast('Assignment created successfully!', 'success');

            setTimeout(() => {
                window.location.href = '/assignments/';
            }, 1000);
        } catch (error) {
            const errorMsg = error.data?.detail || 'Failed to create assignment';
            Utils.showToast(errorMsg, 'danger');

            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    if (Array.isArray(error.data[field]) && error.data[field].length > 0) {
                        this.showError(field, error.data[field][0]);
                    }
                });
            }
        } finally {
            const btn = document.getElementById('submitBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = false;
            btnText.textContent = 'Create Assignment';
        }
    }
};
