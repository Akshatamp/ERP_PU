const AssignmentForm = {
    state: {
        isEditMode: false,
        editId: null,
        facultyAllocations: [],
        years: [],
        selectedYear: null,
        selectedAcademicYear: null,
        currentAcademicYearId: null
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
        this.loadCurrentAcademicYear();
    },

    bindEvents() {
        document.getElementById('backToListBtn').addEventListener('click', () => {
            window.location.href = '/assignments/';
        });

        document.getElementById('cancelBtn').addEventListener('click', () => {
            window.location.href = '/assignments/';
        });

        document.getElementById('assignmentForm').addEventListener('submit', (e) => this.handleSubmit(e));

        // Due date cannot be earlier than today (HTML5 floor, plus the
        // submit-time check in handleSubmit)
        const dueDateInput = document.getElementById('dueDate');
        if (dueDateInput) {
            const today = new Date();
            const pad = (n) => String(n).padStart(2, '0');
            const todayStr = `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}T00:00`;
            dueDateInput.min = todayStr;
        }

        // Year selection change
        document.getElementById('yearSelect').addEventListener('change', (e) => {
            this.state.selectedYear = e.target.value;
            // Store academic year from the selected option
            const selectedOption = e.target.options[e.target.selectedIndex];
            this.state.selectedAcademicYear = selectedOption?.dataset.academicYear;
            this.loadSubjectsByYear(e.target.value);
            // Reset section dropdown when year changes
            document.getElementById('sectionSelect').innerHTML = '<option value="">-- Select Subject First --</option>';
            document.getElementById('sectionSelect').disabled = true;
        });

        // Subject selection change - load sections
        document.getElementById('subjectSelect').addEventListener('change', (e) => {
            this.loadSectionsBySubject(e.target.value);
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

    async loadCurrentAcademicYear() {
        try {
            const response = await Api.get('/academic/academic-years/');
            const years = response.results || response;
            const currentYear = years.find(y => y.is_current) || years[0];
            if (currentYear) {
                this.state.currentAcademicYearId = currentYear.id;
            }
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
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

            // For super_admin/admin_staff/principal, also load course years directly
            if (['super_admin', 'admin_staff', 'principal'].includes(role)) {
                await this.loadCourseYears();
                return; // loadCourseYears handles the dropdown population
            }

            // Extract unique years from allocations with program info
            const yearsMap = new Map();
            this.state.facultyAllocations.forEach(alloc => {
                const yearId = alloc.course_year;
                const yearNumber = alloc.year_number;
                const yearName = alloc.year_name;
                const programName = alloc.program_name;
                const academicYear = alloc.academic_year;

                if (yearId && !yearsMap.has(yearId)) {
                    yearsMap.set(yearId, {
                        id: yearId,
                        number: yearNumber,
                        name: yearName,
                        program: programName,
                        academicYear: academicYear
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
                option.dataset.academicYear = year.academicYear;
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

    async loadCourseYears() {
        try {
            // Load all course years directly for super admin
            const response = await Api.get('/academic/course-years/');
            const courseYears = response.results || response;

            console.log('Course years loaded:', courseYears.length, 'years');

            // Create years map
            const yearsMap = new Map();
            courseYears.forEach(cy => {
                if (!yearsMap.has(cy.id)) {
                    yearsMap.set(cy.id, {
                        id: cy.id,
                        number: cy.year_number,
                        name: cy.name,
                        program: cy.program_short_name || cy.program_name || cy.name,
                        academicYear: cy.academic_year
                    });
                }
            });

            // Also add years from faculty allocations for completeness
            this.state.facultyAllocations.forEach(alloc => {
                const yearId = alloc.course_year;
                if (yearId && !yearsMap.has(yearId)) {
                    yearsMap.set(yearId, {
                        id: yearId,
                        number: alloc.year_number,
                        name: alloc.year_name,
                        program: alloc.program_name || alloc.year_name,
                        academicYear: alloc.academic_year
                    });
                }
            });

            // Populate dropdown
            const yearSelect = document.getElementById('yearSelect');
            yearSelect.innerHTML = '<option value="">-- Select Year --</option>';

            const yearsArray = Array.from(yearsMap.values()).sort((a, b) => a.number - b.number);
            yearsArray.forEach(year => {
                const option = document.createElement('option');
                option.value = year.id;
                option.dataset.academicYear = year.academicYear;
                option.textContent = `Year ${year.number} - ${Utils.escapeHtml(year.program || year.name || '')}`;
                yearSelect.appendChild(option);
            });

            this.state.years = yearsArray;
            console.log('Years dropdown populated with', yearsArray.length, 'years');
        } catch (error) {
            console.error('Failed to load course years:', error);
            Utils.showToast('Failed to load years', 'danger');
        }
    },

    async loadSubjectsByYear(yearId) {
        const subjectSelect = document.getElementById('subjectSelect');

        if (!yearId) {
            subjectSelect.innerHTML = '<option value="">-- Select Year First --</option>';
            subjectSelect.disabled = true;
            return;
        }

        console.log('Loading subjects for year ID:', yearId);

        // Reset section dropdown
        const sectionSelect = document.getElementById('sectionSelect');
        sectionSelect.innerHTML = '<option value="">-- Select Subject First --</option>';
        sectionSelect.disabled = true;

        try {
            // Load course subjects for the selected year
            const response = await Api.get(`/academic/course-subjects/?course_year=${yearId}`);
            const courseSubjects = response.results || response;

            console.log('Course subjects loaded:', courseSubjects.length);

            subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';
            subjectSelect.disabled = false;

            if (courseSubjects.length === 0) {
                subjectSelect.innerHTML = '<option value="">-- No subjects found for this year --</option>';
                return;
            }

            // Populate subjects dropdown
            courseSubjects.forEach(cs => {
                const option = document.createElement('option');
                option.value = cs.id;
                option.dataset.subjectCode = cs.subject_code;
                option.dataset.subjectName = cs.subject_name;
                option.dataset.academicYear = cs.academic_year;
                option.textContent = `${Utils.escapeHtml(cs.subject_code)} - ${Utils.escapeHtml(cs.subject_name)}`;
                subjectSelect.appendChild(option);
            });

            console.log('Populated subjects dropdown with', courseSubjects.length, 'subjects');

        } catch (error) {
            console.error('Failed to load course subjects:', error);
            subjectSelect.innerHTML = '<option value="">-- Error loading subjects --</option>';
            Utils.showToast('Failed to load subjects: ' + (error.data?.detail || error.message || 'Unknown error'), 'danger');
        }
    },

    async loadSectionsBySubject(courseSubjectId) {
        const sectionSelect = document.getElementById('sectionSelect');
        const subjectSelect = document.getElementById('subjectSelect');

        if (!courseSubjectId) {
            sectionSelect.innerHTML = '<option value="">-- Select Subject First --</option>';
            sectionSelect.disabled = true;
            return;
        }

        console.log('Loading sections for course subject ID:', courseSubjectId);

        try {
            // Get the selected subject to find the course year
            const selectedOption = subjectSelect.options[subjectSelect.selectedIndex];
            const yearId = this.state.selectedYear;

            // Load sections for the selected year
            const response = await Api.get(`/academic/sections/?course_year=${yearId}`);
            const sections = response.results || response;

            console.log('Sections loaded:', sections.length);

            sectionSelect.innerHTML = '<option value="">-- Select Section --</option>';
            sectionSelect.disabled = false;

            if (sections.length === 0) {
                sectionSelect.innerHTML = '<option value="">-- No sections found --</option>';
                return;
            }

            // "Both Sections" - creates one assignment per section on submit
            const bothOption = document.createElement('option');
            bothOption.value = '__both__';
            bothOption.dataset.sectionName = 'Both Sections';
            bothOption.textContent = 'Both Sections';
            sectionSelect.appendChild(bothOption);

            // Populate sections dropdown
            sections.forEach(section => {
                const option = document.createElement('option');
                option.value = section.id;
                option.dataset.sectionName = section.name;
                option.textContent = `Section ${Utils.escapeHtml(section.name)}`;
                sectionSelect.appendChild(option);
            });

            console.log('Populated sections dropdown with', sections.length, 'sections');

        } catch (error) {
            console.error('Failed to load sections:', error);
            sectionSelect.innerHTML = '<option value="">-- Error loading sections --</option>';
            Utils.showToast('Failed to load sections: ' + (error.data?.detail || error.message || 'Unknown error'), 'danger');
        }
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

        // Get selected data from separate dropdowns
        const subjectSelect = document.getElementById('subjectSelect');
        const sectionSelect = document.getElementById('sectionSelect');
        const selectedSubjectOption = subjectSelect.options[subjectSelect.selectedIndex];
        const selectedSectionOption = sectionSelect.options[sectionSelect.selectedIndex];

        const title = document.getElementById('title').value.trim();
        const description = document.getElementById('description').value.trim();
        const courseSubject = selectedSubjectOption?.value; // CourseSubject ID
        const section = selectedSectionOption?.value; // Section ID
        // Resolve academic year with fallbacks: year dropdown -> selected
        // subject's course-year value -> institution's current academic year
        const academicYear = parseInt(this.state.selectedAcademicYear)
            || parseInt(selectedSubjectOption?.dataset.academicYear)
            || this.state.currentAcademicYearId
            || null;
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
            this.showError('subjectSelect', 'Please select a subject');
            return;
        }
        if (!section) {
            this.showError('sectionSelect', 'Please select a section');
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

        // Allow today onwards - only reject dates before today
        const dueDateTime = new Date(dueDate);
        const startOfToday = new Date();
        startOfToday.setHours(0, 0, 0, 0);
        if (dueDateTime < startOfToday) {
            this.showError('dueDate', 'Due date cannot be earlier than today');
            return;
        }

        try {
            const btn = document.getElementById('submitBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = true;
            btnText.textContent = 'Creating...';

            // Only proceed with a valid academic year
            if (!(academicYear && !isNaN(academicYear))) {
                this.showError('yearSelect', 'No academic year available. Please contact admin.');
                btn.disabled = false;
                btnText.textContent = 'Create Assignment';
                return;
            }

            // Resolve target sections: "Both Sections" expands to every
            // section of the year - one assignment is created per section
            let targetSections = [];
            if (section === '__both__') {
                for (const opt of sectionSelect.options) {
                    if (opt.value && opt.value !== '__both__') {
                        targetSections.push(opt.value);
                    }
                }
                if (targetSections.length === 0) {
                    this.showError('sectionSelect', 'No sections available for this year');
                    btn.disabled = false;
                    btnText.textContent = 'Create Assignment';
                    return;
                }
            } else {
                targetSections = [section];
            }

            // Build a fresh FormData per section so the attachment works
            // for every POST
            const buildFormData = (sectionId) => {
                const formData = new FormData();
                formData.append('title', title);
                formData.append('description', description || '');
                formData.append('course_subject', courseSubject);
                formData.append('section', sectionId);
                formData.append('academic_year', academicYear);
                formData.append('assignment_type', assignmentType);
                formData.append('max_marks', maxMarks);
                formData.append('due_date', dueDate);
                formData.append('is_published', publishNow);
                if (attachmentFile) {
                    formData.append('attachment', attachmentFile);
                }
                return formData;
            };

            let successCount = 0;
            let lastError = null;
            for (const sectionId of targetSections) {
                try {
                    await Api.post('/assignment/assignments/', buildFormData(sectionId));
                    successCount++;
                } catch (error) {
                    lastError = error;
                    console.error('Failed to create assignment for section:', sectionId, error);
                }
            }

            if (successCount === targetSections.length) {
                Utils.showToast(
                    targetSections.length > 1
                        ? `Assignment created for ${successCount} sections!`
                        : 'Assignment created successfully!',
                    'success'
                );
            } else if (successCount > 0) {
                Utils.showToast(`Assignment created for ${successCount}/${targetSections.length} sections`, 'warning');
            } else {
                throw lastError || new Error('Failed to create assignment');
            }

            setTimeout(() => {
                window.location.href = '/assignments/';
            }, 1000);
        } catch (error) {
            // Build a meaningful message from DRF's error dict (field errors
            // arrive as arrays keyed by field name, not as "detail")
            let errorMsg = 'Failed to create assignment';
            const fieldToSpan = { academic_year: 'yearSelect' };

            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    if (Array.isArray(error.data[field]) && error.data[field].length > 0) {
                        const message = error.data[field][0];
                        this.showError(fieldToSpan[field] || field, message);
                        if (errorMsg === 'Failed to create assignment') {
                            errorMsg = `${field === 'non_field_errors' ? '' : field.replace(/_/g, ' ') + ': '}${message}`;
                        }
                    } else if (typeof error.data[field] === 'string') {
                        errorMsg = error.data[field];
                    }
                });
            }

            Utils.showToast(errorMsg, 'danger');
        } finally {
            const btn = document.getElementById('submitBtn');
            const btnText = btn.querySelector('.btn-text');
            btn.disabled = false;
            btnText.textContent = 'Create Assignment';
        }
    }
};
