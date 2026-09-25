const FeeAssignment = {

    state: {

        academicYears: [],

        departments: [],

        programs: [],

        semesters: [],

        students: [],

        feeStructures: [],

        selectedAcademicYear: null,

        selectedDepartment: null,

        selectedProgram: null,

        selectedSemester: null,

        allStudents: [],

        searchQuery: '',

        scienceDepartmentId: null,

        languageFilter: '',

        breakdownAssignments: [],

        breakdownStudent: null,

        breakdownYear: 1

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        if (!['super_admin', 'admin_staff', 'accountant'].includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        this.bindEvents();

        this.loadInitialFilters();

        // Auto-load recently enrolled students without fees

        this.loadRecentlyEnrolledStudents();

    },



    bindEvents() {

        // Filter events

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {

            this.state.selectedAcademicYear = e.target.value || null;

            this.state.selectedDepartment = null;

            this.state.selectedProgram = null;

            this.state.selectedSemester = null;

            this.resetFilters();

        });



        document.getElementById('departmentFilter').addEventListener('change', (e) => {

            this.state.selectedDepartment = e.target.value || null;

            this.state.selectedProgram = null;

            this.state.selectedSemester = null;

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';



            if (e.target.value) {

                this.loadPrograms(e.target.value);

            } else {

                document.getElementById('programFilter').disabled = true;

                document.getElementById('yearFilter').disabled = true;

            }

            this.hideStudentsCard();

        });



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.selectedProgram = e.target.value || null;

            this.state.selectedSemester = null;

            document.getElementById('yearFilter').value = '';



            if (e.target.value) {

                this.loadSemesters(e.target.value);

            } else {

                document.getElementById('yearFilter').disabled = true;

                document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

            }

            this.hideStudentsCard();

        });



        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.selectedSemester = e.target.value || null;

        });



        document.getElementById('languageFilter').addEventListener('change', (e) => {

            this.state.languageFilter = e.target.value;

        });



        document.getElementById('loadStudentsBtn').addEventListener('click', () => this.loadStudents());



        // Search functionality

        const searchInput = document.getElementById('studentSearchInput');

        if (searchInput) {

            let searchTimeout;

            searchInput.addEventListener('input', (e) => {

                this.state.searchQuery = e.target.value.trim();

                // Clear previous timeout

                clearTimeout(searchTimeout);

                // Debounce search - wait 500ms after user stops typing

                searchTimeout = setTimeout(() => {

                    if (this.state.selectedSemester) {

                        this.loadStudents();

                    } else if (this.state.searchQuery.length >= 2) {

                        Utils.showToast('Please select academic year, department, program, and year first', 'warning');

                    }

                }, 500);

            });

        }

        document.getElementById('bulkAssignBtn').addEventListener('click', () => this.openBulkAssignmentModal());



        // Assignment Modal

        document.getElementById('assignmentModalClose').addEventListener('click', () => this.closeAssignmentModal());

        document.getElementById('assignmentCancelBtn').addEventListener('click', () => this.closeAssignmentModal());

        document.getElementById('assignmentModal').addEventListener('click', (e) => {

            if (e.target.id === 'assignmentModal') this.closeAssignmentModal();

        });

        document.getElementById('assignmentSubmitBtn').addEventListener('click', () => this.saveAssignment());



        // Assignment form events

        document.getElementById('assignmentStructure').addEventListener('change', (e) => {
            const selectedValue = e.target.value;

            if (selectedValue === 'all') {
                // Show all fee components form
                this.renderAllFeeComponents();
                document.getElementById('singleFeeForm').style.display = 'none';
                document.getElementById('allFeeForm').style.display = 'block';
            } else {
                // Show single fee form
                const selectedOption = e.target.options[e.target.selectedIndex];
                const amount = parseFloat(selectedOption.dataset.amount) || 0;

                document.getElementById('singleFeeForm').style.display = 'grid';
                document.getElementById('allFeeForm').style.display = 'none';

                if (amount > 0 || e.target.value) {
                    document.getElementById('assignmentOriginalAmount').value = amount;
                    // Update concession to 0 when structure changes
                    document.getElementById('assignmentConcession').value = 0;
                    // Concession can never exceed the fee amount
                    document.getElementById('assignmentConcession').max = amount;
                    this.updateFinalAmount();
                } else {
                    document.getElementById('assignmentOriginalAmount').value = '';
                    document.getElementById('assignmentFinalAmount').value = '';
                    document.getElementById('assignmentConcession').value = 0;
                    document.getElementById('assignmentConcession').removeAttribute('max');
                    // Clear displays
                    const displayOriginal = document.getElementById('assignmentOriginalAmountDisplay');
                    const displayFinal = document.getElementById('assignmentFinalAmountDisplay');
                    if (displayOriginal) displayOriginal.textContent = '₹0';
                    if (displayFinal) displayFinal.textContent = '₹0';
                }
            }
        });

        document.getElementById('assignmentConcession').addEventListener('input', () => this.updateFinalAmount());

        // Re-fetch fee structures when student changes in the modal
        document.getElementById('assignmentStudent').addEventListener('change', (e) => this.reloadFeeStructuresForStudent(e.target.value));

        // Bulk Assignment Modal
        document.getElementById('bulkAssignmentModalClose').addEventListener('click', () => this.closeBulkAssignmentModal());
        document.getElementById('bulkAssignmentCancelBtn').addEventListener('click', () => this.closeBulkAssignmentModal());
        document.getElementById('bulkAssignmentSubmitBtn').addEventListener('click', () => this.executeBulkAssignment());
        document.getElementById('bulkAssignmentModal').addEventListener('click', (e) => {
            if (e.target.id === 'bulkAssignmentModal') this.closeBulkAssignmentModal();
        });



        // Breakdown Modal

        document.getElementById('breakdownModalClose').addEventListener('click', () => this.closeBreakdownModal());

        document.getElementById('breakdownCloseBtn').addEventListener('click', () => this.closeBreakdownModal());

        document.getElementById('breakdownModal').addEventListener('click', (e) => {

            if (e.target.id === 'breakdownModal') this.closeBreakdownModal();

        });

    },



    async loadRecentlyEnrolledStudents() {

        try {

            const response = await Api.get('/fees/fee-assignments/student-assignments/', { recently_enrolled: 'true' });

            this.state.recentlyEnrolledStudents = response;

            this.state.autoLoadedRecentlyEnrolled = true;

            

            // Show the students

            document.getElementById('studentsCard').style.display = 'block';

            document.getElementById('noStudents').style.display = 'none';

            document.getElementById('noStudentsData').style.display = 'none';

            document.getElementById('bulkAssignBtn').style.display = 'none';

            

            // Render with recently enrolled students

            const tbody = document.getElementById('studentsTableBody');

            if (response.length === 0) {

                tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No recently enrolled students found without fees</td></tr>';

                return;

            }

            tbody.innerHTML = this.sortByStatus(response).map(student => {

                const totalAssigned = student.total_assigned || 0;

                const totalPaid = student.total_paid || 0;

                const balance = totalAssigned - totalPaid;

                const status = this.getFeeStatus(student);

                return `

                    <tr>

                        <td>${Utils.escapeHtml(student.roll_number || student.student_id || '-')}</td>

                        <td>${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')} <span class="badge badge-info" style="margin-left: 5px;">Recently Enrolled</span></td>

                        <td>${Utils.formatCurrency(totalAssigned)}</td>

                        <td>${Utils.formatCurrency(totalPaid)}</td>

                        <td class="${balance > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(balance)}</strong></td>

                        <td>${this.getStatusBadge(status)}</td>

                        <td>

                            <button class="btn btn-sm btn-secondary" onclick="FeeAssignment.openAssignmentModal('${student.id}')">

                                <i class="fas fa-plus"></i>

                            </button>

                            <button class="btn btn-sm btn-primary" onclick="FeeAssignment.viewBreakdown('${student.id}')">

                                <i class="fas fa-list"></i>

                            </button>

                        </td>

                    </tr>

                `;

            }).join('');

        } catch (error) {

            console.error('Failed to load recently enrolled students:', error);

        }

    },



    resetFilters() {

        document.getElementById('departmentFilter').value = '';

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

        document.getElementById('programFilter').disabled = true;

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

        document.getElementById('yearFilter').disabled = true;

        document.getElementById('languageFilter').value = '';

        this.state.languageFilter = '';

        this.hideStudentsCard();

    },



    hideStudentsCard() {

        // Clear auto-loaded recently enrolled students when filters are changed

        if (this.state.autoLoadedRecentlyEnrolled) {

            this.state.autoLoadedRecentlyEnrolled = false;

            this.state.recentlyEnrolledStudents = [];

        }

        document.getElementById('studentsCard').style.display = 'none';

        document.getElementById('bulkAssignBtn').style.display = 'none';

        document.getElementById('noStudents').style.display = 'flex';

        document.getElementById('noStudentsData').style.display = 'none';

    },



    async loadInitialFilters() {

        try {

            // Academic Years

            const ayResponse = await Api.get('/academic/academic-years/');

            this.state.academicYears = ayResponse.results || ayResponse;

            const aySelect = document.getElementById('academicYearFilter');

            aySelect.innerHTML = '<option value="">Academic Year</option>';

            this.state.academicYears.forEach(ay => {

                const option = document.createElement('option');

                option.value = ay.id;

                option.textContent = Utils.escapeHtml(ay.year);

                if (ay.is_current) option.selected = true;

                aySelect.appendChild(option);

            });

            if (this.state.academicYears.find(ay => ay.is_current)) {

                this.state.selectedAcademicYear = this.state.academicYears.find(ay => ay.is_current).id;

            }



            // Departments

            const deptResponse = await Api.get('/academic/departments/');

            this.state.departments = deptResponse.results || deptResponse;

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
                this.state.selectedDepartment = scienceDept.id;
            }

            const deptSelect = document.getElementById('departmentFilter');

            deptSelect.innerHTML = '<option value="">Department</option>';

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                deptSelect.appendChild(option);

            
            // Set Science as default
            if (scienceDept) {
                deptSelect.value = scienceDept.id;
                // Load programs for Science department
                this.loadPrograms(scienceDept.id);
            }

            });



            // Show success message if filters loaded but are empty

            if (this.state.academicYears.length === 0) {

                Utils.showToast('No academic years found. Please create academic years first.', 'warning');

            }

            if (this.state.departments.length === 0) {

                Utils.showToast('No departments found. Please create departments first.', 'warning');

            }



            document.getElementById('noStudents').style.display = 'flex';

        } catch (error) {

            console.error('Failed to load filters:', error);

            Utils.showToast('Failed to load filters: ' + (error.message || 'Unknown error'), 'danger');

        }

    },



    async loadPrograms(departmentId) {

        try {

            const params = { department: departmentId };

            if (this.state.selectedAcademicYear) params.academic_year = this.state.selectedAcademicYear;

            const response = await Api.get('/academic/programs/', params);

            this.state.programs = response.results || response;

            const select = document.getElementById('programFilter');

            select.innerHTML = '<option value="">Program</option>';

            this.state.programs.forEach(prog => {

                const option = document.createElement('option');

                option.value = prog.id;

                option.textContent = Utils.escapeHtml(prog.name);

                select.appendChild(option);

            });

            select.disabled = false;

        } catch (error) {

            console.error('Failed to load programs:', error);

        }

    },



    async loadSemesters(programId) {

        try {

            const params = { program: programId };

            if (this.state.selectedAcademicYear) params.academic_year = this.state.selectedAcademicYear;

            const response = await Api.get('/academic/course-years/', params);

            this.state.semesters = response.results || response;

            const select = document.getElementById('yearFilter');

            select.innerHTML = '<option value="">Year</option>';

            this.state.semesters.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = Utils.escapeHtml(sem.name || `Year ${(sem.year_number || '')}`);

                select.appendChild(option);

            });

            select.disabled = false;

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadStudents() {

        if (!this.state.selectedSemester) {

            Utils.showToast('Please select academic year, department, program, and year', 'warning');

            return;

        }



        const tbody = document.getElementById('studentsTableBody');

        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading students...</td></tr>';

        document.getElementById('studentsCard').style.display = 'block';

        document.getElementById('noStudents').style.display = 'none';

        document.getElementById('noStudentsData').style.display = 'none';



        try {

            const params = {

                course_year: this.state.selectedSemester,

                academic_year: this.state.selectedAcademicYear

            };



            // Add search parameter if there's a search query

            if (this.state.searchQuery) {

                params.search = this.state.searchQuery;

            }



            // Add language filter if selected

            if (this.state.languageFilter) {

                params.language = this.state.languageFilter;

            }



            const response = await Api.get('/fees/fee-assignments/student-assignments/', params);

            this.state.students = response.results || response;

            this.renderStudents();

            document.getElementById('bulkAssignBtn').style.display = 'inline-flex';

        } catch (error) {

            console.error('Failed to load students:', error);

            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load students</td></tr>';

        }

    },



    renderStudents() {

        const tbody = document.getElementById('studentsTableBody');



        if (!this.state.students || this.state.students.length === 0) {

            const message = this.state.searchQuery

                ? 'No students match your search'

                : 'No students found';

            tbody.innerHTML = `<tr><td colspan="8" class="text-center text-secondary">${message}</td></tr>`;

            return;

        }



        tbody.innerHTML = this.sortByStatus(this.state.students).map(student => {

            const totalAssigned = student.total_assigned || 0;

            const totalPaid = student.total_paid || 0;

            const balance = totalAssigned - totalPaid;

            // If no fees are assigned, show as 'not_assigned'
            const status = this.getFeeStatus(student);



            // A student whose current year differs from the selected year has
            // been promoted — fee assignment belongs to their current year
            const isPromoted = student.current_year && this.state.selectedSemester &&
                String(student.current_year) !== String(this.state.selectedSemester);

            const promotedBadge = isPromoted
                ? ' <span class="badge badge-secondary" title="Student promoted — assign fees in their current year">Promoted</span>'
                : '';

            const assignBtn = isPromoted
                ? `<button class="btn btn-sm btn-secondary" disabled title="Student promoted — assign fees in their current year">

                            <i class="fas fa-plus"></i>

                        </button>`
                : `<button class="btn btn-sm btn-secondary" onclick="FeeAssignment.openAssignmentModal('${student.id}')">

                            <i class="fas fa-plus"></i>

                        </button>`;



            return `

                <tr>

                    <td>${Utils.escapeHtml(student.roll_number || student.student_id || '-')}</td>

                    <td>${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}${promotedBadge}</td>

                    <td>${Utils.formatCurrency(totalAssigned)}</td>

                    <td>${Utils.formatCurrency(totalPaid)}</td>

                    <td class="${balance > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(balance)}</strong></td>

                    <td>${this.getStatusBadge(status)}</td>

                    <td>

                        ${assignBtn}

                        <button class="btn btn-sm btn-primary" onclick="FeeAssignment.viewBreakdown('${student.id}')">

                            <i class="fas fa-list"></i>

                        </button>

                    </td>

                </tr>

            `;

        }).join('');

    },



    getFeeStatus(student) {

        const totalAssigned = student.total_assigned || 0;

        const totalPaid = student.total_paid || 0;

        const balance = totalAssigned - totalPaid;

        return totalAssigned <= 0 ? 'not_assigned' : balance <= 0 ? 'paid' : totalPaid > 0 ? 'partial' : 'pending';

    },



    sortByStatus(students) {

        const statusRank = { not_assigned: 0, partial: 1, pending: 2, paid: 3 };

        return [...students].sort((a, b) => {

            const rankDiff = (statusRank[this.getFeeStatus(a)] ?? 4) - (statusRank[this.getFeeStatus(b)] ?? 4);

            if (rankDiff !== 0) return rankDiff;

            const nameA = `${a.first_name || ''} ${a.last_name || ''}`.trim().toLowerCase();

            const nameB = `${b.first_name || ''} ${b.last_name || ''}`.trim().toLowerCase();

            return nameA.localeCompare(nameB);

        });

    },



    getStatusBadge(status) {

        const badges = {

            'not_assigned': '<span class="badge badge-secondary">Not Assigned</span>',
            'paid': '<span class="badge badge-success">Paid</span>',

            'partial': '<span class="badge badge-warning">Partial</span>',

            'pending': '<span class="badge badge-danger">Pending</span>'

        };

        return badges[status] || badges['pending'];

    },



    async bulkAssignFees() {
        // Deprecated - use openBulkAssignmentModal instead
        this.openBulkAssignmentModal();
    },

    async openBulkAssignmentModal() {
        if (!this.state.selectedSemester) {
            Utils.showToast('Please select a year', 'warning');
            return;
        }

        const selectedYear = this.state.semesters.find(s => s.id == this.state.selectedSemester);
        const semNumber = selectedYear?.year_number;

        if (!selectedYear || semNumber === undefined) {
            Utils.showToast('Please select a valid year', 'warning');
            return;
        }

        // Show loading state
        const modalBody = document.getElementById('bulkAssignmentModalBody');
        modalBody.innerHTML = '<div class="text-center py-5"><i class="fas fa-spinner fa-spin fa-2x"></i><p class="mt-3">Loading fee structures...</p></div>';
        document.getElementById('bulkAssignmentModal').classList.add('active');

        try {
            // Fetch fee structures for the selected program, year, and academic year
            const params = {
                program: this.state.selectedProgram,
                year_number: semNumber,
                academic_year: this.state.selectedAcademicYear,
                is_active: true
            };

            const response = await Api.get('/fees/fee-structures/', params);
            const structures = response.results || response;

            if (structures.length === 0) {
                modalBody.innerHTML = '<div class="text-center py-5"><p class="text-warning">No active fee structures found for the selected criteria.</p></div>';
                return;
            }

            // Render fee structures with checkboxes
            let html = `
                <div class="alert alert-info">
                    <i class="fas fa-info-circle"></i>
                    Select the fee components to assign to <strong>${this.state.students.length} students</strong>.
                    You can also set individual concession amounts for each component.
                </div>
                <div class="form-group">
                    <label class="form-label">
                        <input type="checkbox" id="bulkSelectAllFees" checked>
                        <strong>Select All Fees</strong>
                    </label>
                </div>
                <div class="fee-components-list">
            `;

            structures.forEach(struct => {
                html += `
                    <div class="fee-component-item">
                        <div class="fee-component-checkbox">
                            <input type="checkbox" class="fee-checkbox" value="${struct.id}" data-amount="${struct.amount}" checked>
                            <label>${Utils.escapeHtml(struct.fee_component_name || struct.component_name || 'Fee')}</label>
                        </div>
                        <div class="fee-component-amounts">
                            <div class="amount-field">
                                <label>Original (₹)</label>
                                <span class="amount-original">${Utils.formatCurrency(struct.amount)}</span>
                            </div>
                            <div class="amount-field">
                                <label>Concession (₹)</label>
                                <input type="number" class="form-control concession-input" data-structure-id="${struct.id}" min="0" max="${struct.amount}" value="0" step="0.01">
                            </div>
                            <div class="amount-field">
                                <label>Final (₹)</label>
                                <span class="amount-final">${Utils.formatCurrency(struct.amount)}</span>
                            </div>
                        </div>
                    </div>
                `;
            });

            html += `
                </div>
                <div class="bulk-assign-summary mt-3">
                    <div class="summary-row">
                        <span>Total Original Amount:</span>
                        <span id="totalOriginalAmount">₹0</span>
                    </div>
                    <div class="summary-row">
                        <span>Total Concession:</span>
                        <span id="totalConcessionAmount">₹0</span>
                    </div>
                    <div class="summary-row">
                        <strong>Total Final Amount:</strong>
                        <strong id="totalFinalAmount">₹0</strong>
                    </div>
                </div>
            `;

            modalBody.innerHTML = html;

            // Bind events for select all checkbox
            document.getElementById('bulkSelectAllFees').addEventListener('change', (e) => {
                document.querySelectorAll('#bulkAssignmentModalBody .fee-checkbox').forEach(cb => cb.checked = e.target.checked);
                this.updateBulkSummary();
            });

            // Bind events for individual checkboxes
            document.querySelectorAll('#bulkAssignmentModalBody .fee-checkbox').forEach(cb => {
                cb.addEventListener('change', () => this.updateBulkSummary());
            });

            // Bind events for concession inputs
            document.querySelectorAll('#bulkAssignmentModalBody .concession-input').forEach(input => {
                input.addEventListener('input', (e) => {
                    const structureId = e.target.dataset.structureId;
                    const checkbox = document.querySelector(`#bulkAssignmentModalBody .fee-checkbox[value="${structureId}"]`);
                    if (checkbox) {
                        const originalAmount = parseFloat(checkbox.dataset.amount) || 0;
                        // Clamp concession to the fee amount (never negative final)
                        let concession = parseFloat(e.target.value) || 0;
                        if (concession > originalAmount) {
                            concession = originalAmount;
                            e.target.value = concession;
                        }
                        const finalAmount = Math.max(0, originalAmount - concession);
                        const finalSpan = e.target.closest('.fee-component-amounts').querySelector('.amount-final');
                        finalSpan.textContent = Utils.formatCurrency(finalAmount);
                    }
                    this.updateBulkSummary();
                });
            });

            this.updateBulkSummary();

        } catch (error) {
            console.error('Failed to load fee structures:', error);
            modalBody.innerHTML = '<div class="text-center py-5"><p class="text-danger">Failed to load fee structures. Please try again.</p></div>';
        }
    },

    updateBulkSummary() {
        let totalOriginal = 0;
        let totalConcession = 0;
        let totalFinal = 0;

        document.querySelectorAll('#bulkAssignmentModalBody .fee-checkbox:checked').forEach(cb => {
            const originalAmount = parseFloat(cb.dataset.amount) || 0;
            const structureId = cb.value;
            const concessionInput = document.querySelector(`#bulkAssignmentModalBody .concession-input[data-structure-id="${structureId}"]`);
            const concession = parseFloat(concessionInput?.value) || 0;
            const finalAmount = Math.max(0, originalAmount - concession);

            totalOriginal += originalAmount;
            totalConcession += concession;
            totalFinal += finalAmount;
        });

        document.getElementById('totalOriginalAmount').textContent = Utils.formatCurrency(totalOriginal);
        document.getElementById('totalConcessionAmount').textContent = Utils.formatCurrency(totalConcession);
        document.getElementById('totalFinalAmount').textContent = Utils.formatCurrency(totalFinal);
    },

    async executeBulkAssignment() {
        // Get selected fee structures from the bulk modal only
        const selectedStructures = [];
        document.querySelectorAll('#bulkAssignmentModalBody .fee-checkbox:checked').forEach(cb => {
            const structureId = cb.value;
            const concessionInput = document.querySelector(`#bulkAssignmentModalBody .concession-input[data-structure-id="${structureId}"]`);
            selectedStructures.push({
                fee_structure_id: parseInt(structureId),
                concession_amount: parseFloat(concessionInput?.value) || 0
            });
        });

        if (selectedStructures.length === 0) {
            Utils.showToast('Please select at least one fee component', 'warning');
            return;
        }

        // Target students currently loaded in the table
        const studentIds = (this.state.students || []).filter(s => s && s.id).map(s => s.id);
        if (studentIds.length === 0) {
            Utils.showToast('No students available to assign fees', 'warning');
            return;
        }

        const btn = document.getElementById('bulkAssignmentSubmitBtn');
        const originalLabel = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Assigning...';

        try {
            // Single atomic request - either all selected structures are
            // assigned to all selected students, or none are
            const response = await Api.post('/fees/fee-assignments/bulk-assign-students/', {
                student_ids: studentIds,
                assignments: selectedStructures.map(s => ({
                    fee_structure: s.fee_structure_id,
                    concession_amount: s.concession_amount
                }))
            });

            Utils.showToast(response.message || `Fees assigned successfully to ${studentIds.length} students`, 'success');
            this.closeBulkAssignmentModal();
            this.loadStudents();

        } catch (error) {
            console.error('Failed to assign fees:', error);
            Utils.showToast('Failed to assign fees. ' + (error.data?.error || error.data?.detail || error.message || 'Unknown error'), 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = originalLabel;
        }
    },

    closeBulkAssignmentModal() {
        document.getElementById('bulkAssignmentModal').classList.remove('active');
        // Clear the rendered body so stale checkboxes/concession inputs do not
        // linger and collide with the next render or the assignment modal
        const body = document.getElementById('bulkAssignmentModalBody');
        if (body) body.innerHTML = '';
    },



    async viewBreakdown(studentId) {

        try {

            const response = await Api.get('/fees/fee-assignments/', { student: studentId });

            const assignments = response.results || response;



            const student = this.state.students.find(s => String(s.id) === String(studentId));



            // Store for year-toggle re-rendering

            this.state.breakdownAssignments = assignments;

            this.state.breakdownStudent = student || null;

            this.state.breakdownYear = parseInt(student?.current_year_number) || 1;



            this.renderBreakdownModal();

            document.getElementById('breakdownModal').classList.add('active');

        } catch (error) {

            console.error('Failed to load fee breakdown:', error);

            Utils.showToast('Failed to load fee breakdown. ' + (error.data?.detail || 'Please try again.'), 'danger');

        }

    },



    setBreakdownYear(year) {

        this.state.breakdownYear = parseInt(year) || 1;

        this.renderBreakdownModal();

    },



    renderBreakdownModal() {

        const student = this.state.breakdownStudent;

        // Year toggle keeps Year 1 / Year 2 fees separate

        const assignments = (this.state.breakdownAssignments || []).filter(

            a => parseInt(a.year_number) === this.state.breakdownYear

        );

        const studentName = student ? `${student.first_name || ''} ${student.last_name || ''}`.trim() : 'Student';

        // Fees from years other than the student's current year belong to a
        // year the student has been promoted out of - they are view-only

        const studentCurrentYear = parseInt(student?.current_year_number) || null;



        let html = `

                <div class="student-fee-summary">

                    <div class="student-fee-summary-header">

                        <span class="student-fee-summary-title">${Utils.escapeHtml(studentName)}</span>

                    </div>

                    <div class="fee-breakdown-section">

                        <div class="d-flex justify-between align-center" style="margin-bottom: 8px;">

                            <h4 style="margin: 0;">Fee Assignments</h4>

                            <div class="d-flex gap-2">

                                <button class="btn btn-sm ${this.state.breakdownYear === 1 ? 'btn-primary' : 'btn-secondary'}" onclick="FeeAssignment.setBreakdownYear(1)">Year 1</button>

                                <button class="btn btn-sm ${this.state.breakdownYear === 2 ? 'btn-primary' : 'btn-secondary'}" onclick="FeeAssignment.setBreakdownYear(2)">Year 2</button>

                            </div>

                        </div>

            `;



            if (assignments.length === 0) {

                html += `<p class="text-secondary">No fee assignments found for Year ${this.state.breakdownYear}</p>`;

            } else {

                html += assignments.map(a => {

                    const paid = parseFloat(a.paid_amount) || 0;

                    const amount = parseFloat(a.amount) || 0;

                    const concession = parseFloat(a.concession_amount) || 0;

                    const originalAmount = amount + concession; // Original amount before concession

                    const balance = amount - paid;

                    const status = balance <= 0 ? 'Paid' : paid > 0 ? 'Partially Paid' : 'Pending';

                    const concessionReason = a.concession_reason || a.remark || '';

                    // Past-year fees of a promoted student cannot be edited/deleted

                    const isPastYearFee = studentCurrentYear !== null &&
                        parseInt(a.year_number) !== studentCurrentYear;

                    const actionsHtml = isPastYearFee
                        ? '<small class="text-secondary" title="Previous year fees are read-only"><i class="fas fa-lock"></i> View only</small>'
                        : `

                            <button class="btn btn-sm btn-light" onclick="FeeAssignment.editFeeAssignment('${a.id}')" title="Edit">

                                <i class="fas fa-edit"></i>

                            </button>

                            <button class="btn btn-sm btn-danger" onclick="FeeAssignment.deleteFeeAssignment('${a.id}')" title="Delete">

                                <i class="fas fa-trash"></i>

                            </button>

                        `;

                    return `

                        <div class="fee-breakdown-item">

                            <div class="fee-breakdown-item-left">

                                <div>

                                    <strong>${Utils.escapeHtml(a.component_name || a.fee_component_name || 'Fee')}</strong>

                                    ${a.due_date ? `<br><small class="text-secondary">Due: ${Utils.formatDate(a.due_date)}</small>` : ''}

                                    ${concession > 0 ? `

                                        <div class="concession-info">

                                            <small class="text-success">

                                                <i class="fas fa-tag"></i> Concession: ${Utils.formatCurrency(concession)}

                                                ${concessionReason ? `<span>- ${Utils.escapeHtml(concessionReason)}</span>` : ''}

                                            </small>

                                        </div>

                                    ` : ''}

                                </div>

                            </div>

                            <div class="text-right">

                                <div>

                                    ${concession > 0 ? `

                                        <small class="text-secondary text-line-through">${Utils.formatCurrency(originalAmount)}</small><br>

                                        <span class="text-success">${Utils.formatCurrency(amount)}</span>

                                    ` : Utils.formatCurrency(amount)}

                                </div>

                                <small class="${balance <= 0 ? 'text-success' : 'text-warning'}">${status} (${Utils.formatCurrency(paid)})</small>

                                <div class="fee-breakdown-actions" style="margin-top: 8px;">

                                    ${actionsHtml}

                                </div>

                            </div>

                        </div>

                    `;

                }).join('');

            }



            const totalAssigned = assignments.reduce((sum, a) => sum + (parseFloat(a.amount) || 0), 0);

            const totalPaid = assignments.reduce((sum, a) => sum + (parseFloat(a.paid_amount) || 0), 0);

            const totalBalance = totalAssigned - totalPaid;



            html += `

                        <div class="fee-breakdown-item">

                            <span>Total Balance Due (Year ${this.state.breakdownYear})</span>

                            <span class="${totalBalance > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(totalBalance)}</strong></span>

                        </div>

                    </div>

                </div>

            `;


            document.getElementById('breakdownModalBody').innerHTML = html;

    },



    closeBreakdownModal() {

        document.getElementById('breakdownModal').classList.remove('active');

    },



    updateFinalAmount() {

        const original = parseFloat(document.getElementById('assignmentOriginalAmount').value) || 0;

        const concessionInput = document.getElementById('assignmentConcession');

        let concession = parseFloat(concessionInput.value) || 0;

        // Clamp the concession to the fee amount (never negative final amount)
        if (concession > original) {
            concession = original;
            concessionInput.value = original;
        }

        const final = Math.max(0, original - concession);

        // Update hidden inputs for form submission
        document.getElementById('assignmentFinalAmount').value = final;

        // Update display elements
        const displayOriginal = document.getElementById('assignmentOriginalAmountDisplay');
        const displayFinal = document.getElementById('assignmentFinalAmountDisplay');

        if (displayOriginal) {
            displayOriginal.textContent = Utils.formatCurrency(original);
        }
        if (displayFinal) {
            displayFinal.textContent = Utils.formatCurrency(final);
        }

    },



    async saveAssignment() {

        const form = document.getElementById('assignmentForm');

        if (!form.checkValidity()) {

            form.reportValidity();

            return;

        }

        // Guard: a disabled select bypasses browser validation - never send
        // an empty student to the API
        if (!document.getElementById('assignmentStudent').value) {
            Utils.showToast('Please select a student', 'warning');
            return;
        }



        const data = {

            student: document.getElementById('assignmentStudent').value,

            fee_structure: document.getElementById('assignmentStructure').value,

            concession_amount: parseFloat(document.getElementById('assignmentConcession').value) || 0,

            concession_reason: document.getElementById('assignmentReason').value.trim()

        };



        const btn = document.getElementById('assignmentSubmitBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Assigning...';



        try {

            const structureValue = document.getElementById('assignmentStructure').value;

            if (structureValue === 'all') {

                // Assign all fees

                await this.assignAllFees();

                return;

            }

            // Check if in edit mode
            const submitBtn = document.getElementById('assignmentSubmitBtn');
            const isEditMode = submitBtn.dataset.editMode === 'true';
            const assignmentId = submitBtn.dataset.assignmentId;

            if (isEditMode && assignmentId) {
                // Update existing assignment
                btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Updating...';

                await Api.put(`/fees/fee-assignments/${assignmentId}/`, data);
                Utils.showToast('Fee assignment updated successfully', 'success');
            } else {
                // Create new assignment
                await Api.post('/fees/fee-assignments/', data);
                Utils.showToast('Fee assigned successfully', 'success');
            }

            this.closeAssignmentModal();

            this.loadStudents();

        } catch (error) {

            console.error('Failed to assign fee:', error);
            const errorMsg = error.data?.detail || Object.values(error.data || {}).join(', ') || error.message || 'Unknown error';
            Utils.showToast('Failed to assign fee. ' + errorMsg, 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Assign Fee';

        }

    },



    renderAllFeeComponents() {

        const list = document.getElementById('feeComponentsList');

        if (!this.state.feeStructures || this.state.feeStructures.length === 0) {

            list.innerHTML = '<p class="text-secondary">No fee components available</p>';

            return;

        }



        let html = `
            <table class="table table-fee-components">
                <thead>
                    <tr>
                        <th style="width: 50px;"><input type="checkbox" id="selectAllFeesTable" checked></th>
                        <th>Fee Component</th>
                        <th style="width: 120px;">Original (₹)</th>
                        <th style="width: 120px;">Concession (₹)</th>
                        <th style="width: 120px;">Final (₹)</th>
                    </tr>
                </thead>
                <tbody>
        `;

        this.state.feeStructures.forEach(struct => {

            const componentName = Utils.escapeHtml(struct.component_name || struct.fee_component?.name || 'Fee');

            html += `
                <tr class="fee-component-row" data-structure-id="${struct.id}">
                    <td>
                        <input type="checkbox" class="fee-checkbox" value="${struct.id}" data-amount="${struct.amount}" checked>
                    </td>
                    <td><strong>${componentName}</strong></td>
                    <td class="text-end">
                        <span class="amount-original">${Utils.formatCurrency(struct.amount)}</span>
                    </td>
                    <td>
                        <input type="number" class="form-control form-control-sm concession-input"
                               data-structure-id="${struct.id}" min="0" max="${struct.amount}" value="0" step="0.01"
                               style="width: 100px;">
                    </td>
                    <td class="text-end">
                        <span class="amount-final font-weight-bold">${Utils.formatCurrency(struct.amount)}</span>
                    </td>
                </tr>
            `;

        });



        html += `
                </tbody>
            </table>
        `;

        list.innerHTML = html;



        // Bind events

        const selectAllCb = document.getElementById('selectAllFeesTable');
        const selectAllLabel = document.getElementById('selectAllFees');

        // Sync both checkboxes (one in table header, one in label)
        if (selectAllCb && selectAllLabel) {
            selectAllCb.addEventListener('change', (e) => {
                selectAllLabel.checked = e.target.checked;
                document.querySelectorAll('#feeComponentsList .fee-checkbox').forEach(cb => {
                    cb.checked = e.target.checked;
                    // Enable/disable concession input
                    const row = cb.closest('tr');
                    const concessionInput = row.querySelector('.concession-input');
                    if (concessionInput) {
                        concessionInput.disabled = !e.target.checked;
                        if (!e.target.checked) {
                            concessionInput.value = 0;
                        }
                    }
                });
                this.updateAllFeeSummary();
            });

            selectAllLabel.addEventListener('change', (e) => {
                selectAllCb.checked = e.target.checked;
                document.querySelectorAll('#feeComponentsList .fee-checkbox').forEach(cb => {
                    cb.checked = e.target.checked;
                    // Enable/disable concession input
                    const row = cb.closest('tr');
                    const concessionInput = row.querySelector('.concession-input');
                    if (concessionInput) {
                        concessionInput.disabled = !e.target.checked;
                        if (!e.target.checked) {
                            concessionInput.value = 0;
                        }
                    }
                });
                this.updateAllFeeSummary();
            });
        }

        document.querySelectorAll('#feeComponentsList .fee-checkbox').forEach(cb => {

            cb.addEventListener('change', (e) => {
                // Enable/disable concession input based on checkbox state
                const row = e.target.closest('tr');
                const concessionInput = row.querySelector('.concession-input');
                if (concessionInput) {
                    concessionInput.disabled = !e.target.checked;
                    // Reset concession if unchecked
                    if (!e.target.checked) {
                        concessionInput.value = 0;
                    }
                }
                this.updateAllFeeSummary();
            });

        });



        document.querySelectorAll('#feeComponentsList .concession-input').forEach(input => {

            input.addEventListener('input', (e) => {

                const structureId = e.target.dataset.structureId;

                const checkbox = document.querySelector(`#feeComponentsList .fee-checkbox[value="${structureId}"]`);

                if (checkbox) {

                    const amount = parseFloat(checkbox.dataset.amount) || 0;

                    // Clamp concession to the fee amount (never negative final)
                    let concession = parseFloat(e.target.value) || 0;
                    if (concession > amount) {
                        concession = amount;
                        e.target.value = concession;
                    }

                    const row = checkbox.closest('tr');

                    const finalRow = row ? row.querySelector('.amount-final') : null;

                    if (finalRow) {

                        finalRow.textContent = Utils.formatCurrency(Math.max(0, amount - concession));

                    }

                }

                this.updateAllFeeSummary();

            });

        });



        // Initial summary update

        this.updateAllFeeSummary();

    },



    updateAllFeeSummary() {

        const checkboxes = document.querySelectorAll('#feeComponentsList .fee-checkbox:checked');

        let totalOriginal = 0;

        let totalConcession = 0;



        checkboxes.forEach(cb => {

            const amount = parseFloat(cb.dataset.amount) || 0;

            const structId = cb.value;

            const concessionInput = document.querySelector(`.concession-input[data-structure-id="${structId}"]`);

            const concession = concessionInput ? parseFloat(concessionInput.value) || 0 : 0;



            totalOriginal += amount;

            totalConcession += concession;

        });



        const totalFinal = totalOriginal - totalConcession;



        document.getElementById('totalOriginalAmount').textContent = Utils.formatCurrency(totalOriginal);

        document.getElementById('totalConcessionAmount').textContent = Utils.formatCurrency(totalConcession);

        document.getElementById('totalFinalAmount').textContent = Utils.formatCurrency(Math.max(0, totalFinal));

    },



    async assignAllFees() {

        const studentId = document.getElementById('assignmentStudent').value;

        if (!studentId) {
            Utils.showToast('Please select a student', 'warning');
            return;
        }

const concessionReason = document.getElementById('allFeeReason').value.trim();



        const checkedBoxes = document.querySelectorAll('#feeComponentsList .fee-checkbox:checked');

        if (checkedBoxes.length === 0) {

            Utils.showToast('Please select at least one fee component', 'warning');

            return;

        }



        const btn = document.getElementById('assignmentSubmitBtn');



        try {

            // Build the exact set of checked structures for this student
            const assignments = [];

            checkedBoxes.forEach(cb => {

                const structId = cb.value;

                const concessionInput = document.querySelector(`#feeComponentsList .concession-input[data-structure-id="${structId}"]`);

                const concession = concessionInput ? parseFloat(concessionInput.value) || 0 : 0;

                assignments.push({

                    fee_structure: parseInt(structId),

                    concession_amount: concession

                });

            });



            // Single atomic request - all selected structures assigned together
            const response = await Api.post('/fees/fee-assignments/bulk-assign-students/', {

                student_ids: [parseInt(studentId)],

                assignments,

                concession_reason: concessionReason

            });



            Utils.showToast(response.message || `${assignments.length} fee(s) assigned successfully`, 'success');

            this.closeAssignmentModal();

            this.loadStudents();



        } catch (error) {

            console.error('Failed to assign fees:', error);

            Utils.showToast('Failed to assign fees: ' + (error.data?.error || error.data?.detail || error.message || 'Unknown error'), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = 'Assign Fee';

        }

    },



    async openAssignmentModal(studentId = null, options = {}) {
        const modal = document.getElementById('assignmentModal');
        const studentSelect = document.getElementById('assignmentStudent');
        const structureSelect = document.getElementById('assignmentStructure');

        // Start in create mode - editFeeAssignment re-enables it after prefill
        const submitBtn = document.getElementById('assignmentSubmitBtn');
        submitBtn.textContent = 'Assign Fee';
        submitBtn.dataset.editMode = '';
        submitBtn.dataset.assignmentId = '';

        // Reset forms
        document.getElementById('assignmentForm').reset();
        document.getElementById('assignmentOriginalAmount').value = '';
        document.getElementById('assignmentFinalAmount').value = '';
        document.getElementById('assignmentConcession').value = 0;
        document.getElementById('allFeeReason').value = '';

        // Reset display elements
        const displayOriginal = document.getElementById('assignmentOriginalAmountDisplay');
        const displayFinal = document.getElementById('assignmentFinalAmountDisplay');
        if (displayOriginal) displayOriginal.textContent = '₹0';
        if (displayFinal) displayFinal.textContent = '₹0';

        // Show single fee form by default
        document.getElementById('singleFeeForm').style.display = 'grid';
        document.getElementById('allFeeForm').style.display = 'none';

        // Populate students dropdown - union of the loaded list and the
        // recently-enrolled list (rows can be clicked before "Load Students"
        // has ever been run, in which case state.students is empty)
        const labelFor = (s) => `${Utils.escapeHtml(s.first_name || '')} ${Utils.escapeHtml(s.last_name || '')} (${Utils.escapeHtml(s.student_id || s.roll_number || '')})`;
        studentSelect.innerHTML = '<option value="">Select Student</option>';
        const pool = [];
        const seenIds = new Set();
        [...(this.state.students || []), ...(this.state.recentlyEnrolledStudents || [])].forEach(s => {
            if (s && s.id && !seenIds.has(String(s.id))) {
                seenIds.add(String(s.id));
                pool.push(s);
            }
        });
        pool.forEach(student => {
            const option = document.createElement('option');
            option.value = student.id;
            option.textContent = labelFor(student);
            option.dataset.program = student.program || '';
            option.dataset.yearNumber = student.current_year_number || '';
            option.dataset.academicYear = student.academic_year || '';
            studentSelect.appendChild(option);
        });

        // If the requested student still isn't in either list (e.g. a stale
        // list after filter changes), append an option for it so the
        // pre-selection below actually takes effect
        if (studentId && !seenIds.has(String(studentId))) {
            const option = document.createElement('option');
            option.value = studentId;
            option.textContent = `Student #${studentId}`;
            studentSelect.appendChild(option);
        }

        // Pre-select student if provided
        if (studentId) {
            studentSelect.value = studentId;
            studentSelect.disabled = true;
        } else {
            studentSelect.disabled = false;
        }

        // Populate fee structures dropdown - filtered by the selected student's program and year
        try {
            const params = {};
            // Use the selected student's program and year (not page-level filters)
            // Academic year is intentionally NOT filtered: fee structures for a
            // student's program+year are shown regardless of which academic year
            // they were created under, so the dropdown populates even when no
            // filters are applied.
            const selectedOption = studentSelect.options[studentSelect.selectedIndex];
            if (selectedOption && selectedOption.value) {
                if (selectedOption.dataset.program) {
                    params.program = selectedOption.dataset.program;
                }
                if (selectedOption.dataset.yearNumber) {
                    params.year_number = selectedOption.dataset.yearNumber;
                }
            }

            const response = await Api.get('/fees/fee-structures/', params);
            this.state.feeStructures = response.results || response;

            structureSelect.innerHTML = '<option value="">Select Structure</option>';

            // Add "All Fee" option if there are structures available
            if (this.state.feeStructures.length > 0) {
                const allFeeOption = document.createElement('option');
                allFeeOption.value = 'all';
                allFeeOption.textContent = `All Fee (${this.state.feeStructures.length} components)`;
                structureSelect.appendChild(allFeeOption);
            }

            if (this.state.feeStructures.length === 0) {
                structureSelect.innerHTML = '<option value="">No fee structures found</option>';
            } else {
                this.state.feeStructures.forEach(struct => {
                    const option = document.createElement('option');
                    option.value = struct.id;
                    option.textContent = `${Utils.escapeHtml(struct.component_name || struct.fee_component?.name || 'Fee')} - ${Utils.formatCurrency(struct.amount)} (${Utils.escapeHtml(struct.program_name || struct.program?.name || '')} - Year ${(struct.year_number)})`;
                    // Store amount in data attribute for easy access
                    option.dataset.amount = struct.amount || 0;
                    structureSelect.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Failed to load fee structures:', error);
            Utils.showToast('Failed to load fee structures', 'danger');
        }

        // Show modal
        modal.classList.add('active');
    },

    async reloadFeeStructuresForStudent(studentId) {
        const structureSelect = document.getElementById('assignmentStructure');
        if (!studentId) {
            structureSelect.innerHTML = '<option value="">Select Student First</option>';
            return;
        }
        // Find the student's program and year from the dropdown option data
        const studentSelect = document.getElementById('assignmentStudent');
        const selectedOption = studentSelect.options[studentSelect.selectedIndex];
        if (!selectedOption || !selectedOption.dataset.program) return;

        const params = {};
        if (selectedOption.dataset.program) params.program = selectedOption.dataset.program;
        if (selectedOption.dataset.yearNumber) params.year_number = selectedOption.dataset.yearNumber;

        try {
            const response = await Api.get('/fees/fee-structures/', params);
            this.state.feeStructures = response.results || response;
            structureSelect.innerHTML = '<option value="">Select Structure</option>';
            if (this.state.feeStructures.length > 0) {
                const allFeeOption = document.createElement('option');
                allFeeOption.value = 'all';
                allFeeOption.textContent = `All Fee (${this.state.feeStructures.length} components)`;
                structureSelect.appendChild(allFeeOption);
                this.state.feeStructures.forEach(struct => {
                    const option = document.createElement('option');
                    option.value = struct.id;
                    option.textContent = `${Utils.escapeHtml(struct.component_name || struct.fee_component?.name || 'Fee')} - ${Utils.formatCurrency(struct.amount)} (${Utils.escapeHtml(struct.program_name || struct.program?.name || '')} - Year ${(struct.year_number)})`;
                    option.dataset.amount = struct.amount || 0;
                    structureSelect.appendChild(option);
                });
            } else {
                structureSelect.innerHTML = '<option value="">No fee structures found</option>';
            }
            // Reset amount fields
            document.getElementById('assignmentOriginalAmount').value = '';
            document.getElementById('assignmentFinalAmount').value = '';
            document.getElementById('assignmentConcession').value = 0;
            document.getElementById('singleFeeForm').style.display = 'grid';
            document.getElementById('allFeeForm').style.display = 'none';
        } catch (error) {
            console.error('Failed to reload fee structures:', error);
        }
    },



    closeAssignmentModal() {

        document.getElementById('assignmentModal').classList.remove('active');

        document.getElementById('assignmentForm').reset();

        document.getElementById('assignmentOriginalAmount').value = '';

        document.getElementById('assignmentFinalAmount').value = '';

        document.getElementById('assignmentConcession').value = 0;

        document.getElementById('allFeeReason').value = '';

        // Reset display elements
        const displayOriginal = document.getElementById('assignmentOriginalAmountDisplay');
        const displayFinal = document.getElementById('assignmentFinalAmountDisplay');
        if (displayOriginal) displayOriginal.textContent = '₹0';
        if (displayFinal) displayFinal.textContent = '₹0';

        // Reset to single fee form view

        document.getElementById('singleFeeForm').style.display = 'grid';

        document.getElementById('allFeeForm').style.display = 'none';

        // Reset submit button edit mode

        const submitBtn = document.getElementById('assignmentSubmitBtn');

        submitBtn.textContent = 'Assign Fee';

        submitBtn.dataset.editMode = '';

        submitBtn.dataset.assignmentId = '';

    },



    isPastYearAssignment(assignmentId) {
        // Fees belonging to a year the student has been promoted out of are view-only
        const assignment = (this.state.breakdownAssignments || []).find(
            a => String(a.id) === String(assignmentId)
        );
        const currentYear = parseInt(this.state.breakdownStudent?.current_year_number) || null;
        if (assignment && currentYear !== null && parseInt(assignment.year_number) !== currentYear) {
            Utils.showToast('Previous-year fees are read-only and cannot be edited or deleted', 'warning');
            return true;
        }
        return false;
    },

    async editFeeAssignment(assignmentId) {
        if (this.isPastYearAssignment(assignmentId)) return;
        try {
            // Close the breakdown modal first
            this.closeBreakdownModal();

            const assignment = await Api.get(`/fees/fee-assignments/${assignmentId}/`);

            // Open assignment modal in edit mode. skipYearFilter loads every
            // year's structures so the assignment's own structure is always
            // selectable (the breakdown can show fees of any year).
            await this.openAssignmentModal(assignment.student, { skipYearFilter: true });

            // The modal is fully rendered here - prefill directly
            const structureSelect = document.getElementById('assignmentStructure');
            const concessionInput = document.getElementById('assignmentConcession');
            const reasonInput = document.getElementById('assignmentReason');

            // Set the fee structure
            structureSelect.value = assignment.fee_structure;

            // Trigger change event to update amount
            structureSelect.dispatchEvent(new Event('change'));

            // Set concession amount
            if (assignment.concession_amount) {
                concessionInput.value = assignment.concession_amount;
                this.updateFinalAmount();
            }

            // Set concession reason
            if (assignment.concession_reason) {
                reasonInput.value = assignment.concession_reason;
            }

            // Change submit button to indicate edit mode
            const submitBtn = document.getElementById('assignmentSubmitBtn');
            submitBtn.textContent = 'Update Fee';
            submitBtn.dataset.editMode = 'true';
            submitBtn.dataset.assignmentId = assignmentId;

        } catch (error) {
            // Handle 404 - assignment was deleted
            if (error.status === 404) {
                Utils.showToast('This fee assignment was deleted. Refreshing...', 'info');
                this.loadStudents();
                return;
            }
            Utils.showToast('Failed to load fee assignment. ' + (error.data?.detail || ''), 'danger');
        }
    },



    async deleteFeeAssignment(assignmentId) {
        if (this.isPastYearAssignment(assignmentId)) return;

        // First check if this assignment has payments
        try {
            const assignment = await Api.get(`/fees/fee-assignments/${assignmentId}/`);
            const hasPayments = assignment.payments && assignment.payments.length > 0;

            if (hasPayments) {
                const paymentCount = assignment.payments.length;
                Utils.showToast(
                    `Cannot delete fee assignment. There ${paymentCount === 1 ? 'is' : 'are'} ${paymentCount} payment${paymentCount > 1 ? 's' : ''} associated. Please delete the payments first.`,
                    'danger'
                );
                return;
            }
        } catch (error) {
            // If assignment doesn't exist (404), it was already deleted
            if (error.status === 404) {
                Utils.showToast('This fee assignment has already been deleted. Refreshing...', 'info');
                this.loadStudents();
                return;
            }
            // For other errors, proceed with deletion attempt
            console.error('Failed to check assignment payments:', error);
        }

        const confirmed = await Utils.confirm('Are you sure you want to delete this fee assignment? This action cannot be undone.');
        if (!confirmed) return;

        try {
            await Api.delete(`/fees/fee-assignments/${assignmentId}/`);
            Utils.showToast('Fee assignment deleted successfully', 'success');

            // Reload the students list
            this.loadStudents();
        } catch (error) {
            // Handle 404 - assignment already deleted
            if (error.status === 404) {
                Utils.showToast('This fee assignment was already deleted. Refreshing...', 'info');
                this.loadStudents();
                return;
            }
            // Show detailed error message
            const errorMsg = error.data?.detail || error.message || 'Please try again.';
            Utils.showToast('Failed to delete fee assignment. ' + errorMsg, 'danger');
        }
    }

};

