console.log('marks_verification.js loaded - v4');
const MarksVerification = {
    state: {
        allMarks: [],
        filteredMarks: [],
        selectedIds: new Set(),
        filters: {
            type: 'all',
            status: 'all',
            department: '',
            subject: '',
            examType: '',
            academicYear: ''
        },
        departments: [],
        subjects: [],
        examTypes: [],
        academicYears: [],
        scienceDepartmentId: null
    },

    init() {
        console.log('MarksVerification.init() called');
        if (!Auth.requireAuth()) return;

        // Check if user has permission - Super Admin, Admin Staff, Principal, and HOD
        const hasViewPermission = Auth.hasAnyRole('super_admin', 'admin_staff', 'principal', 'hod');
        const canVerify = Auth.hasAnyRole('super_admin', 'hod', 'admin_staff', 'principal'); // All can verify except maybe some roles
        const canApprove = Auth.hasAnyRole('super_admin', 'admin_staff', 'principal'); // HOD CANNOT approve

        if (!hasViewPermission) {
            document.querySelector('.page-header').innerHTML = '<h1>Access Denied</h1><p>You do not have permission to view this page.</p>';
            document.querySelector('.filter-bar').style.display = 'none';
            document.querySelector('.stats-cards').style.display = 'none';
            document.querySelector('.card').style.display = 'none';
            return;
        }

        // Store permissions in state
        this.state.canVerify = canVerify;
        this.state.canApprove = canApprove;

        // Hide verify button if user cannot verify
        if (!canVerify) {
            document.getElementById('verifySelectedBtn').style.display = 'none';
        }
        // Hide approve button if user cannot approve
        if (!canApprove) {
            document.getElementById('approveSelectedBtn').style.display = 'none';
        }

        this.bindEvents();
        this.loadFilterData();
        this.loadData().then(() => {
            // Set default filter to show marks that need verification
            this.initDefaultFilters();
        });
    },

    bindEvents() {
        // Type filter
        document.getElementById('typeFilter').addEventListener('change', (e) => {
            this.state.filters.type = e.target.value;
            this.applyFilters();
        });

        // Status filter
        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.state.filters.status = e.target.value;
            this.applyFilters();
        });

        // Department filter
        document.getElementById('departmentFilter').addEventListener('change', (e) => {
            this.state.filters.department = e.target.value;
            this.state.filters.subject = '';
            this.loadSubjects(e.target.value);
            this.applyFilters();
        });

        // Subject filter
        document.getElementById('subjectFilter').addEventListener('change', (e) => {
            this.state.filters.subject = e.target.value;
            this.applyFilters();
        });

        // Exam type filter
        document.getElementById('examTypeFilter').addEventListener('change', (e) => {
            this.state.filters.examType = e.target.value;
            this.applyFilters();
        });

        // Academic year filter
        document.getElementById('academicYearFilter').addEventListener('change', (e) => {
            this.state.filters.academicYear = e.target.value;
            this.applyFilters();
        });

        // Reset filters
        document.getElementById('resetFilters').addEventListener('click', () => this.resetFilters());

        // Select all checkbox
        document.getElementById('selectAll').addEventListener('change', (e) => {
            const checkboxes = document.querySelectorAll('.row-checkbox');
            checkboxes.forEach(cb => {
                if (cb.disabled === false) {
                    cb.checked = e.target.checked;
                    const id = cb.dataset.id;
                    if (e.target.checked) {
                        this.state.selectedIds.add(id);
                    } else {
                        this.state.selectedIds.delete(id);
                    }
                }
            });
            this.updateApproveButton();
        });

        // Verify selected button
        document.getElementById('verifySelectedBtn').addEventListener('click', () => this.verifySelected());

        // Approve selected button
        document.getElementById('approveSelectedBtn').addEventListener('click', () => this.approveSelected());
    },

    async loadFilterData() {
        console.log('loadFilterData called');
        try {
            // Load departments
            console.log('Loading departments...');
            const deptResponse = await Api.get('academic/departments/');
            console.log('Departments response:', deptResponse);
            this.state.departments = deptResponse.results || deptResponse || [];
            console.log('Departments loaded:', this.state.departments.length);

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
                this.state.filters.department = scienceDept.id;
            }

            const deptSelect = document.getElementById('departmentFilter');
            deptSelect.innerHTML = '<option value="">All Departments</option>';
            this.state.departments.forEach(dept => {
                const option = document.createElement('option');
                option.value = dept.id;
                option.textContent = dept.name;
                deptSelect.appendChild(option);
            });

            // Set Science as default
            if (scienceDept) {
                deptSelect.value = scienceDept.id;
                // Load subjects for Science department
                this.loadSubjects(scienceDept.id);
            }

            // Load exam types
            console.log('Loading exam types...');
            const examTypesResponse = await Api.get('examination/exam-types/');
            console.log('Exam types response:', examTypesResponse);
            this.state.examTypes = examTypesResponse.results || examTypesResponse || [];
            console.log('Exam types loaded:', this.state.examTypes.length);

            const examTypeSelect = document.getElementById('examTypeFilter');
            examTypeSelect.innerHTML = '<option value="">All Exam Types</option>';
            this.state.examTypes.forEach(type => {
                const option = document.createElement('option');
                option.value = type.id;
                option.textContent = `${type.code} - ${type.name}`;
                examTypeSelect.appendChild(option);
            });

            // Load academic years
            const ayResponse = await Api.get('academic/academic-years/');
            this.state.academicYears = ayResponse.results || ayResponse || [];

            const aySelect = document.getElementById('academicYearFilter');
            aySelect.innerHTML = '<option value="">All Academic Years</option>';
            this.state.academicYears.forEach(ay => {
                const option = document.createElement('option');
                option.value = ay.id;
                option.textContent = ay.year;
                aySelect.appendChild(option);
            });

            // Auto-select current academic year
            const currentAY = this.state.academicYears.find(ay => ay.is_current);
            if (currentAY) {
                aySelect.value = currentAY.id;
                this.state.filters.academicYear = currentAY.id;
            }

        } catch (error) {
            console.error('Failed to load filter data:', error);
        }
    },

    async loadSubjects(departmentId) {
        const subjectSelect = document.getElementById('subjectFilter');

        if (!departmentId) {
            subjectSelect.innerHTML = '<option value="">All Subjects</option><option value="" disabled>Select Department First</option>';
            return;
        }

        try {
            // Load programs for this department
            const programsResponse = await Api.get('academic/programs/', { department: departmentId });
            const programs = programsResponse.results || programsResponse || [];

            // Load course subjects for these programs
            const subjects = new Set();
            for (const program of programs) {
                const yearsResponse = await Api.get('academic/course-years/', { program: program.id });
                const years = yearsResponse.results || yearsResponse || [];

                for (const year of years) {
                    const subjectsResponse = await Api.get('academic/course-subjects/', { course_year: year.id });
                    const subjectList = subjectsResponse.results || subjectsResponse || [];

                    subjectList.forEach(cs => {
                        subjects.add(JSON.stringify({
                            id: cs.subject.id,
                            code: cs.subject.code,
                            name: cs.subject.name
                        }));
                    });
                }
            }

            subjectSelect.innerHTML = '<option value="">All Subjects</option>';
            Array.from(subjects).forEach(s => {
                const subject = JSON.parse(s);
                const option = document.createElement('option');
                option.value = subject.id;
                option.textContent = `${subject.code} - ${subject.name}`;
                subjectSelect.appendChild(option);
            });

            subjectSelect.disabled = false;
        } catch (error) {
            console.error('Failed to load subjects:', error);
            subjectSelect.innerHTML = '<option value="">All Subjects</option>';
        }
    },

    async loadData() {
        const tbody = document.getElementById('tableBody');
        tbody.innerHTML = '<tr><td colspan="11" class="text-center text-secondary">Loading...</td></tr>';

        try {
            const response = await Api.get('examination/marks-verification/');

            // Combine exam marks and assignment marks
            const examMarks = response.exam_marks || [];
            const assignmentMarks = response.assignment_marks || [];

            this.state.allMarks = [...examMarks, ...assignmentMarks];
            this.state.filteredMarks = this.state.allMarks;

            this.updateStats();
            this.renderTable();
            return Promise.resolve();
        } catch (error) {
            tbody.innerHTML = '<tr><td colspan="11" class="text-center text-danger">Failed to load marks</td></tr>';
            console.error('Failed to load marks:', error);
            return Promise.reject(error);
        }
    },

    updateStats() {
        const total = this.state.allMarks.length;
        const examCount = this.state.allMarks.filter(m => m.type === 'exam').length;
        const assignmentCount = this.state.allMarks.filter(m => m.type === 'assignment').length;
        const pendingVerification = this.state.allMarks.filter(m => {
            return m.type === 'exam' && m.status === 'entered';
        }).length;
        const pendingApproval = this.state.allMarks.filter(m => {
            if (m.type === 'exam') {
                // Only count verified marks as pending approval
                return m.status === 'verified';
            } else {
                return m.status === 'evaluated' && !m.is_approved;
            }
        }).length;

        document.getElementById('totalCount').textContent = total;
        document.getElementById('examCount').textContent = examCount;
        document.getElementById('assignmentCount').textContent = assignmentCount;
        document.getElementById('pendingCount').textContent = pendingVerification + pendingApproval;
    },

    applyFilters() {
        let filtered = this.state.allMarks;

        // Type filter
        if (this.state.filters.type !== 'all') {
            filtered = filtered.filter(m => m.type === this.state.filters.type);
        }

        // Status filter
        if (this.state.filters.status !== 'all') {
            filtered = filtered.filter(m => {
                if (this.state.filters.status === 'approved') {
                    return m.status === 'approved' || (m.type === 'assignment' && m.is_approved);
                }
                if (this.state.filters.status === 'verified') {
                    return m.status === 'verified';
                }
                return m.status === this.state.filters.status;
            });
        }

        // Department filter
        if (this.state.filters.department) {
            // This would need to be implemented based on your data structure
            // For now, we'll skip this as the API might not include department info
        }

        // Subject filter
        if (this.state.filters.subject) {
            filtered = filtered.filter(m => {
                // For exam marks, check subject_code
                // For assignment marks, we need to check the subject_id
                return m.subject_code === this.state.filters.subject || m.subject_name === this.state.filters.subject;
            });
        }

        // Academic year filter
        if (this.state.filters.academicYear) {
            // This would need to be implemented based on your data structure
        }

        this.state.filteredMarks = filtered;
        this.renderTable();
    },

    resetFilters() {
        document.getElementById('typeFilter').value = 'all';
        document.getElementById('statusFilter').value = 'all';
        document.getElementById('departmentFilter').value = '';
        document.getElementById('subjectFilter').innerHTML = '<option value="">All Subjects</option><option value="" disabled>Select Department First</option>';
        document.getElementById('examTypeFilter').value = '';
        document.getElementById('academicYearFilter').value = '';

        // Reset current academic year
        const currentAY = this.state.academicYears.find(ay => ay.is_current);
        if (currentAY) {
            document.getElementById('academicYearFilter').value = currentAY.id;
        }

        this.state.filters = {
            type: 'all',
            status: 'all',
            department: '',
            subject: '',
            examType: '',
            academicYear: currentAY ? currentAY.id : ''
        };
        this.state.selectedIds.clear();
        this.applyFilters();
    },

    // Initialize default filters to show marks that need verification
    initDefaultFilters() {
        // Set status filter to show entered marks that need verification
        document.getElementById('statusFilter').value = 'entered';
        this.state.filters.status = 'entered';
        this.applyFilters();
    },

    renderTable() {
        const tbody = document.getElementById('tableBody');

        if (this.state.filteredMarks.length === 0) {
            tbody.innerHTML = '<tr><td colspan="11" class="text-center text-secondary">No marks found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.filteredMarks.map(mark => {
            const isApproved = mark.status === 'approved' || (mark.type === 'assignment' && mark.is_approved);
            // Only allow approval of verified marks (not entered marks)
            const canApprove = !isApproved && mark.status === 'verified';
            const isSelected = this.state.selectedIds.has(String(mark.id));

            // Get department name (this would need to be added to the API response)
            const departmentName = mark.department_name || '-';

            return `
                <tr>
                    <td>
                        <input type="checkbox" class="row-checkbox"
                               data-id="${mark.id}"
                               data-type="${mark.type}"
                               ${canApprove ? '' : 'disabled'}
                               ${isSelected ? 'checked' : ''}>
                    </td>
                    <td>
                        ${mark.type === 'exam'
                            ? '<span class="badge badge-primary">Exam</span>'
                            : '<span class="badge badge-info">Assignment</span>'}
                    </td>
                    <td>${Utils.escapeHtml(mark.student_id)}</td>
                    <td>${Utils.escapeHtml(mark.student_name)}</td>
                    <td>${Utils.escapeHtml(departmentName)}</td>
                    <td>
                        <div><strong>${Utils.escapeHtml(mark.subject_code || '-')}</strong></div>
                        <div class="text-secondary" style="font-size: 12px;">${Utils.escapeHtml(mark.subject_name || '-')}</div>
                    </td>
                    <td>
                        ${mark.type === 'exam'
                            ? `<span class="badge badge-secondary">${Utils.escapeHtml(mark.exam_type || '-')}</span>`
                            : `<div>${Utils.escapeHtml(mark.assignment_title || '-')}</div>
                               <div class="text-secondary" style="font-size: 11px;">${mark.assignment_type || ''}</div>`
                        }
                    </td>
                    <td>
                        <strong>${mark.marks_obtained}</strong> / ${mark.max_marks}
                    </td>
                    <td>${this.getStatusBadge(mark)}</td>
                    <td>${Utils.escapeHtml(mark.entered_by || 'System')}</td>
                    <td>
                        ${mark.type === 'exam' && mark.status === 'entered' && this.state.canVerify ? `
                            <button class="btn btn-sm btn-info" onclick="MarksVerification.verifyOne('${mark.id}')">
                                <i class="fas fa-clipboard-check"></i> Verify
                            </button>
                        ` : ''}
                        ${canApprove && this.state.canApprove ? `
                            <button class="btn btn-sm btn-success" onclick="MarksVerification.approveOne('${mark.id}', '${mark.type}')">
                                <i class="fas fa-check"></i> Approve
                            </button>
                        ` : ''}
                        ${(this.state.canVerify || this.state.canApprove) && (mark.status === 'entered' || mark.status === 'verified') ? `
                            <button class="btn btn-sm btn-warning" onclick="MarksVerification.rejectEntry('${mark.id}', '${mark.type}')">
                                <i class="fas fa-times"></i> Reject
                            </button>
                        ` : ''}
                    </td>
                </tr>
            `;
        }).join('');

        // Add event listeners to checkboxes
        document.querySelectorAll('.row-checkbox').forEach(cb => {
            cb.addEventListener('change', (e) => {
                const id = e.target.dataset.id;
                if (e.target.checked) {
                    this.state.selectedIds.add(id);
                } else {
                    this.state.selectedIds.delete(id);
                    document.getElementById('selectAll').checked = false;
                }
                this.updateApproveButton();
            });
        });
    },

    getStatusBadge(mark) {
        if (mark.type === 'assignment' && mark.is_approved) {
            return '<span class="badge badge-success">Approved</span>';
        }
        const statusMap = {
            'entered': '<span class="badge badge-warning">Entered</span>',
            'verified': '<span class="badge badge-info">Verified</span>',
            'approved': '<span class="badge badge-success">Approved</span>',
            'rejected': '<span class="badge badge-danger">Rejected</span>',
            'evaluated': '<span class="badge badge-info">Evaluated</span>'
        };
        return statusMap[mark.status] || `<span class="badge badge-secondary">${mark.status}</span>`;
    },

    updateApproveButton() {
        const verifyBtn = document.getElementById('verifySelectedBtn');
        const approveBtn = document.getElementById('approveSelectedBtn');

        const pendingVerifications = this.state.filteredMarks.filter(m => {
            const id = String(m.id);
            if (!this.state.selectedIds.has(id)) return false;
            return m.type === 'exam' && m.status === 'entered';
        });

        const pendingApprovals = this.state.filteredMarks.filter(m => {
            const id = String(m.id);
            if (!this.state.selectedIds.has(id)) return false;
            const isApproved = m.status === 'approved' || (m.type === 'assignment' && m.is_approved);
            // Only allow approval of verified marks
            return !isApproved && m.status === 'verified';
        });

        if (verifyBtn) {
            verifyBtn.disabled = pendingVerifications.length === 0;
        }
        if (approveBtn) {
            approveBtn.disabled = pendingApprovals.length === 0;
        }
    },

    async verifyOne(id) {
        try {
            await Api.post('examination/marks-entries/verify/', {
                marks_entry_ids: [id]
            });
            Utils.showToast('Mark verified successfully', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to verify mark. ' + (error.data?.detail || ''), 'danger');
        }
    },

    async verifySelected() {
        const confirmed = await Utils.confirm(`Are you sure you want to verify ${this.state.selectedIds.size} mark(s)?`);
        if (!confirmed) return;

        const examIds = [];
        this.state.selectedIds.forEach(id => {
            const mark = this.state.allMarks.find(m => String(m.id) === id);
            if (mark && mark.type === 'exam' && mark.status === 'entered') {
                examIds.push(id);
            }
        });

        try {
            if (examIds.length > 0) {
                await Api.post('examination/marks-entries/verify/', {
                    marks_entry_ids: examIds
                });
                Utils.showToast(`${examIds.length} mark(s) verified successfully`, 'success');
                this.state.selectedIds.clear();
                this.loadData();
            } else {
                Utils.showToast('No marks to verify (only exam marks with "entered" status can be verified)', 'warning');
            }
        } catch (error) {
            Utils.showToast('Failed to verify marks. ' + (error.data?.detail || ''), 'danger');
        }
    },

    async approveOne(id, type) {
        try {
            // Check if the mark is verified before approving
            const mark = this.state.allMarks.find(m => String(m.id) === id);
            if (type === 'exam' && mark && mark.status !== 'verified') {
                Utils.showToast('Mark must be verified before approval', 'warning');
                return;
            }

            if (type === 'exam') {
                await Api.post('examination/marks-entries/approve/', {
                    marks_entry_ids: [id]
                });
            } else {
                // For assignment marks
                await Api.post(`/assignment/submissions/${id}/approve/`, {});
            }
            Utils.showToast('Mark approved successfully', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to approve mark. ' + (error.data?.detail || ''), 'danger');
        }
    },

    async approveSelected() {
        const confirmed = await Utils.confirm(`Are you sure you want to approve ${this.state.selectedIds.size} mark(s)?`);
        if (!confirmed) return;

        const examIds = [];
        const assignmentIds = [];

        this.state.selectedIds.forEach(id => {
            const mark = this.state.allMarks.find(m => String(m.id) === id);
            if (mark) {
                if (mark.type === 'exam') {
                    // Only approve verified exam marks
                    if (mark.status === 'verified') {
                        examIds.push(id);
                    }
                } else {
                    assignmentIds.push(id);
                }
            }
        });

        try {
            // Approve exam marks
            if (examIds.length > 0) {
                await Api.post('examination/marks-entries/approve/', {
                    marks_entry_ids: examIds
                });
            }

            // Approve assignment marks
            for (const id of assignmentIds) {
                await Api.post(`/assignment/submissions/${id}/approve/`, {});
            }

            Utils.showToast(`${this.state.selectedIds.size} mark(s) approved successfully`, 'success');
            this.state.selectedIds.clear();
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to approve marks. ' + (error.data?.detail || ''), 'danger');
        }
    },

    async rejectEntry(id, type) {
        const reason = prompt('Enter rejection reason (optional):');
        if (reason === null) return; // User cancelled

        try {
            if (type === 'exam') {
                await Api.post('examination/marks-entries/reject/', {
                    marks_entry_ids: [id],
                    remarks: reason
                });
            } else {
                // For assignment marks
                await Api.post(`/assignment/submissions/${id}/reject/`, {
                    rejection_reason: reason
                });
            }
            Utils.showToast('Mark rejected successfully', 'success');
            this.loadData();
        } catch (error) {
            Utils.showToast('Failed to reject mark. ' + (error.data?.detail || ''), 'danger');
        }
    }
};
