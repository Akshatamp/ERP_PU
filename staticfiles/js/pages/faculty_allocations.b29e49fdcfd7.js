const FacultyAllocations = {

    state: {

        page: 1,

        search: '',

        academicYearFilter: '',

        facultyFilter: '',

        editingId: null,

        programs: [],

        academicYears: [],

        faculty: [],

        courseSemesters: [],

        courseSubjects: [],

        sections: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for Super Admin and HOD

        if (Auth.hasAnyRole('super_admin', 'hod', 'principal')) {

            document.getElementById('addBtn').style.display = 'inline-flex';

        }



        this.bindEvents();

        this.loadDependencies();

        this.loadData();

    },



    bindEvents() {

        document.getElementById('addBtn').addEventListener('click', () => this.openModal());



        const searchInput = document.getElementById('searchInput');

        if (searchInput) {

            searchInput.addEventListener('input', Utils.debounce((e) => {

                this.state.search = e.target.value.trim();

                this.state.page = 1;

                this.loadData();

            }, 300));

        }



        const academicYearFilter = document.getElementById('academicYearFilter');

        if (academicYearFilter) {

            academicYearFilter.addEventListener('change', (e) => {

                this.state.academicYearFilter = e.target.value;

                this.state.page = 1;

                this.loadData();

            });

        }



        const facultyFilter = document.getElementById('facultyFilter');

        if (facultyFilter) {

            facultyFilter.addEventListener('change', (e) => {

                this.state.facultyFilter = e.target.value;

                this.state.page = 1;

                this.loadData();

            });

        }



        document.getElementById('resetFilters').addEventListener('click', () => {

            if (searchInput) searchInput.value = '';

            if (academicYearFilter) academicYearFilter.value = '';

            if (facultyFilter) facultyFilter.value = '';

            this.state.search = '';

            this.state.academicYearFilter = '';

            this.state.facultyFilter = '';

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());



        const selectAllSections = document.getElementById('selectAllSections');

        if (selectAllSections) {

            selectAllSections.addEventListener('click', (e) => {

                e.preventDefault();

                Array.from(document.getElementById('section').options).forEach(opt => { opt.selected = true; });

            });

        }



        const clearSections = document.getElementById('clearSections');

        if (clearSections) {

            clearSections.addEventListener('click', (e) => {

                e.preventDefault();

                Array.from(document.getElementById('section').options).forEach(opt => { opt.selected = false; });

            });

        }



        // "Select All Sections" checkbox: select/deselect every section for the year
        const sectionSelectAll = document.getElementById('sectionSelectAll');

        if (sectionSelectAll) {

            sectionSelectAll.addEventListener('change', (e) => {

                const sectionSelectEl = document.getElementById('section');

                Array.from(sectionSelectEl.options).forEach(opt => { opt.selected = e.target.checked; });

            });

        }



        // Keep the checkbox in sync when sections are (de)selected manually
        const sectionSelectEl = document.getElementById('section');

        if (sectionSelectEl) {

            sectionSelectEl.addEventListener('change', () => this.syncSectionSelectAll());

        }

        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('modal').addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });



        document.getElementById('modalForm').addEventListener('submit', (e) => this.handleSubmit(e));



        // Dynamic dropdown change handlers

        this.setupDynamicDropdowns();

    },



    setupDynamicDropdowns() {

        // Program change -> Load Course Years

        const programSelect = document.getElementById('program');

        if (programSelect) {

            programSelect.addEventListener('change', async (e) => {

                const programId = e.target.value;

                const courseSemesterSelect = document.getElementById('course_semester');



                if (courseSemesterSelect) {

                    courseSemesterSelect.innerHTML = '<option value="">-- Select Course Year --</option>';

                    document.getElementById('subject').innerHTML = '<option value="">-- Select Subject --</option>';

                    document.getElementById('section').innerHTML = '';



                    if (programId) {

                        courseSemesterSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                        try {

                            const response = await Api.get(`/academic/course-years/?program=${programId}`);

                            this.state.courseSemesters = response.results || response;

                            this.populateCourseSemesterSelect(courseSemesterSelect);

                        } catch (error) {

                            courseSemesterSelect.innerHTML = '<option value="">-- Select Course Year --</option>';

                        }

                    }

                }

            });

        }



        // Course Year change -> Load Subjects and Sections

        const courseSemesterSelect = document.getElementById('course_semester');

        if (courseSemesterSelect) {

            courseSemesterSelect.addEventListener('change', async (e) => {

                const semesterId = e.target.value;

                const programId = document.getElementById('program').value;

                const subjectSelect = document.getElementById('subject');

                const sectionSelect = document.getElementById('section');



                    subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';

                    sectionSelect.innerHTML = '';



                    if (semesterId) {

                        subjectSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                        sectionSelect.innerHTML = '<option value="" disabled>Loading...</option>';



                        try {

                            const [subjectResp, sectionResp] = await Promise.all([

                                Api.get(`/academic/course-subjects/?course_year=${semesterId}`),

                                Api.get(`/academic/sections/?course_year=${semesterId}&program=${programId}`)

                            ]);



                            this.state.courseSubjects = subjectResp.results || subjectResp;

                            this.state.sections = sectionResp.results || sectionResp;



                            this.populateSubjectSelect(subjectSelect);

                            this.populateSectionSelect(sectionSelect);

                        } catch (error) {

                            subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';

                            sectionSelect.innerHTML = '';

                        }

                }

            });

        }

    },



    async loadDependencies() {

        try {

            const [progResp, yearResp, facultyResp] = await Promise.all([

                Api.get('/academic/programs/'),

                Api.get('/academic/academic-years/'),

                Api.get('/auth/users/?role=faculty&is_active=true')

            ]);



            this.state.programs = progResp.results || progResp;

            this.state.academicYears = yearResp.results || yearResp;

            this.state.faculty = facultyResp.results || facultyResp;



            this.populateProgramSelect();

            this.populateAcademicYearSelect(document.getElementById('academic_year'));

            this.populateAcademicYearSelect(document.getElementById('academicYearFilter'));

            this.populateFacultySelect(document.getElementById('faculty'));

            this.populateFacultySelect(document.getElementById('facultyFilter'));

        } catch (error) {

            console.error('Failed to load dependencies:', error);

        }

    },



    populateProgramSelect() {

        const select = document.getElementById('program');

        if (!select) return;



        select.innerHTML = '<option value="">-- Select Program --</option>';



        const user = Api.getUser();

        const userDept = user?.employee_profile?.department;



        let programsToShow = this.state.programs;



        // If HOD, filter by their department

        if (Auth.hasRole('hod') && userDept) {

            programsToShow = this.state.programs.filter(p => p.department === userDept);

        }



        programsToShow.forEach(prog => {

            const option = document.createElement('option');

            option.value = prog.id;

            option.textContent = Utils.escapeHtml(prog.short_name || prog.name);

            select.appendChild(option);

        });

    },



    populateAcademicYearSelect(select) {

        if (!select) return;

        const currentValue = select.value;

        const isFilter = select.id === 'academicYearFilter';



        select.innerHTML = isFilter ? '<option value="">All Academic Years</option>' : '<option value="">-- Select Academic Year --</option>';



        this.state.academicYears.forEach(year => {

            const option = document.createElement('option');

            option.value = year.id;

            option.textContent = Utils.escapeHtml(year.year);

            select.appendChild(option);

        });



        if (currentValue) select.value = currentValue;

    },



    populateFacultySelect(select) {

        if (!select) return;

        const currentValue = select.value;

        const isFilter = select.id === 'facultyFilter';



        select.innerHTML = isFilter ? '<option value="">All Faculty</option>' : '<option value="">-- Select Faculty --</option>';



        const user = Api.getUser();

        const userDept = user?.employee_profile?.department;



        let facultyToShow = this.state.faculty;



        // If HOD, filter faculty by their department

        if (Auth.hasRole('hod') && userDept) {

            facultyToShow = this.state.faculty.filter(f => f.employee_profile?.department === userDept);

        }



        facultyToShow.forEach(fac => {

            const option = document.createElement('option');

            option.value = fac.id;

            option.textContent = `${Utils.escapeHtml(fac.first_name)} ${Utils.escapeHtml(fac.last_name)}`;

            select.appendChild(option);

        });



        if (currentValue) select.value = currentValue;

    },



    populateCourseSemesterSelect(select) {

        if (!select) return;

        const currentValue = select.value;



        select.innerHTML = '<option value="">-- Select Course Year --</option>';



        this.state.courseSemesters.forEach(cs => {

            const option = document.createElement('option');

            option.value = cs.id;

            option.textContent = `Year ${(cs.year_number)} - ${Utils.escapeHtml(cs.name || '')}`;

            select.appendChild(option);

        });



        if (currentValue) select.value = currentValue;

    },



    populateSubjectSelect(select) {

        if (!select) return;



        select.innerHTML = '<option value="">-- Select Subject --</option>';



        this.state.courseSubjects.forEach(cs => {

            const option = document.createElement('option');

            option.value = cs.id;

            option.textContent = `${Utils.escapeHtml(cs.subject_code)} - ${Utils.escapeHtml(cs.subject_name)}`;

            select.appendChild(option);

        });

    },



    populateSectionSelect(select) {

        if (!select) return;

        select.innerHTML = '';

        this.state.sections.forEach(sec => {

            const option = document.createElement('option');

            option.value = sec.id;

            // Show only section name (sec.name already contains "Section A", "Section B", etc.)
            option.textContent = Utils.escapeHtml(sec.name);

            select.appendChild(option);

        });

        // Fresh section list for a new year/program - reset the Select All checkbox
        this.syncSectionSelectAll(false);

    },

    syncSectionSelectAll(checked) {
        const box = document.getElementById('sectionSelectAll');
        if (!box) return;
        if (typeof checked === 'boolean') {
            box.checked = checked;
            return;
        }
        const sectionSelectEl = document.getElementById('section');
        const opts = sectionSelectEl ? Array.from(sectionSelectEl.options) : [];
        box.checked = opts.length > 0 && opts.every(opt => opt.selected);
    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;

            if (this.state.facultyFilter) params.faculty = this.state.facultyFilter;



            const response = await Api.get('/academic/faculty-subject-allocations/', params);

            this.renderTable(response.results || []);

            const totalPages = response.total_pages || Math.ceil(response.count / 100) || 1;
            Utils.renderPagination('pagination-container', response.page || 1, totalPages, 'FacultyAllocations.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load faculty allocations. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No faculty allocations found</td></tr>';

            return;

        }



        const canEdit = Auth.hasAnyRole('super_admin', 'hod', 'principal');



        tbody.innerHTML = data.map(item => {
            const fullName = item.faculty_name || 'Unknown';
            const initials = (fullName.match(/\b\w/g) || []).join('').toUpperCase().slice(0, 2);
            const programName = item.program_name || '-';
            const subCode = item.course_subject_code || '-';
            const subName = item.course_subject_name || '-';
            const secName = item.section_name ? 'Section ' + item.section_name : 'All Sections';
            const yearName = item.year_name || '-';
            return `
            <tr>
                <td>
                    <div class="d-flex align-center gap-2">
                        <div class="user-avatar-sm">${initials}</div>
                        <div>
                            <div class="font-weight-bold">${Utils.escapeHtml(fullName)}</div>
                            <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(item.faculty_email || '')}</div>
                        </div>
                    </div>
                </td>
                <td>
                    <span class="badge badge-primary">${Utils.escapeHtml(programName)}</span>
                </td>
                <td>
                    <span class="badge badge-info">${Utils.escapeHtml(subCode)}</span>
                    <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(subName)}</div>
                </td>
                <td>${secName}</td>
                <td>${Utils.escapeHtml(yearName)}</td>
                <td>${Utils.escapeHtml(item.academic_year_year || '-')}</td>
                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="FacultyAllocations.openModal('${item.id}')" ${!canEdit ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="FacultyAllocations.handleDelete('${item.id}')" ${!canEdit ? 'disabled' : ''}>
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>
            `;
        }).join('');

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    async openModal(id = null) {

        if (!Auth.hasAnyRole('super_admin', 'hod', 'principal')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        // Reset all dynamic selects

        document.getElementById('course_semester').innerHTML = '<option value="">-- Select Course Year --</option>';

        document.getElementById('subject').innerHTML = '<option value="">-- Select Subject --</option>';

        document.getElementById('section').innerHTML = '';

        this.syncSectionSelectAll(false);



        if (id) {

            try {

                const data = await Api.get(`/academic/faculty-subject-allocations/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Faculty Allocation';



                // Normalize detail response (nested objects) into plain IDs

                const academicYearId = data.academic_year?.id ?? data.academic_year ?? '';

                const facultyId = data.faculty?.id ?? data.faculty ?? '';

                const courseSubjectId = data.course_subject?.id ?? data.course_subject ?? '';

                const sectionId = data.section?.id ?? data.section ?? null;

                const courseYearId = data.course_subject?.course_year?.id

                    ?? data.course_subject?.course_year

                    ?? data.course_year

                    ?? '';

                const programId = data.course_subject?.course_year?.program

                    ?? data.course_subject?.course_year?.program_id

                    ?? '';



                // Populate dependent selects first

                await this.loadDependentDataForEdit(programId, courseYearId);



                document.getElementById('academic_year').value = academicYearId || '';

                document.getElementById('program').value = programId || '';

                document.getElementById('course_semester').value = courseYearId || '';

                document.getElementById('subject').value = courseSubjectId || '';

                document.getElementById('faculty').value = facultyId || '';



                // section is a multi-select: mark matching option(s) as selected

                const sectionSelect = document.getElementById('section');

                Array.from(sectionSelect.options).forEach(opt => {

                    opt.selected = (sectionId !== null && String(opt.value) === String(sectionId));

                });



                document.getElementById('is_active').checked = data.is_active !== false;

            } catch (error) {

                Utils.showToast('Failed to load allocation details', 'danger');

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Faculty Allocation';

            form.reset();

            document.getElementById('is_active').checked = true;

        }



        modal.classList.add('active');

    },



    async loadDependentDataForEdit(programId, courseYearId) {

        // Load Course Years for the program

        if (programId) {

            try {

                const csResp = await Api.get(`/academic/course-years/?program=${programId}`);

                this.state.courseSemesters = csResp.results || csResp;

                this.populateCourseSemesterSelect(document.getElementById('course_semester'));

            } catch (error) {

                console.error('Failed to load Course Years:', error);

            }

        }



        // Load subjects and sections for the Course Year

        if (courseYearId) {

            try {

                const [subResp, secResp] = await Promise.all([

                    Api.get(`/academic/course-subjects/?course_year=${courseYearId}`),

                    Api.get(`/academic/sections/?course_year=${courseYearId}&program=${programId}`)

                ]);



                this.state.courseSubjects = subResp.results || subResp;

                this.state.sections = secResp.results || secResp;



                this.populateSubjectSelect(document.getElementById('subject'));

                this.populateSectionSelect(document.getElementById('section'));

            } catch (error) {

                console.error('Failed to load subjects/sections:', error);

            }

        }

    },



    closeModal() {

        document.getElementById('modal').classList.remove('active');

        document.getElementById('modalForm').reset();



        // Reset dependent selects

        document.getElementById('course_semester').innerHTML = '<option value="">-- Select Course Year --</option>';

        document.getElementById('subject').innerHTML = '<option value="">-- Select Subject --</option>';

        document.getElementById('section').innerHTML = '';



        this.state.editingId = null;

        this.clearErrors();

    },



    clearErrors() {

        document.querySelectorAll('.form-group').forEach(group => group.classList.remove('has-error'));

        document.querySelectorAll('.error-text').forEach(span => span.textContent = '');

        const alertBox = document.getElementById('modalAlert');

        if (alertBox) alertBox.style.display = 'none';

    },



    showError(field, message) {

        const group = document.getElementById(field)?.closest('.form-group');

        const errorSpan = document.getElementById(`${field}-error`);

        if (group && errorSpan) {

            group.classList.add('has-error');

            errorSpan.textContent = message;

        }

    },



    showNonFieldErrors(errors) {

        const alertBox = document.getElementById('modalAlert');

        if (alertBox && errors) {

            alertBox.innerHTML = errors.join('<br>');

            alertBox.style.display = 'block';

        }

    },



    async handleSubmit(e) {

        e.preventDefault();



        this.clearErrors();



        const formData = {

            academic_year: document.getElementById('academic_year').value || null,

            program: document.getElementById('program').value || null,

            course_semester: document.getElementById('course_semester').value || null,

            course_subject: document.getElementById('subject').value || null,

            faculty: document.getElementById('faculty').value || null,

            is_active: document.getElementById('is_active').checked

        };



        if (!formData.academic_year) {

            this.showError('academic_year', 'Academic year is required');

            return;

        }

        if (!formData.program) {

            this.showError('program', 'Program is required');

            return;

        }

        if (!formData.course_semester) {

            this.showError('course_semester', 'Course Year is required');

            return;

        }

        if (!formData.course_subject) {

            this.showError('subject', 'Subject is required');

            return;

        }

        if (!formData.faculty) {

            this.showError('faculty', 'Faculty is required');

            return;

        }



        const sectionSelect = document.getElementById('section');

        const selectedSections = Array.from(sectionSelect.selectedOptions)

            .map(opt => opt.value)

            .filter(Boolean);



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                if (selectedSections.length > 1) {

                    this.showError('section', 'Select only one section when editing (or clear for "All Sections")');

                    return;

                }

                formData.section = selectedSections[0] || null;

                await Api.patch(`/academic/faculty-subject-allocations/${this.state.editingId}/`, formData);

                Utils.showToast('Faculty allocation updated successfully', 'success');

            } else if (selectedSections.length > 0) {

                // One allocation per selected section
                let created = 0;

                let duplicates = 0;

                let failed = 0;



                for (const sectionId of selectedSections) {

                    try {

                        await Api.post('/academic/faculty-subject-allocations/', { ...formData, section: sectionId });

                        created++;

                    } catch (err) {

                        const nonField = err.data?.non_field_errors || err.data?.detail;

                        const isDuplicate = !!nonField;

                        if (isDuplicate) duplicates++;

                        else failed++;

                        console.error('Failed to allocate section:', sectionId, err.data);

                    }

                }



                const parts = [];

                if (created) parts.push(`${created} created`);

                if (duplicates) parts.push(`${duplicates} already exist (skipped)`);

                if (failed) parts.push(`${failed} failed`);



                if (created > 0) {

                    Utils.showToast(`Faculty allocation: ${parts.join(', ')}`, failed ? 'warning' : 'success');

                } else if (duplicates > 0 && failed === 0) {

                    Utils.showToast('Allocation already exists for the selected section(s)', 'warning');

                } else {

                    Utils.showToast('Failed to create faculty allocation', 'danger');

                    return;

                }

            } else {

                // No section selected -> allocation for All Sections
                await Api.post('/academic/faculty-subject-allocations/', formData);

                Utils.showToast('Faculty allocation created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            const errorMsg = error.data?.detail || 'Failed to save faculty allocation';

            Utils.showToast(errorMsg, 'danger');



            if (error.data) {

                Object.keys(error.data).forEach(field => {

                    if (field === 'non_field_errors') {

                        this.showNonFieldErrors(Array.isArray(error.data[field]) ? error.data[field] : [error.data[field]]);

                    } else if (Array.isArray(error.data[field])) {

                        this.showError(field, error.data[field][0]);

                    }

                });

            }

        } finally {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = false;

            btnText.textContent = 'Save';

        }

    },



    async handleDelete(id) {

        if (!Auth.hasAnyRole('super_admin', 'hod', 'principal')) {

            Utils.showToast('You do not have permission to perform this action', 'danger');

            return;

        }

        try {
            // Get faculty allocation info for the modal
            const allocationData = await Api.get(`/academic/faculty-subject-allocations/${id}/`);
            const allocationName = allocationData.faculty_name || allocationData.faculty_email || 'this allocation';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(allocationName, 'Faculty Allocation');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/faculty-subject-allocations/${id}/`;
                successMessage = 'Faculty Allocation temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete faculty allocation.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/faculty-subject-allocations/${id}/permanent-delete/`;
                successMessage = 'Faculty Allocation permanently deleted from database.';
                errorMessage = 'Failed to permanently delete faculty allocation.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();

        } catch (error) {
            let errorMsg = 'Failed to delete faculty allocation. ';
            if (error.data) {
                if (error.data.error) {
                    errorMsg = error.data.error;
                } else if (error.data.detail) {
                    errorMsg += error.data.detail;
                } else if (typeof error.data === 'string') {
                    errorMsg = error.data;
                }
            } else if (error.message) {
                errorMsg = error.message;
            }
            Utils.showToast(errorMsg, 'danger');
        }

    }

};

