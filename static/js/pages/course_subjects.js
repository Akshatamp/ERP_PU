const CourseSubjects = {

    state: {

        page: 1,

        search: '',

        courseYearFilter: '',

        academicYearFilter: '',

        editingId: null,

        courseYears: [],
        academicYears: [],
        subjectMasters: []

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for Super Admin, Admin Staff, and HOD (create only)
        if (Auth.hasAnyRole('super_admin', 'admin_staff', 'hod')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }

        // Excel bulk import
        ImportHelper.init({
            importUrl: '/academic/course-subjects/import/',
            templateUrl: '/academic/course-subjects/import/template/',
            filename: 'course_subjects_import_template.xlsx',
            roles: ['super_admin', 'admin_staff'],
            onComplete: () => this.loadData(),
        });



        this.bindEvents();

        this.loadDependencies();

        this.loadData();

    },



    bindEvents() {

        document.getElementById('addBtn').addEventListener('click', () => this.openModal());



        const searchInput = document.getElementById('searchInput');

        searchInput.addEventListener('input', Utils.debounce((e) => {

            this.state.search = e.target.value.trim();

            this.state.page = 1;

            this.loadData();

        }, 300));



        document.getElementById('courseYearFilter').addEventListener('change', (e) => {

            this.state.courseYearFilter = e.target.value;

            this.state.page = 1;

            this.loadData();

        });



        const academicYearFilter = document.getElementById('academicYearFilter');
        if (academicYearFilter) academicYearFilter.addEventListener('change', (e) => {

            this.state.academicYearFilter = e.target.value;

            this.state.page = 1;

            // Repopulate Course Year dropdowns filtered by selected academic year
            this.populateCourseYearSelect(document.getElementById('courseYearFilter'));
            this.populateCourseYearSelect(document.getElementById('course_year'));
            // Keep selected course year only if it still belongs to this academic year
            const cyFilter = document.getElementById('courseYearFilter');
            if (cyFilter) this.state.courseYearFilter = cyFilter.value;

            this.loadData();

        });



        document.getElementById('resetFilters').addEventListener('click', () => {

            document.getElementById('searchInput').value = '';

            document.getElementById('courseYearFilter').value = '';
            const ayFilter = document.getElementById('academicYearFilter');
            if (ayFilter) ayFilter.value = '';

            this.state.search = '';

            this.state.courseYearFilter = '';

            // Reset to the current academic year (sensible default)
            const currentYear = (this.state.academicYears || []).find(y => y.is_current);
            this.state.academicYearFilter = currentYear ? currentYear.id : '';
            if (ayFilter) ayFilter.value = this.state.academicYearFilter;

            this.populateCourseYearSelect(document.getElementById('courseYearFilter'));
            this.populateCourseYearSelect(document.getElementById('course_year'));

            this.state.page = 1;

            this.loadData();

        });



        document.getElementById('modalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('cancelBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('modal').addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });



        document.getElementById('modalForm').addEventListener('submit', (e) => this.handleSubmit(e));

    },



    async loadDependencies() {

        try {

            const [ayResp, csResp, subResp] = await Promise.all([

                Api.get('/academic/academic-years/'),

                Api.get('/academic/course-years/', { page_size: 100 }),

                Api.get('/academic/subject-masters/', { page_size: 100 })

            ]);



            this.state.academicYears = ayResp.results || ayResp;

            this.state.courseYears = csResp.results || csResp;

            this.state.subjectMasters = subResp.results || subResp;



            // Populate Academic Year filter
            this.populateAcademicYearSelect(document.getElementById('academicYearFilter'));

            // Auto-select current academic year by default
            const currentYear = (this.state.academicYears || []).find(y => y.is_current);
            if (currentYear) {
                this.state.academicYearFilter = currentYear.id;
                const aySelect = document.getElementById('academicYearFilter');
                if (aySelect) aySelect.value = currentYear.id;
            }

            this.populateCourseYearSelect(document.getElementById('course_year'));

            this.populateCourseYearSelect(document.getElementById('courseYearFilter'));

            this.populateSubjectCheckboxes();

        } catch (error) {

            console.error('Failed to load dependencies:', error);

        }

    },



    populateAcademicYearSelect(select) {

        if (!select) return;

        const currentValue = select.value;

        select.innerHTML = '<option value="">All Academic Years</option>';

        (this.state.academicYears || []).forEach(year => {

            const option = document.createElement('option');

            option.value = year.id;

            option.textContent = Utils.escapeHtml(year.year);

            select.appendChild(option);

        });

        if (currentValue) select.value = currentValue;

    },



    populateCourseYearSelect(select, academicYearId) {

        if (!select) return;

        const currentValue = select.value;

        const isFilter = select.id === 'courseYearFilter';



        select.innerHTML = isFilter ? '<option value="">All Years</option>' : '<option value="">-- Select Course Year --</option>';



        // Chain to the selected academic year - only show course years of that year
        const ayId = academicYearId ?? this.state.academicYearFilter;

        const years = (this.state.courseYears || []).filter(cy =>
            !ayId || String(cy.academic_year || cy.academic_year_id || '') === String(ayId)
        );



        // Group by program for better organization

        const grouped = {};

        years.forEach(cs => {

            const progKey = cs.program_short_name || cs.program_name || 'Unknown Program';

            if (!grouped[progKey]) grouped[progKey] = [];

            grouped[progKey].push(cs);

        });



        Object.keys(grouped).forEach(progName => {

            const optgroup = document.createElement('optgroup');

            optgroup.label = Utils.escapeHtml(progName);

            grouped[progName].forEach(cs => {

                const option = document.createElement('option');

                option.value = cs.id;

                const ayLabel = cs.academic_year_year ? ` (${Utils.escapeHtml(cs.academic_year_year)})` : '';

                option.textContent = `${Utils.escapeHtml(cs.program_short_name || cs.program_name || '')} - Year ${cs.year_number}${ayLabel}`;

                optgroup.appendChild(option);

            });

            select.appendChild(optgroup);

        });



        // Restore the previous selection only if it still belongs to this academic year
        if (currentValue && years.some(cs => String(cs.id) === String(currentValue))) {

            select.value = currentValue;

        }

    },



    populateSubjectCheckboxes() {

        const container = document.getElementById('subject-checkboxes');

        if (!container) return;



        container.innerHTML = '';

        container.style.display = 'block';



        // Group by subject type

        const grouped = {

            'Theory': [],

            'Laboratory': [],

            'Project': [],

            'Elective': [],

            'Seminar': []

        };



        this.state.subjectMasters.forEach(sub => {

            const type = (sub.subject_type || 'other').replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());

            if (!grouped[type]) grouped[type] = [];

            grouped[type].push(sub);

        });



        Object.keys(grouped).forEach(type => {

            if (grouped[type].length === 0) return;



            const typeLabel = document.createElement('div');

            typeLabel.className = 'checkbox-group-label';

            typeLabel.style.cssText = 'font-weight: 600; margin-top: 8px; margin-bottom: 4px; color: var(--text-color);';

            typeLabel.textContent = type;

            container.appendChild(typeLabel);



            grouped[type].forEach(sub => {

                const wrapper = document.createElement('label');

                wrapper.className = 'form-check';

                wrapper.style.cssText = 'display: flex; align-items: center; padding: 4px 0;';



                const checkbox = document.createElement('input');

                checkbox.type = 'checkbox';

                checkbox.name = 'subject';

                checkbox.value = sub.id;

                checkbox.id = `subject_${sub.id}`;

                checkbox.style.marginRight = '8px';



                const span = document.createElement('span');

                span.textContent = `${Utils.escapeHtml(sub.code)} - ${Utils.escapeHtml(sub.name)}`;

                span.style.cursor = 'pointer';



                wrapper.appendChild(checkbox);

                wrapper.appendChild(span);

                container.appendChild(wrapper);

            });

        });

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.courseYearFilter) params.course_year = this.state.courseYearFilter;

            if (this.state.academicYearFilter) params.academic_year = this.state.academicYearFilter;



            const response = await Api.get('/academic/course-subjects/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'CourseSubjects.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load course subjects. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No course subjects found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => {

            const semesterLabel = `${item.course_year_program || ''} - Year ${item.year_number || ''}`.trim();

            return `

                <tr>

                    <td>

                        <div>

                            <div class="font-weight-bold">${Utils.escapeHtml(semesterLabel)}</div>

                            <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(item.course_year_name || item.course_semester_name || '-')}</div>

                        </div>

                    </td>

                    <td><span class="badge badge-info">${Utils.escapeHtml(item.subject_code || '-')}</span></td>

                    <td>${Utils.escapeHtml(item.subject_name || '-')}</td>

                    <td>${this.getSubjectTypeBadge(item.subject_type)}</td>

                    <td>${item.lecture_hours_per_week !== null && item.lecture_hours_per_week !== undefined ? item.lecture_hours_per_week : '-'}</td>

                    <td>${item.practical_hours_per_week !== null && item.practical_hours_per_week !== undefined ? item.practical_hours_per_week : '-'}</td>

                    <td>

                        <button class="btn btn-sm btn-primary" onclick="CourseSubjects.openModal('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>
                            <i class="fas fa-edit"></i>
                        </button>

                        <button class="btn btn-sm btn-danger" onclick="CourseSubjects.handleDelete('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>
                            <i class="fas fa-trash"></i>
                        </button>

                    </td>

                </tr>

            `;

        }).join('');

    },



    getSubjectTypeBadge(type) {

        const typeColors = {

            'theory': 'primary',

            'laboratory': 'success',

            'project': 'warning',

            'elective': 'info',

            'seminar': 'secondary'

        };

        const color = typeColors[type] || 'secondary';

        const label = (type || '').replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());

        return `<span class="badge badge-${color}">${Utils.escapeHtml(label)}</span>`;

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    },



    async openModal(id = null) {

        // HOD can only create; edit stays Super Admin / Admin Staff
        const canOpen = Auth.hasAnyRole('super_admin', 'admin_staff') || (Auth.hasRole('hod') && !id);
        if (!canOpen) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        if (id) {

            try {

                const data = await Api.get(`/academic/course-subjects/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Course Subject';



                const getOptionId = (val) => {
                    if (!val) return '';
                    return typeof val === 'object' ? val.id : val;
                };

                // Ensure the modal shows course years of the edited record's academic year
                const cyAcademicYear = getOptionId(data.course_year?.academic_year);
                if (cyAcademicYear) {
                    this.populateCourseYearSelect(document.getElementById('course_year'), cyAcademicYear);
                }

                document.getElementById('course_year').value = getOptionId(data.course_year) || getOptionId(data.course_semester) || '';

                // Uncheck all subject checkboxes first
                document.querySelectorAll('input[name="subject"]').forEach(cb => cb.checked = false);
                // Check the relevant subject checkbox
                const subjectId = getOptionId(data.subject);
                const subjectCheckbox = document.getElementById(`subject_${subjectId}`);
                if (subjectCheckbox) subjectCheckbox.checked = true;

                document.getElementById('is_elective').checked = data.is_elective || false;

                document.getElementById('is_practical').checked = data.is_practical || false;

                document.getElementById('lecture_hours').value = data.lecture_hours_per_week !== null && data.lecture_hours_per_week !== undefined ? data.lecture_hours_per_week : '';

                document.getElementById('lab_hours').value = data.practical_hours_per_week !== null && data.practical_hours_per_week !== undefined ? data.practical_hours_per_week : '';

                document.getElementById('tutorial_hours').value = '';

            } catch (error) {

                Utils.showToast('Failed to load course subject details', 'danger');

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Course Subject';

            form.reset();

            document.getElementById('is_elective').checked = false;

            document.getElementById('is_practical').checked = false;

        }



        modal.classList.add('active');

    },



    closeModal() {

        document.getElementById('modal').classList.remove('active');

        document.getElementById('modalForm').reset();

        // Uncheck all subject checkboxes
        document.querySelectorAll('input[name="subject"]').forEach(cb => cb.checked = false);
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

        const fieldMapping = {
            'lecture_hours_per_week': 'lecture_hours',
            'practical_hours_per_week': 'lab_hours'
        };
        const elementId = fieldMapping[field] || field;

        const group = document.getElementById(elementId)?.closest('.form-group');

        const errorSpan = document.getElementById(`${elementId}-error`);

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



        const lectureHoursVal = document.getElementById('lecture_hours').value;
        const labHoursVal = document.getElementById('lab_hours').value;

        // Get all selected subject checkboxes
        const selectedSubjects = Array.from(document.querySelectorAll('input[name="subject"]:checked'))
            .map(cb => cb.value);

        const formData = {

            course_year: document.getElementById('course_year').value || null,

            subject: selectedSubjects.length > 0 ? selectedSubjects[0] : null,

            is_elective: document.getElementById('is_elective').checked,

            is_practical: document.getElementById('is_practical').checked,

            lecture_hours_per_week: lectureHoursVal !== '' ? parseInt(lectureHoursVal) : 0,

            practical_hours_per_week: labHoursVal !== '' ? parseInt(labHoursVal) : 0

        };



        if (!formData.course_year) {

            this.showError('course_year', 'Course year is required');

            return;

        }

        if (selectedSubjects.length === 0) {

            this.showError('subject', 'At least one subject must be selected');

            return;

        }



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {
                // Editing - only update the single subject
                await Api.patch(`/academic/course-subjects/${this.state.editingId}/`, formData);
                Utils.showToast('Course subject updated successfully', 'success');
            } else {
                // Creating - create multiple course-subjects, one for each selected subject
                const promises = selectedSubjects.map(subjectId => {
                    return Api.post('/academic/course-subjects/', {
                        ...formData,
                        subject: subjectId
                    });
                });

                await Promise.all(promises);
                Utils.showToast(`${selectedSubjects.length} course subject(s) created successfully`, 'success');
            }



            this.closeModal();

            this.loadData();

        } catch (error) {

            const errorMsg = error.data?.detail || 'Failed to save course subject';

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

        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }

        try {
            // Get course subject info for the modal
            const subjectData = await Api.get(`/academic/course-subjects/${id}/`);
            const subjectName = subjectData.subject?.code || 'this course subject';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(subjectName, 'Course Subject');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/course-subjects/${id}/`;
                successMessage = 'Course Subject temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete course subject.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/course-subjects/${id}/permanent-delete/`;
                successMessage = 'Course Subject permanently deleted from database.';
                errorMessage = 'Failed to permanently delete course subject.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();

        } catch (error) {
            let errorMsg = 'Failed to delete course subject. ';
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

