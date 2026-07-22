const StudyMaterialsView = {
    state: {
        materials: [],
        academicYears: [],
        subjects: [],
        filters: {
            academicYear: '',
            subject: '',
            section: '',
            materialType: ''
        }
    },

    async init() {
        if (!Auth.requireAuth()) return;

        // Students and faculty can access this page
        this.bindEvents();
        await this.loadAcademicYears();
        await this.loadStudentSubjects();
        await this.loadMaterials();
    },

    bindEvents() {
        const resetFilters = document.getElementById('resetFilters');
        if (resetFilters) {
            resetFilters.addEventListener('click', () => this.resetFilters());
        }

        // Filter change handlers
        const academicYearFilter = document.getElementById('academicYearFilter');
        if (academicYearFilter) {
            academicYearFilter.addEventListener('change', (e) => {
                this.state.filters.academicYear = e.target.value;
                this.loadMaterials();
            });
        }

        const subjectFilter = document.getElementById('subjectFilter');
        if (subjectFilter) {
            subjectFilter.addEventListener('change', (e) => {
                this.state.filters.subject = e.target.value;
                this.loadMaterials();
            });
        }

        const sectionFilter = document.getElementById('sectionFilter');
        if (sectionFilter) {
            sectionFilter.addEventListener('change', (e) => {
                this.state.filters.section = e.target.value;
                this.loadMaterials();
            });
        }

        const materialTypeFilter = document.getElementById('materialTypeFilter');
        if (materialTypeFilter) {
            materialTypeFilter.addEventListener('change', (e) => {
                this.state.filters.materialType = e.target.value;
                this.loadMaterials();
            });
        }
    },

    async loadAcademicYears() {
        try {
            const response = await Api.get('/academic/academic-years/');
            this.state.academicYears = response.results || response;

            const select = document.getElementById('academicYearFilter');
            if (!select) return;

            select.innerHTML = '<option value="">Select Academic Year</option>';
            this.state.academicYears.forEach(year => {
                const option = document.createElement('option');
                option.value = year.id;
                option.textContent = Utils.escapeHtml(year.year || year.name || `${year.start_year}-${year.end_year}`);
                select.appendChild(option);
            });

            const currentYear = this.state.academicYears.find(y => y.is_current);
            if (currentYear) {
                select.value = currentYear.id;
                this.state.filters.academicYear = currentYear.id;
            }
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },

    async loadStudentSubjects() {
        try {
            const user = Api.getUser();
            const currentYear = this.state.filters.academicYear;
            if (!currentYear) return;

            let response;
            if (user.role === 'student') {
                // Load subjects based on student's enrollment
                response = await Api.get('/student/my-subjects/', {
                    academic_year_id: currentYear
                });
            } else {
                // For faculty or other roles, load all subjects
                response = await Api.get('/academic/course-subjects/', {
                    academic_year_id: currentYear,
                    is_active: true
                });
            }

            this.state.subjects = response.results || response;

            // Populate subject filter
            const subjectFilter = document.getElementById('subjectFilter');
            if (subjectFilter) {
                subjectFilter.innerHTML = '<option value="">All Subjects</option>';
                const seenSubjects = new Set();
                this.state.subjects.forEach(subject => {
                    const subjectId = subject.id || subject.course_subject;
                    const subjectName = subject.name || subject.subject_name || subject.course_subject_name || 'Unknown';
                    const subjectCode = subject.code || subject.subject_code || subject.course_subject_code || '';

                    if (!seenSubjects.has(subjectId)) {
                        seenSubjects.add(subjectId);
                        const option = document.createElement('option');
                        option.value = subjectId;
                        option.textContent = Utils.escapeHtml(`${subjectCode} - ${subjectName}`);
                        subjectFilter.appendChild(option);
                    }
                });
            }
        } catch (error) {
            console.error('Failed to load subjects:', error);
        }

        // Load sections after loading subjects
        await this.loadSections();
    },

    async loadSections() {
        const sectionFilter = document.getElementById('sectionFilter');

        console.log('loadSections called - sectionFilter:', sectionFilter);

        if (!sectionFilter) {
            console.log('sectionFilter is null, returning');
            return;
        }

        try {
            // Load all sections from the current academic year
            const currentYear = this.state.filters.academicYear;
            console.log('currentYear:', currentYear);
            if (!currentYear) {
                console.log('No current year, returning');
                return;
            }

            const response = await Api.get('/academic/sections/', {
                academic_year_id: currentYear,
                is_active: true
            });

            console.log('Sections API response:', response);
            const allSections = response.results || response;
            console.log('allSections:', allSections);

            // Deduplicate sections by ID
            const seenSections = new Set();
            const uniqueSections = allSections.filter(section => {
                if (seenSections.has(section.id)) return false;
                seenSections.add(section.id);
                return true;
            });

            console.log('uniqueSections:', uniqueSections);

            // Populate section filter
            sectionFilter.innerHTML = '<option value="">All Sections</option>';
            uniqueSections.forEach(section => {
                const option = document.createElement('option');
                option.value = section.id;
                option.textContent = Utils.escapeHtml(section.name || 'Unknown');
                sectionFilter.appendChild(option);
            });
            console.log('Populated sectionFilter with', uniqueSections.length, 'options');
        } catch (error) {
            console.error('Failed to load sections:', error);
        }
    },

    async loadMaterials() {
        const tbody = document.getElementById('materialsTableBody');
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading...</td></tr>';

        try {
            const params = {};
            if (this.state.filters.academicYear) {
                params.academic_year_id = this.state.filters.academicYear;
            }
            if (this.state.filters.subject) {
                params.course_subject = this.state.filters.subject;
            }
            if (this.state.filters.section && this.state.filters.section !== '') {
                params.section = this.state.filters.section;
            }
            if (this.state.filters.materialType && this.state.filters.materialType !== '') {
                params.material_type = this.state.filters.materialType;
            }

            console.log('Loading materials with params:', params);
            const response = await Api.get('/academic/study-materials/view/', params);
            this.state.materials = response.results || response;
            this.renderMaterials();
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load materials</td></tr>';
            console.error('Failed to load materials:', error);
        }
    },

    renderMaterials() {
        const tbody = document.getElementById('materialsTableBody');

        if (!this.state.materials || this.state.materials.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No study materials found</td></tr>';
            return;
        }

        const typeLabels = {
            'lecture_notes': 'Lecture Notes',
            'reference': 'Reference',
            'assignment': 'Assignment',
            'question_paper': 'Question Paper',
            'other': 'Other'
        };

        const typeColors = {
            'lecture_notes': 'primary',
            'reference': 'info',
            'assignment': 'warning',
            'question_paper': 'danger',
            'other': 'secondary'
        };

        tbody.innerHTML = this.state.materials.map(material => {
            const fileSize = material.file_size
                ? (material.file_size < 1024
                    ? `${Math.round(material.file_size)} KB`
                    : `${(material.file_size / 1024).toFixed(1)} MB`)
                : '-';

            return `
                <tr>
                    <td>
                        <div style="font-weight: 500;">${Utils.escapeHtml(material.title)}</div>
                        ${material.description ? `<div style="font-size: 12px; color: var(--text-secondary);">${Utils.escapeHtml(material.description.substring(0, 100))}${material.description.length > 100 ? '...' : ''}</div>` : ''}
                    </td>
                    <td><span class="badge badge-${typeColors[material.material_type] || 'secondary'}">${typeLabels[material.material_type] || material.material_type}</span></td>
                    <td>${Utils.escapeHtml(material.course_subject_code || material.course_subject_name || '-')}</td>
                    <td>${Utils.escapeHtml(material.faculty_name || '-')}</td>
                    <td>${Utils.formatDate(material.uploaded_at)}</td>
                    <td>${fileSize}</td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="downloadMaterial('${material.file}', '${Utils.escapeHtml(material.file_name || material.title)}')" title="Download">
                            <i class="fas fa-download"></i>
                            Download
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    resetFilters() {
        this.state.filters = {
            academicYear: '',
            subject: '',
            section: '',
            materialType: ''
        };

        document.getElementById('academicYearFilter').value = '';
        document.getElementById('subjectFilter').value = '';
        document.getElementById('sectionFilter').value = '';
        document.getElementById('materialTypeFilter').value = '';

        // Reset to current academic year
        const currentYear = this.state.academicYears.find(y => y.is_current);
        if (currentYear) {
            document.getElementById('academicYearFilter').value = currentYear.id;
            this.state.filters.academicYear = currentYear.id;
        }

        this.loadMaterials();
    }
};

// Prevent double initialization
let studyMaterialsViewInitialized = false;

// Initialize when DOM is ready
if (typeof document.addEventListener !== 'undefined') {
    document.addEventListener('DOMContentLoaded', () => {
        if (studyMaterialsViewInitialized) return;
        // Wait for Auth to be available
        const initWhenReady = setInterval(() => {
            if (typeof Auth !== 'undefined' && typeof Api !== 'undefined' && typeof Utils !== 'undefined') {
                clearInterval(initWhenReady);
                // Check if we're on the study materials view page
                if (document.getElementById('materialsTableBody') && !studyMaterialsViewInitialized) {
                    studyMaterialsViewInitialized = true;
                    StudyMaterialsView.init();
                }
            }
        }, 100);
    });
}

// Fallback: Initialize immediately if DOM is already loaded and dependencies are ready
if (document.readyState === 'complete' || document.readyState === 'interactive') {
    const checkAndInit = () => {
        if (studyMaterialsViewInitialized) return;
        if (document.getElementById('materialsTableBody') &&
            typeof Auth !== 'undefined' &&
            typeof Api !== 'undefined' &&
            typeof Utils !== 'undefined') {
            studyMaterialsViewInitialized = true;
            StudyMaterialsView.init();
        } else {
            setTimeout(checkAndInit, 100);
        }
    };
    checkAndInit();
}
