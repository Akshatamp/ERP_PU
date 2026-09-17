const Sections = {

    state: {

        page: 1,

        search: '',

        courseYearFilter: '',

        academicYearFilter: '',

        editingId: null,

        courseYears: [],
        academicYears: [],
        employees: [],

        sectionStudentCounts: [],

        // Year-1 seat-limit context for the Add/Edit modal (set by updateCapacityLimit)
        capacityLimit: null,

        // Default filter settings - will be set after course years load
        defaultCourseYearName: 'PCMB'

    },



    async init() {

        if (!Auth.requireAuth()) return;



        // Show Add button for Super Admin and Admin Staff
        if (Auth.hasAnyRole('super_admin', 'admin_staff')) {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }



        this.bindEvents();

        await this.loadDependencies();

        // Load section cards first to get student counts, then render table
        await this.loadSectionCards();

        this.loadData();

    },



    bindEvents() {

        const addBtn = document.getElementById('addBtn');
        if (addBtn) addBtn.addEventListener('click', () => this.openModal());



        const searchInput = document.getElementById('searchInput');

        if (searchInput) searchInput.addEventListener('input', Utils.debounce(async (e) => {

            this.state.search = e.target.value.trim();

            this.state.page = 1;

            await this.loadSectionCards();

            this.loadData();

        }, 300));



        const courseYearFilter = document.getElementById('courseYearFilter');
        if (courseYearFilter) courseYearFilter.addEventListener('change', async (e) => {

            this.state.courseYearFilter = e.target.value;

            this.state.page = 1;

            await this.loadSectionCards();

            this.loadData();

        });



        const academicYearFilter = document.getElementById('academicYearFilter');
        if (academicYearFilter) academicYearFilter.addEventListener('change', async (e) => {

            this.state.academicYearFilter = e.target.value;

            this.state.page = 1;

            // Re-chain the course year dropdowns to the newly selected academic year
            this.populateCourseYearSelect(document.getElementById('courseYearFilter'));
            this.populateCourseYearSelect(document.getElementById('course_year'));

            // Keep the selected course year only if it still belongs to this academic year
            this.state.courseYearFilter = document.getElementById('courseYearFilter').value;

            await this.loadSectionCards();

            this.loadData();

        });



        const resetFilters = document.getElementById('resetFilters');
        if (resetFilters) resetFilters.addEventListener('click', async () => {

            if (searchInput) searchInput.value = '';

            if (courseYearFilter) courseYearFilter.value = '';

            this.state.search = '';

            this.state.courseYearFilter = '';

            // Reset to the current academic year (the sensible default)
            const currentYear = (this.state.academicYears || []).find(y => y.is_current);
            this.state.academicYearFilter = currentYear ? currentYear.id : '';

            const aySelect = document.getElementById('academicYearFilter');
            if (aySelect) aySelect.value = this.state.academicYearFilter;

            this.populateCourseYearSelect(document.getElementById('courseYearFilter'));
            this.populateCourseYearSelect(document.getElementById('course_year'));

            this.state.page = 1;

            await this.loadSectionCards();

            this.loadData();

        });



        document.getElementById('modalClose')?.addEventListener('click', () => this.closeModal());

        document.getElementById('cancelBtn')?.addEventListener('click', () => this.closeModal());

        document.getElementById('modal')?.addEventListener('click', (e) => {

            if (e.target.id === 'modal') this.closeModal();

        });



        document.getElementById('modalForm')?.addEventListener('submit', (e) => this.handleSubmit(e));

        // Re-compute the capacity limit when the course year changes inside the modal
        document.getElementById('course_year')?.addEventListener('change', () => this.updateCapacityLimit());

    },



    async loadDependencies() {

        try {

            const [ayResponse, csResponse, empResponse] = await Promise.all([
                Api.get('/academic/academic-years/'),
                Api.get('/academic/course-years/'),
                Api.get('/hr/employees/')
            ]);

            this.state.academicYears = ayResponse.results || ayResponse;
            this.state.courseYears = csResponse.results || csResponse;
            this.state.employees = empResponse.results || empResponse;

            this.populateAcademicYearSelect(document.getElementById('academicYearFilter'));

            // Auto-select the current academic year by default
            const currentYear = (this.state.academicYears || []).find(y => y.is_current);
            if (currentYear) {
                this.state.academicYearFilter = currentYear.id;
                const aySelect = document.getElementById('academicYearFilter');
                if (aySelect) aySelect.value = currentYear.id;
            }

            this.populateCourseYearSelect(document.getElementById('course_year'));
            this.populateClassTeacherSelect(document.getElementById('class_teacher'));

            this.populateCourseYearSelect(document.getElementById('courseYearFilter'));

            // Set default course year filter to PCMB Year 1 if found
            this.setDefaultCourseYearFilter();

        } catch (error) {

            console.error('Failed to load course years:', error);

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
            !ayId || String(cy.academic_year || '') === String(ayId)
        );



        // Group by program for better organization

        const grouped = {};

        years.forEach(cs => {

            const progKey = cs.program_name || 'Unknown Program';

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

                option.textContent = `Year ${cs.year_number} - ${Utils.escapeHtml(cs.name || cs.academic_year_year || '')}${ayLabel}`;

                optgroup.appendChild(option);

            });

            select.appendChild(optgroup);

        });



        // Restore the previous selection only if it still belongs to this academic year
        if (currentValue && years.some(cs => String(cs.id) === String(currentValue))) {

            select.value = currentValue;

        }

    },

    populateClassTeacherSelect(select) {
        const currentValue = select.value;
        select.innerHTML = '<option value="">-- Select Faculty --</option>';

        const employees = this.state.employees || [];
        const facultyList = employees.filter(e =>
            e.user_details && e.user_details.role_name === 'Faculty'
        );

        facultyList.forEach(emp => {
            const name = emp.full_name || `${emp.user_details?.first_name || ''} ${emp.user_details?.last_name || ''}`.trim() || emp.employee_id;
            const option = document.createElement('option');
            option.value = emp.id;
            option.textContent = `${name} (${emp.employee_id})`;
            select.appendChild(option);
        });

        if (currentValue) select.value = currentValue;
    },

    setDefaultCourseYearFilter() {
        // Find PCMB Year 1 course year and set it as default filter
        const filterSelect = document.getElementById('courseYearFilter');
        if (!filterSelect) return;

        // Log available course years for debugging
        console.log('Available course years:', this.state.courseYears.map(cy => ({
            id: cy.id,
            program_name: cy.program_name,
            name: cy.name,
            year_number: cy.year_number,
            academic_year: cy.academic_year
        })));

        // Scope the search to the selected academic year
        let available = this.state.courseYears;
        if (this.state.academicYearFilter) {
            available = available.filter(cy => String(cy.academic_year || '') === String(this.state.academicYearFilter));
        }

        // Look for a course year with multiple possible PCMB variations and year_number === 1
        // Also check if program name or course year name contains PCMB (case-insensitive)
        const defaultYear = available.find(cy => {
            if (cy.year_number !== 1) return false;

            const programName = (cy.program_name || '').toLowerCase();
            const courseYearName = (cy.name || '').toLowerCase();

            // Check for multiple PCMB variations
            const isPCMB = programName.includes('pcmb') ||
                          programName.includes('physics chemistry') ||
                          programName.includes('p.c.m.b') ||
                          courseYearName.includes('pcmb') ||
                          courseYearName.includes('physics chemistry');

            console.log(`Course Year ${cy.id}: program="${programName}", name="${courseYearName}", isPCMB=${isPCMB}`);
            return isPCMB;
        });

        if (defaultYear) {
            console.log('Setting default course year filter to:', defaultYear);
            this.state.courseYearFilter = defaultYear.id;
            filterSelect.value = defaultYear.id;
        } else {
            console.warn('PCMB Year 1 not found in course years');
            // Fallback: use the first available Year 1 course year
            const firstYear1 = available.find(cy => cy.year_number === 1);
            if (firstYear1) {
                console.log('Using fallback course year:', firstYear1);
                this.state.courseYearFilter = firstYear1.id;
                filterSelect.value = firstYear1.id;
            } else {
                console.warn('No Year 1 course years found');
                this.state.courseYearFilter = filterSelect.value || '';
            }
        }
    },

    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = { page: this.state.page };

            if (this.state.search) params.search = this.state.search;

            if (this.state.courseYearFilter) params.course_year = this.state.courseYearFilter;

            if (this.state.academicYearFilter) params.academic_year_id = this.state.academicYearFilter;



            const response = await Api.get('/academic/sections/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Sections.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load sections. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    async loadSectionCards() {
        const container = document.getElementById('sectionCards');
        if (!container) return;

        try {
            // Fetch ALL sections (disable pagination to get all sections for cards)
            const params = { page_size: 1000 };
            if (this.state.academicYearFilter) params.academic_year_id = this.state.academicYearFilter;
            const response = await Api.get('/academic/sections/', params);
            const sections = response.results || response || [];

            // Fetch student counts for each section
            const sectionsWithCounts = await Promise.all(
                sections.map(async (section) => {
                    try {
                        const studentsResponse = await Api.get('/student/students/', { current_section: section.id, page_size: 1 });
                        const count = studentsResponse.count || studentsResponse.total_count || 0;
                        return { ...section, student_count: count };
                    } catch (error) {
                        console.error(`Failed to fetch student count for section ${section.id}:`, error);
                        return { ...section, student_count: 0 };
                    }
                })
            );

            this.state.sectionStudentCounts = sectionsWithCounts;
            this.renderSectionCards(sectionsWithCounts);
        } catch (error) {
            console.error('Failed to load section cards:', error);
            container.innerHTML = '<div class="text-center text-secondary">Failed to load section cards</div>';
        }
    },



    renderSectionCards(sections) {
        const container = document.getElementById('sectionCards');
        if (!container) return;

        console.log('renderSectionCards - courseYearFilter:', this.state.courseYearFilter);
        console.log('renderSectionCards - total sections:', sections.length);

        if (!sections || sections.length === 0) {
            container.innerHTML = '<div class="text-center text-secondary">No sections found</div>';
            return;
        }

        // Log first section structure for debugging
        if (sections.length > 0) {
            console.log('Sample section structure:', sections[0]);
        }

        // Apply filters to section cards
        let filteredSections = sections;

        // Apply academic year filter
        if (this.state.academicYearFilter) {
            filteredSections = filteredSections.filter(section =>
                section.academic_year && String(section.academic_year) === String(this.state.academicYearFilter)
            );
        }

        // Apply course year filter
        if (this.state.courseYearFilter) {
            console.log('Applying course year filter:', this.state.courseYearFilter);
            filteredSections = filteredSections.filter(section => {
                const courseYearId = section.course_year;
                const matches = String(courseYearId) === String(this.state.courseYearFilter);
                console.log(`Section ${section.id}: course_year=${courseYearId}, matches=${matches}`);
                return matches;
            });
            console.log('After course year filter:', filteredSections.length);
        }

        // Apply search filter (by section name, program name, or course year name)
        if (this.state.search) {
            const searchLower = this.state.search.toLowerCase();
            filteredSections = filteredSections.filter(section => {
                const name = (section.name || '').toLowerCase();
                const programName = (section.course_year_program || section.program_name || '').toLowerCase();
                const courseYearName = (section.course_year_name || '').toLowerCase();
                return name.includes(searchLower) ||
                       programName.includes(searchLower) ||
                       courseYearName.includes(searchLower);
            });
        }

        if (filteredSections.length === 0) {
            container.innerHTML = '<div class="text-center text-secondary">No sections match the current filters</div>';
            return;
        }

        container.innerHTML = filteredSections.map(section => {
            const isActive = section.is_active !== false;
            const studentCount = section.student_count || 0;
            const capacity = section.capacity || 0;
            const available = capacity > 0 ? Math.max(capacity - studentCount, 0) : '-';
            const fillPercentage = capacity ? Math.min((studentCount / capacity) * 100, 100) : 0;

            return `
                <div class="section-card ${!isActive ? 'inactive' : ''}" onclick="Sections.navigateToStudents('${section.id}')">
                    <div class="section-card-header">
                        <h3 class="section-card-title">${Utils.escapeHtml(section.name || 'N/A')}</h3>
                        <span class="section-card-badge">${isActive ? 'Active' : 'Inactive'}</span>
                    </div>
                    <div class="section-card-info">
                        <div class="section-card-info-item">
                            <span class="section-card-info-label">Program:</span>
                            <span class="section-card-info-value">${Utils.escapeHtml(section.course_year_program || section.program_name || '-')}</span>
                        </div>
                        <div class="section-card-info-item">
                            <span class="section-card-info-label">Course Year:</span>
                            <span class="section-card-info-value">${Utils.escapeHtml(section.course_year_name || '-')}</span>
                        </div>
                        <div class="section-card-info-item">
                            <span class="section-card-info-label">Academic Year:</span>
                            <span class="section-card-info-value">${Utils.escapeHtml(section.academic_year_year || '-')}</span>
                        </div>
                    </div>
                    <div class="section-card-stats-row">
                        <div class="section-card-stat">
                            <div class="section-card-stat-number">${studentCount}</div>
                            <div class="section-card-stat-label">Enrolled</div>
                        </div>
                        <div class="section-card-stat">
                            <div class="section-card-stat-number">${capacity}</div>
                            <div class="section-card-stat-label">Capacity</div>
                        </div>
                        <div class="section-card-stat">
                            <div class="section-card-stat-number ${available === 0 ? 'text-danger' : ''}">${available}</div>
                            <div class="section-card-stat-label">Available</div>
                        </div>
                    </div>
                    ${fillPercentage > 0 ? `
                        <div style="margin-top: 0.5rem; background: rgba(255,255,255,0.3); border-radius: 4px; height: 6px; overflow: hidden;">
                            <div style="background: ${fillPercentage >= 100 ? '#ef4444' : '#22c55e'}; height: 100%; width: ${fillPercentage}%; transition: width 0.3s ease;"></div>
                        </div>
                    ` : ''}
                </div>
            `;
        }).join('');
    },



    navigateToStudents(sectionId) {
        window.location.href = `/academic/sections/${sectionId}/students/`;
    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No sections found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr class="clickable-row" data-section-id="${item.id}">

                <td>

                    <div>

                        <div class="font-weight-bold">${Utils.escapeHtml(item.course_year_program || item.program_name || '-')}</div>

                        <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(item.course_year_name || '-')}${item.academic_year_year ? ' &middot; ' + Utils.escapeHtml(item.academic_year_year) : ''}</div>

                    </div>

                </td>

                <td><span class="badge badge-primary">${Utils.escapeHtml(item.name || '-')}</span></td>

                <td>${item.capacity || '-'}</td>

                <td>${item.class_teacher_name ? Utils.escapeHtml(item.class_teacher_name) : '<span class="text-secondary">Not Assigned</span>'}</td>

                <td>${Utils.getStatusBadge(item.is_active ? 'active' : 'inactive')}</td>

                <td>

                    <button class="btn btn-sm btn-primary" onclick="Sections.openModal('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>

                    <button class="btn btn-sm btn-danger" onclick="Sections.handleDelete('${item.id}')" ${!Auth.hasAnyRole('super_admin', 'admin_staff') ? 'disabled' : ''}>

                        <i class="fas fa-trash"></i>

                    </button>

                </td>

            </tr>

        `).join('');



        // Clicking a section row opens the students list for that section.
        document.querySelectorAll('#table-body .clickable-row').forEach(row => {
            row.addEventListener('click', function(e) {
                if (e.target.closest('button')) return;
                const sectionId = this.getAttribute('data-section-id');
                window.location.href = `/academic/sections/${sectionId}/students/`;
            });
        });

    },



    async goTo(page) {

        this.state.page = page;

        await this.loadSectionCards();

        this.loadData();

    },



    async openModal(id = null) {

        if (!Auth.hasAnyRole('super_admin', 'admin_staff')) {
            Utils.showToast('You do not have permission to perform this action', 'danger');
            return;
        }



        this.clearErrors();

        const modal = document.getElementById('modal');

        const form = document.getElementById('modalForm');

        const title = document.getElementById('modal-title');



        if (id) {

            try {

                const data = await Api.get(`/academic/sections/${id}/`);

                this.state.editingId = id;

                title.textContent = 'Edit Section';



                document.getElementById('course_year').value = data.course_year || '';

                document.getElementById('name').value = data.name || '';

                document.getElementById('capacity').value = data.capacity || '';

                document.getElementById('class_teacher').value = data.class_teacher || '';

                document.getElementById('is_active').checked = data.is_active !== false;

                this.updateCapacityLimit();

            } catch (error) {

                Utils.showToast('Failed to load section details', 'danger');

                return;

            }

        } else {

            this.state.editingId = null;

            title.textContent = 'Add Section';

            form.reset();

            document.getElementById('is_active').checked = true;

            this.updateCapacityLimit();

        }



        modal.classList.add('active');

    },



    closeModal() {

        document.getElementById('modal').classList.remove('active');

        document.getElementById('modalForm').reset();

        this.state.editingId = null;

        this.state.capacityLimit = null;

        this.clearErrors();

    },



    async updateCapacityLimit() {

        /*
         * Year-1 (intake) sections cannot push the program's total section
         * capacity beyond the open admission cycle's total seats.
         * Mirrors the backend validation in SectionSerializer — used here to
         * cap the input and inform the user before submitting.
         */

        const input = document.getElementById('capacity');

        const hint = document.getElementById('capacityHint');

        this.state.capacityLimit = null;

        if (input) input.removeAttribute('max');

        if (hint) hint.textContent = '';



        const cyId = document.getElementById('course_year')?.value;

        if (!cyId) return;



        const courseYear = (this.state.courseYears || []).find(

            cy => String(cy.id) === String(cyId)

        );

        // Only Year-1 sections are bound by admission cycle seats
        if (!courseYear || courseYear.year_number !== 1) return;



        try {

            const [cyclesResp, sectionsResp] = await Promise.all([

                Api.get('/admissions/cycles/', { page_size: 200 }),

                Api.get('/academic/sections/', { course_year: cyId, page_size: 200 })

            ]);



            const cycles = cyclesResp.results || cyclesResp || [];

            const cycle = cycles

                .filter(c => String(c.program) === String(courseYear.program) &&

                             ['upcoming', 'active'].includes(c.status))

                .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))[0];

            if (!cycle) return; // No open cycle — unrestricted (backend skips too)



            const sections = sectionsResp.results || sectionsResp || [];

            const others = sections

                .filter(s => s.is_active !== false &&

                             String(s.id) !== String(this.state.editingId))

                .reduce((sum, s) => sum + (s.capacity || 0), 0);



            const maxAllowed = Math.max(1, cycle.total_seats - others);

            this.state.capacityLimit = {

                max: maxAllowed,

                seats: cycle.total_seats,

                others: others

            };



            if (input) input.max = maxAllowed;

            if (hint) {

                hint.textContent = `Max ${maxAllowed} — program has ${cycle.total_seats} total seats; ` +

                    `other Year-1 sections already use ${others}.`;

            }

        } catch (error) {

            // Fail open — the backend still enforces the limit on submit

            console.warn('Could not load seat limit for capacity field:', error);

        }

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

            course_year: document.getElementById('course_year').value || null,

            name: document.getElementById('name').value.trim().toUpperCase(),

            capacity: parseInt(document.getElementById('capacity').value) || null,

            class_teacher: document.getElementById('class_teacher').value || null,

            is_active: document.getElementById('is_active').checked

        };



        if (!formData.course_year) {

            this.showError('course_year', 'Course year is required');

            return;

        }

        if (!formData.name) {

            this.showError('name', 'Section name is required');

            return;

        }

        if (formData.name.length > 10) {

            this.showError('name', 'Section name must be 10 characters or less');

            return;

        }

        if (!formData.capacity || formData.capacity < 1) {

            this.showError('capacity', 'Valid capacity is required');

            return;

        }



        // Year-1 seat limit: Section A + Section B + ... cannot exceed the
        // program's admission cycle total seats
        if (this.state.capacityLimit && formData.capacity > this.state.capacityLimit.max) {

            const { max, seats, others } = this.state.capacityLimit;

            this.showError('capacity', `Capacity cannot exceed ${max} (${seats} total seats − ${others} already used by other Year-1 sections)`);

            return;

        }



        try {

            const btn = e.target.querySelector('button[type="submit"]');

            const btnText = btn.querySelector('.btn-text');

            btn.disabled = true;

            btnText.textContent = 'Saving...';



            if (this.state.editingId) {

                await Api.patch(`/academic/sections/${this.state.editingId}/`, formData);

                Utils.showToast('Section updated successfully', 'success');

            } else {

                await Api.post('/academic/sections/', formData);

                Utils.showToast('Section created successfully', 'success');

            }



            this.closeModal();

            this.loadData();

            this.loadSectionCards();

        } catch (error) {

            // Prefer the concrete field error (e.g. capacity over-limit) over a generic message
            const fieldMsg = error.data && !error.data.detail

                ? Object.values(error.data).flat().filter(Boolean)[0]

                : null;

            const errorMsg = error.data?.detail || fieldMsg || 'Failed to save section';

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
            // Get section info for the modal
            const sectionData = await Api.get(`/academic/sections/${id}/`);
            const sectionName = sectionData.name || 'this section';

            // Show dual-option delete modal
            const deleteType = await Utils.confirmDeleteType(sectionName, 'Section');

            if (!deleteType) return; // User cancelled

            let endpoint;
            let successMessage;
            let errorMessage;

            if (deleteType === 'temporary') {
                // Temporary delete (soft delete)
                endpoint = `/academic/sections/${id}/`;
                successMessage = 'Section temporarily deleted (deactivated).';
                errorMessage = 'Failed to delete section.';
            } else if (deleteType === 'permanent') {
                // Permanent delete (hard delete)
                if (!Auth.hasRole('super_admin')) {
                    Utils.showToast('Only Super Admin can permanently delete records', 'danger');
                    return;
                }
                endpoint = `/academic/sections/${id}/permanent-delete/`;
                successMessage = 'Section permanently deleted from database.';
                errorMessage = 'Failed to permanently delete section.';
            }

            await Api.delete(endpoint);
            Utils.showToast(successMessage, 'success');
            this.loadData();
            this.loadSectionCards();

        } catch (error) {
            let errorMsg = 'Failed to delete section. ';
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

