const StudyMaterials = {
    state: {
        materials: [],
        academicYears: [],
        subjects: [],
        sections: [],
        filters: {
            academicYear: '',
            subject: '',
            section: '',
            materialType: ''
        }
    },
    loadSectionsCallCount: 0, // Track how many times loadSections is called

    async init() {
        if (!Auth.requireAuth()) return;

        // Faculty and admins (super_admin, platform_admin, admin_staff,
        // principal) can manage study materials
        if (!Auth.hasAnyRole('faculty', 'super_admin', 'platform_admin', 'admin_staff', 'principal')) {
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        await this.loadAcademicYears();
        await this.loadAllocatedSubjects();
        await this.loadMaterials();
    },

    bindEvents() {
        const uploadBtn = document.getElementById('uploadMaterialBtn');
        if (uploadBtn) {
            uploadBtn.addEventListener('click', () => this.openUploadModal());
        }

        const uploadForm = document.getElementById('uploadForm');
        if (uploadForm) {
            uploadForm.addEventListener('submit', (e) => this.handleUpload(e));
        }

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

            const selects = [
                document.getElementById('academicYearFilter'),
                document.querySelector('#uploadForm select[name="academic_year"]')
            ];

            selects.forEach(select => {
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
            });
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },

    async loadAllocatedSubjects() {
        try {
            const currentYear = this.state.filters.academicYear;
            if (!currentYear) return;

            const isAdmin = Auth.hasAnyRole('super_admin', 'platform_admin', 'admin_staff', 'principal');

            let items;
            if (isAdmin) {
                // Admins can attach materials to any course subject
                const response = await Api.get('/academic/course-subjects/', {
                    academic_year: currentYear,
                    page_size: 500
                });
                items = (response.results || response).map(cs => ({
                    course_subject: cs.id,
                    course_subject_name: cs.subject_name,
                    course_subject_code: cs.subject_code
                }));
            } else {
                // Faculty see the subjects allocated to them
                const response = await Api.get('/academic/faculty-subject-allocations/', {
                    faculty: Api.getUser().id,
                    academic_year_id: currentYear,
                    is_active: true
                });
                items = response.results || response;
                // Fallback: if the faculty has no allocations, show all course subjects for the year
                if (!items || items.length === 0) {
                    const csResp = await Api.get('/academic/course-subjects/', {
                        academic_year: currentYear,
                        page_size: 500
                    });
                    items = (csResp.results || csResp).map(cs => ({
                        course_subject: cs.id,
                        course_subject_name: cs.subject_name,
                        course_subject_code: cs.subject_code
                    }));
                }
            }

            this.state.subjects = items;

            // Populate subject filter and form dropdown
            const subjectFilter = document.getElementById('subjectFilter');
            const subjectSelect = document.querySelector('#uploadForm select[name="course_subject"]');

            if (subjectFilter) {
                subjectFilter.innerHTML = '<option value="">All Subjects</option>';
            }
            if (subjectSelect) {
                subjectSelect.innerHTML = '<option value="">Select Subject</option>';
            }

            const seenSubjects = new Set();
            this.state.subjects.forEach(allocation => {
                const subjectId = allocation.course_subject;
                const subjectName = allocation.course_subject_name || allocation.subject_name || 'Unknown';
                const subjectCode = allocation.course_subject_code || allocation.subject_code || '';

                if (!seenSubjects.has(subjectId)) {
                    seenSubjects.add(subjectId);

                    if (subjectFilter) {
                        const option = document.createElement('option');
                        option.value = subjectId;
                        option.textContent = Utils.escapeHtml(`${subjectCode} - ${subjectName}`);
                        subjectFilter.appendChild(option);
                    }

                    if (subjectSelect) {
                        const formOption = document.createElement('option');
                        formOption.value = subjectId;
                        formOption.textContent = Utils.escapeHtml(`${subjectCode} - ${subjectName}`);
                        subjectSelect.appendChild(formOption);
                    }
                }
            });

            // Load sections for the form
            await this.loadSections();
        } catch (error) {
            console.error('Failed to load allocated subjects:', error);
        }
    },

    async loadSections() {
        this.loadSectionsCallCount++;
        const sectionSelect = document.querySelector('#uploadForm select[name="section"]');
        const sectionFilter = document.getElementById('sectionFilter');
        console.log('loadSections called (count:', this.loadSectionsCallCount, ') - sectionSelect:', sectionSelect, 'sectionFilter:', sectionFilter);

        if (!sectionSelect && !sectionFilter) {
            console.log('Both sectionSelect and sectionFilter are null, returning');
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
                if (seenSections.has(section.id)) {
                    console.log('Duplicate section ID:', section.id, 'name:', section.name);
                    return false;
                }
                seenSections.add(section.id);
                return true;
            });

            console.log('uniqueSections:', uniqueSections);

            // Populate section filter
            if (sectionFilter) {
                sectionFilter.innerHTML = '<option value="">All Sections</option>';
                uniqueSections.forEach(section => {
                    const option = document.createElement('option');
                    option.value = section.id;
                    option.textContent = Utils.escapeHtml(section.name || 'Unknown');
                    sectionFilter.appendChild(option);
                });
                console.log('Populated sectionFilter with', uniqueSections.length, 'options');
            }

            // Populate form section select
            if (sectionSelect) {
                sectionSelect.innerHTML = '<option value="">All Sections</option>';
                uniqueSections.forEach(section => {
                    const option = document.createElement('option');
                    option.value = section.id;
                    option.textContent = Utils.escapeHtml(section.name || 'Unknown');
                    sectionSelect.appendChild(option);
                });
                console.log('Populated sectionSelect with', uniqueSections.length, 'options');
            }
        } catch (error) {
            console.error('Failed to load sections:', error);
        }
    },

    async loadMaterials() {
        const tbody = document.getElementById('materialsTableBody');
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading...</td></tr>';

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
            const response = await Api.get('/academic/study-materials/', params);
            this.state.materials = response.results || response;
            this.renderMaterials();
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load materials</td></tr>';
            console.error('Failed to load materials:', error);
        }
    },

    renderMaterials() {
        const tbody = document.getElementById('materialsTableBody');

        if (!this.state.materials || this.state.materials.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No study materials found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.materials.map(material => {
            const fileSize = material.file_size
                ? (material.file_size < 1024
                    ? `${Math.round(material.file_size)} KB`
                    : `${(material.file_size / 1024).toFixed(1)} MB`)
                : '-';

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

            return `
                <tr>
                    <td>
                        <div style="font-weight: 500;">${Utils.escapeHtml(material.title)}</div>
                        ${material.description ? `<div style="font-size: 12px; color: var(--text-secondary);">${Utils.escapeHtml(material.description.substring(0, 100))}${material.description.length > 100 ? '...' : ''}</div>` : ''}
                    </td>
                    <td><span class="badge badge-${typeColors[material.material_type] || 'secondary'}">${typeLabels[material.material_type] || material.material_type}</span></td>
                    <td>${Utils.escapeHtml(material.course_subject_code || material.course_subject_name || '-')}</td>
                    <td>${Utils.escapeHtml(material.section_name || '-')}</td>
                    <td>${Utils.escapeHtml(material.academic_year_year || '-')}</td>
                    <td>${Utils.formatDate(material.uploaded_at)}</td>
                    <td>${fileSize}</td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="StudyMaterials.downloadMaterial(${material.id})" title="Download">
                            <i class="fas fa-download"></i>
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="StudyMaterials.deleteMaterial(${material.id})" title="Delete">
                            <i class="fas fa-trash"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    openUploadModal() {
        const modal = document.getElementById('uploadModal');
        if (modal) {
            modal.classList.add('active');
        }
    },

    closeUploadModal() {
        const modal = document.getElementById('uploadModal');
        if (modal) {
            modal.classList.remove('active');
        }
    },

    async handleUpload(e) {
        e.preventDefault();
        const btn = document.getElementById('submitUpload');
        const originalText = btn.textContent;
        btn.textContent = 'Uploading...';
        btn.disabled = true;

        try {
            const form = e.target;
            const formData = new FormData();

            formData.append('title', form.title.value);
            formData.append('description', form.description.value);
            formData.append('material_type', form.material_type.value);
            formData.append('course_subject', form.course_subject.value);
            if (form.section.value) {
                formData.append('section', form.section.value);
            }
            formData.append('academic_year', form.academic_year.value);
            formData.append('file', form.file.files[0]);

            await Api.post('/academic/study-materials/', formData);
            Utils.showToast('Study material uploaded successfully', 'success');
            this.closeUploadModal();
            form.reset();
            this.loadMaterials();
        } catch (error) {
            Utils.showToast(error.data?.detail || 'Failed to upload material', 'danger');
        } finally {
            btn.textContent = originalText;
            btn.disabled = false;
        }
    },

     async downloadMaterial(id) {
        try {
            const material = this.state.materials.find(m => m.id === id);
            if (!material || !material.file) {
                Utils.showToast('File not found', 'danger');
                return;
            }

            const response = await Api.request(`/academic/study-materials/${id}/download/`, {
                responseType: 'blob',
            });
            const blob = response;

            const disposition = response.headers?.get('Content-Disposition') || '';
            const match = disposition.match(/filename="?([^"]+)"?/);
            const filename = match ? match[1] : (material.file_name || material.title || 'download');

            const url = URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = url;
            link.download = filename;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            // Revoke after a short delay to allow the browser to start the download
            setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (error) {
            const msg = error?.data?.detail || error?.message || 'Failed to download file';
            Utils.showToast(msg, 'danger');
        }
    },

    async deleteMaterial(id) {
        if (!confirm('Are you sure you want to delete this study material?')) {
            return;
        }

        try {
            await Api.delete(`/academic/study-materials/${id}/`);
            Utils.showToast('Study material deleted successfully', 'success');
            this.loadMaterials();
        } catch (error) {
            Utils.showToast(error.data?.detail || 'Failed to delete material', 'danger');
        }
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
let studyMaterialsInitialized = false;

// Initialize when DOM is ready
if (typeof document.addEventListener !== 'undefined') {
    document.addEventListener('DOMContentLoaded', () => {
        if (studyMaterialsInitialized) return;
        studyMaterialsInitialized = true;
        // Check if we're on the study materials page
        if (document.getElementById('materialsTableBody')) {
            StudyMaterials.init();
        }
    });
}

// Fallback: Initialize immediately if DOM is already loaded
if (document.readyState === 'complete' || document.readyState === 'interactive') {
    if (!studyMaterialsInitialized && document.getElementById('materialsTableBody') && typeof StudyMaterials !== 'undefined') {
        studyMaterialsInitialized = true;
        StudyMaterials.init();
    }
}
