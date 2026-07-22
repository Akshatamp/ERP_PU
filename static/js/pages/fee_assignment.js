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

        searchQuery: ''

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

        document.getElementById('bulkAssignBtn').addEventListener('click', () => this.bulkAssignFees());



        // Assignment Modal

        document.getElementById('assignmentModalClose').addEventListener('click', () => this.closeAssignmentModal());

        document.getElementById('assignmentCancelBtn').addEventListener('click', () => this.closeAssignmentModal());

        document.getElementById('assignmentModal').addEventListener('click', (e) => {

            if (e.target.id === 'assignmentModal') this.closeAssignmentModal();

        });

        document.getElementById('assignmentSubmitBtn').addEventListener('click', () => this.saveAssignment());



        // Assignment form events

        document.getElementById('assignmentStructure').addEventListener('change', (e) => {
            const selectedOption = e.target.options[e.target.selectedIndex];
            const amount = parseFloat(selectedOption.dataset.amount) || 0;

            if (amount > 0 || e.target.value) {
                document.getElementById('assignmentOriginalAmount').value = amount;
                this.updateFinalAmount();
            } else {
                document.getElementById('assignmentOriginalAmount').value = '';
                document.getElementById('assignmentFinalAmount').value = '';
            }
        });

        document.getElementById('assignmentConcession').addEventListener('input', () => this.updateFinalAmount());



        // Breakdown Modal

        document.getElementById('breakdownModalClose').addEventListener('click', () => this.closeBreakdownModal());

        document.getElementById('breakdownCloseBtn').addEventListener('click', () => this.closeBreakdownModal());

        document.getElementById('breakdownModal').addEventListener('click', (e) => {

            if (e.target.id === 'breakdownModal') this.closeBreakdownModal();

        });

    },



    resetFilters() {

        document.getElementById('departmentFilter').value = '';

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

        document.getElementById('programFilter').disabled = true;

        document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

        document.getElementById('yearFilter').disabled = true;

        this.hideStudentsCard();

    },



    hideStudentsCard() {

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

            const deptSelect = document.getElementById('departmentFilter');

            deptSelect.innerHTML = '<option value="">Department</option>';

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                deptSelect.appendChild(option);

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

            const response = await Api.get(`/academic/programs/?department=${departmentId}`);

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

            const response = await Api.get(`/academic/course-years/?program=${programId}`);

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



        tbody.innerHTML = this.state.students.map(student => {

            const totalAssigned = student.total_assigned || 0;

            const totalPaid = student.total_paid || 0;

            const balance = totalAssigned - totalPaid;

            const status = balance <= 0 ? 'paid' : totalPaid > 0 ? 'partial' : 'pending';



            return `

                <tr>

                    <td>${Utils.escapeHtml(student.roll_number || student.student_id || '-')}</td>

                    <td>${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}</td>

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

    },



    getStatusBadge(status) {

        const badges = {

            'paid': '<span class="badge badge-success">Paid</span>',

            'partial': '<span class="badge badge-warning">Partial</span>',

            'pending': '<span class="badge badge-danger">Pending</span>'

        };

        return badges[status] || badges['pending'];

    },



    async bulkAssignFees() {

        if (!this.state.selectedSemester) {

            Utils.showToast('Please select a year', 'warning');

            return;

        }



        const program = this.state.programs.find(p => p.id === this.state.selectedProgram);

        const selectedYear = this.state.semesters.find(s => s.id === this.state.selectedSemester);
        const semNumber = selectedYear?.year_number;



        const confirmed = await Utils.confirm(

            `This will assign the active fee structure for year ${semNumber || ''} to all students in ${program?.name || 'this program'}. Continue?`

        );

        if (!confirmed) return;



        const btn = document.getElementById('bulkAssignBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Assigning...';



        try {

            await Api.post('/fees/fee-assignments/bulk-assign/', {

                program_id: this.state.selectedProgram,

                year_number: semNumber,

                academic_year_id: this.state.selectedAcademicYear

            });



            Utils.showToast('Fees assigned successfully', 'success');

            this.loadStudents();

        } catch (error) {

            Utils.showToast('Failed to assign fees. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-layer-group"></i> <span>Bulk Assign Fees</span>';

        }

    },



    async viewBreakdown(studentId) {

        try {

            const response = await Api.get('/fees/fee-assignments/', { student: studentId });

            const assignments = response.results || response;



            const student = this.state.students.find(s => String(s.id) === String(studentId));

            const studentName = student ? `${student.first_name || ''} ${student.last_name || ''}`.trim() : 'Student';



            let html = `

                <div class="student-fee-summary">

                    <div class="student-fee-summary-header">

                        <span class="student-fee-summary-title">${Utils.escapeHtml(studentName)}</span>

                    </div>

                    <div class="fee-breakdown-section">

                        <h4>Fee Assignments</h4>

            `;



            if (assignments.length === 0) {

                html += '<p class="text-secondary">No fee assignments found</p>';

            } else {

                html += assignments.map(a => {

                    const paid = parseFloat(a.paid_amount) || 0;

                    const amount = parseFloat(a.amount) || 0;

                    const concession = parseFloat(a.concession_amount) || 0;

                    const originalAmount = amount + concession; // Original amount before concession

                    const balance = amount - paid;

                    const status = balance <= 0 ? 'Paid' : paid > 0 ? 'Partially Paid' : 'Pending';

                    const concessionReason = a.concession_reason || a.remark || '';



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

                            <span>Total Balance Due</span>

                            <span class="${totalBalance > 0 ? 'text-danger' : 'text-success'}"><strong>${Utils.formatCurrency(totalBalance)}</strong></span>

                        </div>

                    </div>

                </div>

            `;



            document.getElementById('breakdownModalBody').innerHTML = html;

            document.getElementById('breakdownModal').classList.add('active');

        } catch (error) {

            console.error('Failed to load fee breakdown:', error);
            Utils.showToast('Failed to load fee breakdown. ' + (error.data?.detail || 'Please try again.'), 'danger');

        }

    },



    closeBreakdownModal() {

        document.getElementById('breakdownModal').classList.remove('active');

    },



    updateFinalAmount() {

        const original = parseFloat(document.getElementById('assignmentOriginalAmount').value) || 0;

        const concession = parseFloat(document.getElementById('assignmentConcession').value) || 0;

        const final = Math.max(0, original - concession);

        document.getElementById('assignmentFinalAmount').value = final;

    },



    async saveAssignment() {

        const form = document.getElementById('assignmentForm');

        if (!form.checkValidity()) {

            form.reportValidity();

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

            await Api.post('/fees/fee-assignments/', data);

            Utils.showToast('Fee assigned successfully', 'success');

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



    async openAssignmentModal(studentId = null, studentName = null) {
        const modal = document.getElementById('assignmentModal');
        const studentSelect = document.getElementById('assignmentStudent');
        const structureSelect = document.getElementById('assignmentStructure');

        // Reset form
        document.getElementById('assignmentForm').reset();
        document.getElementById('assignmentOriginalAmount').value = '';
        document.getElementById('assignmentFinalAmount').value = '';

        // Populate students dropdown
        studentSelect.innerHTML = '<option value="">Select Student</option>';
        if (this.state.students && this.state.students.length > 0) {
            this.state.students.forEach(student => {
                const option = document.createElement('option');
                option.value = student.id;
                option.textContent = `${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')} (${Utils.escapeHtml(student.student_id || student.roll_number || '')})`;
                studentSelect.appendChild(option);
            });
        }

        // Pre-select student if provided
        if (studentId) {
            studentSelect.value = studentId;
            studentSelect.disabled = true;
        } else {
            studentSelect.disabled = false;
        }

        // Populate fee structures dropdown
        try {
            const response = await Api.get('/fees/fee-structures/');
            this.state.feeStructures = response.results || response;

            structureSelect.innerHTML = '<option value="">Select Structure</option>';
            this.state.feeStructures.forEach(struct => {
                const option = document.createElement('option');
                option.value = struct.id;
                option.textContent = `${Utils.escapeHtml(struct.component_name || struct.fee_component?.name || 'Fee')} - ${Utils.formatCurrency(struct.amount)} (${Utils.escapeHtml(struct.program_name || struct.program?.name || '')} - Year ${(struct.year_number)})`;
                // Store amount in data attribute for easy access
                option.dataset.amount = struct.amount || 0;
                structureSelect.appendChild(option);
            });
        } catch (error) {
            console.error('Failed to load fee structures:', error);
            Utils.showToast('Failed to load fee structures', 'danger');
        }

        // Show modal
        modal.classList.add('active');
    },



    closeAssignmentModal() {

        document.getElementById('assignmentModal').classList.remove('active');

        document.getElementById('assignmentForm').reset();

        document.getElementById('assignmentOriginalAmount').value = '';

        document.getElementById('assignmentFinalAmount').value = '';

    }

};

