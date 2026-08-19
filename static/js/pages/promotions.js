const Promotions = {

    state: {

        academicYears: [],

        departments: [],

        programs: [],

        years: [],

        students: [],

        approvals: [],

        history: [],

        selectedAcademicYear: null,

        selectedDepartment: null,

        selectedProgram: null,

        selectedFromYear: null,

        selectedToYear: null,

        userRole: null,

        page: 1,

        studentsPage: 1,

        studentsPageSize: 10,

        scienceDepartmentId: null,

        languageFilter: '',

        approvalLanguageFilter: '',

        historyLanguageFilter: ''

    },



    init() {

        if (!Auth.requireAuth()) return;



        this.state.userRole = Auth.getRole();



        // Only admin/super admin/principal can process, all can view

        if (!['super_admin', 'admin_staff', 'principal', 'hod'].includes(this.state.userRole)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        this.bindEvents();

        this.loadInitialFilters();

    },



    bindEvents() {

        // Tab switching

        document.querySelectorAll('.tab-btn').forEach(btn => {

            btn.addEventListener('click', (e) => {

                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));

                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

                e.target.classList.add('active');

                document.getElementById(e.target.dataset.tab).classList.add('active');



                // Load data for approval/history tabs

                if (e.target.dataset.tab === 'approvalTab') {

                    this.loadApprovals();

                } else if (e.target.dataset.tab === 'historyTab') {

                    this.loadHistory();

                }

            });

        });



        // Process tab filters

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {

            this.state.selectedAcademicYear = e.target.value || null;

            this.state.selectedDepartment = null;

            this.state.selectedProgram = null;

            this.state.selectedFromYear = null;

            this.state.selectedToYear = null;

            this.resetProgramFilters();

        });



        document.getElementById('departmentFilter').addEventListener('change', (e) => {

            this.state.selectedDepartment = e.target.value || null;

            this.state.selectedProgram = null;

            this.state.selectedFromYear = null;

            this.state.selectedToYear = null;

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('fromSemesterFilter').innerHTML = '<option value="">From Year</option>';

            document.getElementById('toSemesterFilter').innerHTML = '<option value="">To Year</option>';



            if (e.target.value) {

                this.loadPrograms(e.target.value);

            } else {

                document.getElementById('programFilter').disabled = true;

                document.getElementById('fromSemesterFilter').disabled = true;

                document.getElementById('toSemesterFilter').disabled = true;

            }

            document.getElementById('studentsCard').style.display = 'none';

        });



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.selectedProgram = e.target.value || null;

            this.state.selectedFromYear = null;

            this.state.selectedToYear = null;

            document.getElementById('fromSemesterFilter').value = '';

            document.getElementById('toSemesterFilter').value = '';



            if (e.target.value) {

                this.loadSemesters(e.target.value);

            } else {

                document.getElementById('fromSemesterFilter').disabled = true;

                document.getElementById('toSemesterFilter').disabled = true;

                document.getElementById('fromSemesterFilter').innerHTML = '<option value="">From Year</option>';

                document.getElementById('toSemesterFilter').innerHTML = '<option value="">To Year</option>';

            }

            document.getElementById('studentsCard').style.display = 'none';

        });



        document.getElementById('fromSemesterFilter').addEventListener('change', (e) => {

            this.state.selectedFromYear = e.target.value || null;

            this.state.selectedToYear = null;

            document.getElementById('toSemesterFilter').value = '';



            if (e.target.value) {

                this.populateToYear(e.target.value);

            } else {

                document.getElementById('toSemesterFilter').innerHTML = '<option value="">To Year</option>';

                document.getElementById('toSemesterFilter').disabled = true;

            }

            document.getElementById('studentsCard').style.display = 'none';

        });



        document.getElementById('toSemesterFilter').addEventListener('change', (e) => {

            this.state.selectedToYear = e.target.value || null;

        });



        document.getElementById('loadStudentsBtn').addEventListener('click', () => this.loadStudents());

        document.getElementById('submitPromotionsBtn').addEventListener('click', () => this.submitPromotions());



        // Pagination event handlers

        document.getElementById('prevPageBtn').addEventListener('click', () => {

            if (this.state.studentsPage > 1) {

                this.state.studentsPage--;

                this.renderStudentsTable();

            }

        });

        document.getElementById('nextPageBtn').addEventListener('click', () => {

            const totalPages = Math.ceil(this.state.students.length / this.state.studentsPageSize);

            if (this.state.studentsPage < totalPages) {

                this.state.studentsPage++;

                this.renderStudentsTable();

            }

        });



        document.getElementById('languageFilter').addEventListener('change', (e) => {

            this.state.languageFilter = e.target.value;

            this.loadStudents();

        });



        // Select all checkbox

        document.getElementById('selectAllCheckbox').addEventListener('change', (e) => {

            document.querySelectorAll('#studentsTableBody input[type="checkbox"]').forEach(cb => {

                cb.checked = e.target.checked;

            });

        });



        // Approval tab

        document.getElementById('approvalDepartmentFilter').addEventListener('change', (e) => {

            // Reload approvals when department changes

            this.loadApprovals();

        });

        document.getElementById('approvalStatusFilter').addEventListener('change', () => this.loadApprovals());

        document.getElementById('loadApprovalsBtn').addEventListener('click', () => this.loadApprovals());

        document.getElementById('approvalLanguageFilter').addEventListener('change', () => this.loadApprovals());

        document.getElementById('approveSelectedBtn').addEventListener('click', () => this.approveSelected());

        document.getElementById('approvalHeaderCheckbox').addEventListener('change', (e) => {

            document.querySelectorAll('#approvalsTableBody input[type="checkbox"]').forEach(cb => {

                cb.checked = e.target.checked;

            });

        });



        // History tab

        document.getElementById('loadHistoryBtn').addEventListener('click', () => this.loadHistory());

        document.getElementById('historyLanguageFilter').addEventListener('change', () => this.loadHistory());

    },



    resetProgramFilters() {

        document.getElementById('departmentFilter').value = '';

        document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

        document.getElementById('programFilter').disabled = true;

        document.getElementById('fromSemesterFilter').innerHTML = '<option value="">From Year</option>';

        document.getElementById('fromSemesterFilter').disabled = true;

        document.getElementById('toSemesterFilter').innerHTML = '<option value="">To Year</option>';

        document.getElementById('toSemesterFilter').disabled = true;

        document.getElementById('studentsCard').style.display = 'none';

    },



    async loadInitialFilters() {

        try {

            // Load Academic Years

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



            // Load Departments

            const deptResponse = await Api.get('/academic/departments/');

            this.state.departments = deptResponse.results || deptResponse;

            // Find Science department
            const scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
            if (scienceDept) {
                this.state.scienceDepartmentId = scienceDept.id;
                this.state.selectedDepartment = scienceDept.id;
            }



            // Populate department filters for all tabs

            ['departmentFilter', 'approvalDepartmentFilter', 'historyDepartmentFilter'].forEach(id => {

                const select = document.getElementById(id);

                if (select) {

                    select.innerHTML = '<option value="">All Departments</option>';

                    this.state.departments.forEach(dept => {

                        const option = document.createElement('option');

                        option.value = dept.id;

                        option.textContent = Utils.escapeHtml(dept.name);

                        select.appendChild(option);

                    });

                    // Set Science as default for main department filter
                    if (id === 'departmentFilter' && scienceDept) {
                        select.value = scienceDept.id;
                    }

                }

            });

        } catch (error) {

            console.error('Failed to load filters:', error);

            Utils.showToast('Failed to load filters', 'danger');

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

            this.state.years = response.results || response;

            const fromSelect = document.getElementById('fromSemesterFilter');

            fromSelect.innerHTML = '<option value="">From Year</option>';

            this.state.years.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = `Year ${Utils.escapeHtml((sem.year_number) || '')} - ${Utils.escapeHtml(sem.academic_year_name || '')}`;

                fromSelect.appendChild(option);

            });

            fromSelect.disabled = false;

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    populateToYear(fromYearId) {

        const fromYear = this.state.years.find(s => String(s.id) === String(fromYearId));

        if (!fromYear) return;



        const fromNumber = parseInt(fromYear.year_number || 0);

        const toSelect = document.getElementById('toSemesterFilter');

        toSelect.innerHTML = '<option value="">To Year</option>';



        this.state.years.forEach(sem => {

            const toNumber = parseInt(sem.year_number || (sem.year_number) || 0);

            // Allow selecting any Year with higher number, not just next one
            if (toNumber > fromNumber) {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = `Year ${Utils.escapeHtml((sem.year_number) || '')} - ${Utils.escapeHtml(sem.academic_year_name || '')}`;

                toSelect.appendChild(option);

            }

        });



        toSelect.disabled = false;

    },



    async loadStudents() {

        if (!this.state.selectedFromYear) {

            Utils.showToast('Please select from year', 'warning');

            return;

        }



        const tbody = document.getElementById('studentsTableBody');

        tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">Loading students...</td></tr>';

        document.getElementById('studentsCard').style.display = 'block';



        try {

            const response = await Api.get('/student/students/', {

                current_year: this.state.selectedFromYear,

                is_active: true,

                language: this.state.languageFilter,

                page_size: 1000 // Load all students at once for promotion

            });

            this.state.students = response.results || response;

            this.state.studentsPage = 1; // Reset to first page when loading new data



            this.renderStudentsTable();

        } catch (error) {

            console.error('Failed to load students:', error);

            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-danger">Failed to load students</td></tr>';

        }

    },



    renderStudentsTable() {

        const tbody = document.getElementById('studentsTableBody');



        if (!this.state.students || this.state.students.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No students found</td></tr>';

            this.updatePaginationControls();

            return;

        }



        // Calculate pagination

        const totalPages = Math.ceil(this.state.students.length / this.state.studentsPageSize);

        const startIndex = (this.state.studentsPage - 1) * this.state.studentsPageSize;

        const endIndex = Math.min(startIndex + this.state.studentsPageSize, this.state.students.length);

        const paginatedStudents = this.state.students.slice(startIndex, endIndex);



        tbody.innerHTML = paginatedStudents.map(student => {
            const currentPct = student.current_percentage;
            const currentPctValue = currentPct === null || currentPct === undefined || currentPct === '' ? null : Number(currentPct);

            // Fee status badge
            const feeStatus = student.fee_status || 'paid';
            const pendingAmount = student.pending_fee_amount || 0;
            let feeBadge = '';

            if (feeStatus === 'paid') {
                feeBadge = '<span class="badge" style="background: #10b981; color: white;">Paid</span>';
            } else if (feeStatus === 'partial') {
                feeBadge = `<span class="badge" style="background: #f59e0b; color: white;">Partial: ₹${pendingAmount.toFixed(0)}</span>`;
            } else if (pendingAmount === 0 || pendingAmount === null || pendingAmount === undefined) {
                // No fee assigned
                feeBadge = '<span class="badge" style="background: #6b7280; color: white;">Not Assigned</span>';
            } else {
                feeBadge = `<span class="badge" style="background: #ef4444; color: white;">Pending: ₹${pendingAmount.toFixed(0)}</span>`;
            }

            // Graduating indicator
            const graduatingIcon = student.is_final_year && pendingAmount > 0
                ? ' <i class="fas fa-graduation-cap" style="color: #ef4444;" title="Graduating with pending fees"></i>'
                : '';

            return `

            <tr>

                <td><input type="checkbox" class="student-checkbox" data-student-id="${student.id}" data-student-name="${student.first_name || ''} ${student.last_name || ''}"></td>

                <td>${Utils.escapeHtml(student.roll_number || student.student_id || '-')}${graduatingIcon}</td>

                <td>${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}</td>

                <td>${Number.isFinite(currentPctValue) ? currentPctValue.toFixed(1) + '%' : '-'}</td>

                <td>${feeBadge}</td>

                <td>

                    <select class="promotion-status-select" data-student-id="${student.id}">

                        <option value="promoted" class="promo-select-promoted">Promoted</option>

                        <option value="detained" class="promo-select-detained">Not Promoted</option>

                    </select>

                </td>

                <td>

                    <input type="text" class="form-control" data-student-id="${student.id}" placeholder="Optional remarks" style="font-size: 13px; padding: 6px 10px;">

                </td>

            </tr>

        `;
        }).join('');



        this.updatePaginationControls();

    },



    updatePaginationControls() {

        const totalStudents = this.state.students.length;

        const totalPages = Math.ceil(totalStudents / this.state.studentsPageSize);

        const currentPage = this.state.studentsPage;

        const startIndex = (currentPage - 1) * this.state.studentsPageSize + 1;

        const endIndex = Math.min(currentPage * this.state.studentsPageSize, totalStudents);



        // Update pagination info

        const paginationInfo = document.getElementById('studentsPaginationInfo');

        if (totalStudents === 0) {

            paginationInfo.textContent = 'No students found';

        } else {

            paginationInfo.textContent = `Showing ${startIndex}-${endIndex} of ${totalStudents} students`;

        }



        // Update pagination text

        document.getElementById('paginationText').textContent = `Page ${currentPage} of ${totalPages}`;



        // Update button states

        document.getElementById('prevPageBtn').disabled = currentPage <= 1;

        document.getElementById('nextPageBtn').disabled = currentPage >= totalPages || totalPages === 0;

    },



    async submitPromotions() {

        if (!this.state.selectedFromYear || !this.state.selectedToYear) {

            Utils.showToast('Please select from and to years', 'warning');

            return;

        }



        const selectedCheckboxes = document.querySelectorAll('.student-checkbox:checked');

        if (selectedCheckboxes.length === 0) {

            Utils.showToast('Please select at least one student', 'warning');

            return;

        }

        // Frontend validation - only check for pending fees (results are not required)
        const studentsWithPendingFees = [];

        selectedCheckboxes.forEach(cb => {
            const studentId = cb.dataset.studentId;
            const student = this.state.students.find(s => String(s.id) === String(studentId));

            if (student) {
                // Check for pending fees only
                const feeStatus = student.fee_status;
                if (feeStatus && feeStatus !== 'paid') {
                    const pendingAmount = student.pending_fee_amount || 0;
                    // Only include if there's actually a pending amount > 0
                    if (pendingAmount > 0) {
                        studentsWithPendingFees.push(`${student.first_name} ${student.last_name} (${student.student_id || studentId}) - ₹${pendingAmount.toFixed(0)}`);
                    } else {
                        // Show "Not Assigned" for students with no fee assignment
                        studentsWithPendingFees.push(`${student.first_name} ${student.last_name} (${student.student_id || studentId}) - Not Assigned`);
                    }
                }
            }
        });

        // Show error if students have pending fees
        if (studentsWithPendingFees.length > 0) {
            this.showPendingFeesErrorPopup(studentsWithPendingFees);
            return;
        }



        const promotions = [];

        selectedCheckboxes.forEach(cb => {

            const studentId = cb.dataset.studentId;

            const statusSelect = document.querySelector(`.promotion-status-select[data-student-id="${studentId}"]`);

            const remarksInput = document.querySelector(`input[data-student-id="${studentId}"]`);



            promotions.push({

                student_id: studentId,

                promotion_status: statusSelect.value,

                remarks: remarksInput.value || ''

            });

        });



        // Calculate fee summary for confirmation
        let selectedWithPendingFees = 0;
        let totalPendingAmount = 0;
        let graduatingWithPending = 0;

        promotions.forEach(p => {
            const student = this.state.students.find(s => String(s.id) === String(p.student_id));
            if (student) {
                if (student.fee_status && student.fee_status !== 'paid') {
                    selectedWithPendingFees++;
                    totalPendingAmount += student.pending_fee_amount || 0;
                }
                if (student.is_final_year && student.pending_fee_amount > 0) {
                    graduatingWithPending++;
                }
            }
        });

        let confirmMessage = `Submit promotions for ${promotions.length} student(s)?`;
        if (selectedWithPendingFees > 0) {
            confirmMessage += `\n\n⚠️ ${selectedWithPendingFees} student(s) have pending fees totaling ₹${totalPendingAmount.toFixed(0)}.`;
            confirmMessage += `\nThese fees will be carried forward to the next year.`;
        }
        if (graduatingWithPending > 0) {
            confirmMessage += `\n\n🎓 ${graduatingWithPending} graduating student(s) with pending fees will receive alerts.`;
        }

        const confirmed = await Utils.confirm(confirmMessage);

        if (!confirmed) return;



        const btn = document.getElementById('submitPromotionsBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';



        try {

            await Api.post('/result/promotions/process/', {

                from_course_year_id: this.state.selectedFromYear,

                to_course_year_id: this.state.selectedToYear,

                academic_year_id: this.state.selectedAcademicYear,

                students: promotions

            });



            // Show detailed result popup
            this.showPromotionResultPopup(promotions);

            // Move to the Approval Queue so the next step is obvious
            const approvalTabBtn = document.querySelector('.tab-btn[data-tab="approvalTab"]');
            if (approvalTabBtn) approvalTabBtn.click();

            document.getElementById('studentsCard').style.display = 'none';

            document.getElementById('fromSemesterFilter').value = '';

            document.getElementById('toSemesterFilter').value = '';

            document.getElementById('toSemesterFilter').innerHTML = '<option value="">To Year</option>';

            document.getElementById('toSemesterFilter').disabled = true;

        } catch (error) {

            Utils.showToast('Failed to submit promotions. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-check"></i> <span>Submit Promotions</span>';

        }

    },



    async loadApprovals() {

        const tbody = document.getElementById('approvalsTableBody');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading approvals...</td></tr>';

        document.getElementById('approvalsCard').style.display = 'block';

        document.getElementById('noApprovals').style.display = 'none';



        try {

            const params = { status: 'pending' };

            const deptFilter = document.getElementById('approvalDepartmentFilter').value;

            if (deptFilter) params.department = deptFilter;

            if (this.state.approvalLanguageFilter) params.language = this.state.approvalLanguageFilter;



            const response = await Api.get('/result/promotions/', params);

            this.state.approvals = response.results || response;



            this.renderApprovalsTable();

        } catch (error) {

            console.error('Failed to load approvals:', error);

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load approvals</td></tr>';

        }

    },



    renderApprovalsTable() {

        const tbody = document.getElementById('approvalsTableBody');

        const card = document.getElementById('approvalsCard');

        const noData = document.getElementById('noApprovals');



        if (!this.state.approvals || this.state.approvals.length === 0) {

            card.style.display = 'none';

            noData.style.display = 'flex';

            return;

        }



        card.style.display = 'block';

        noData.style.display = 'none';



        tbody.innerHTML = this.state.approvals.map(promo => {

            return `

                <tr>

                    <td><input type="checkbox" class="approval-checkbox" data-promotion-id="${promo.id}"></td>

                    <td>${Utils.escapeHtml(promo.student_id || '-')}</td>

                    <td>${Utils.escapeHtml(promo.student_name || '-')}</td>

                    <td>${Utils.escapeHtml(promo.from_year_name || '-')}</td>

                    <td>${Utils.escapeHtml(promo.to_year_name || '-')}</td>

                    <td>${Utils.getStatusBadge(promo.promotion_status)}</td>

                    <td>${promo.created_at ? Utils.formatDate(promo.created_at) : '-'}</td>

                </tr>

            `;

        }).join('');

    },



    async approveSelected() {

        const selectedCheckboxes = document.querySelectorAll('.approval-checkbox:checked');

        if (selectedCheckboxes.length === 0) {

            Utils.showToast('Please select at least one promotion to approve', 'warning');

            return;

        }



        const promotionIds = Array.from(selectedCheckboxes).map(cb => cb.dataset.promotionId);



        const confirmed = await Utils.confirm(`Approve ${promotionIds.length} promotions?`);

        if (!confirmed) return;



        const btn = document.getElementById('approveSelectedBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Approving...';



        try {

            await Api.post('/result/promotions/approve/', { promotion_ids: promotionIds });

            Utils.showToast('Promotions approved successfully', 'success');

            this.loadApprovals();

        } catch (error) {

            Utils.showToast('Failed to approve promotions. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-check"></i> <span>Approve Selected</span>';

        }

    },



    async loadHistory() {

        const tbody = document.getElementById('historyTableBody');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading history...</td></tr>';

        document.getElementById('historyCard').style.display = 'block';

        document.getElementById('noHistory').style.display = 'none';



        try {

            const params = { page: this.state.page };

            const deptFilter = document.getElementById('historyDepartmentFilter').value;

            const statusFilter = document.getElementById('historyStatusFilter').value;

            const fromDate = document.getElementById('historyFromDate').value;

            const toDate = document.getElementById('historyToDate').value;



            if (deptFilter) params.department = deptFilter;

            if (statusFilter) params.promotion_status = statusFilter;

            if (fromDate) params.from_date = fromDate;

            if (toDate) params.to_date = toDate;

            if (this.state.historyLanguageFilter) params.language = this.state.historyLanguageFilter;



            const response = await Api.get('/result/promotions/', params);

            this.state.history = response.results || response;



            this.renderHistoryTable();

            Utils.renderPagination('historyPagination', response.page || 1, response.total_pages || 1, 'Promotions.goToPage');

        } catch (error) {

            console.error('Failed to load history:', error);

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger">Failed to load history</td></tr>';

        }

    },



    renderHistoryTable() {

        const tbody = document.getElementById('historyTableBody');

        const card = document.getElementById('historyCard');

        const noData = document.getElementById('noHistory');



        if (!this.state.history || this.state.history.length === 0) {

            card.style.display = 'none';

            noData.style.display = 'flex';

            return;

        }



        card.style.display = 'block';

        noData.style.display = 'none';



        tbody.innerHTML = this.state.history.map(promo => {

            return `

                <tr>

                    <td>${Utils.escapeHtml(promo.student_id || '-')}</td>

                    <td>${Utils.escapeHtml(promo.student_name || '-')}</td>

                    <td>${Utils.escapeHtml(promo.from_year_name || '-')}</td>

                    <td>${Utils.escapeHtml(promo.to_year_name || '-')}</td>

                    <td>${Utils.getStatusBadge(promo.promotion_status)}</td>

                    <td>${Utils.escapeHtml(promo.approved_by_name || '-')}</td>

                    <td>${promo.created_at ? Utils.formatDate(promo.created_at) : '-'}</td>

                </tr>

            `;

        }).join('');

    },



    goToPage(page) {

        this.state.page = page;

        this.loadHistory();

    },



    showPromotionResultPopup(promotions) {
        const promoted = promotions.filter(p => p.promotion_status === 'promoted');
        const notPromoted = promotions.filter(p => p.promotion_status === 'detained' || p.promotion_status === 'detained');

        if (notPromoted.length === 0) {
            Utils.showPopup(
                'All Students Promoted!',
                `${promoted.length} student(s) have been successfully promoted.`,
                null,
                'success'
            );
        } else {
            // Build details for not promoted students
            const detailsList = [];
            notPromoted.forEach(p => {
                const student = this.state.students.find(s => String(s.id) === String(p.student_id));
                if (student) {
                    const studentName = `${student.first_name || ''} ${student.last_name || ''}`.trim();
                    const rollNo = student.roll_number || student.student_id || '-';
                    const remarks = p.remarks ? ` (${p.remarks})` : '';
                    const currentPct = student.current_percentage !== null && student.current_percentage !== undefined
                        ? Number(student.current_percentage).toFixed(1) + '%'
                        : '-';
                    detailsList.push(`<strong>${rollNo}</strong> - ${studentName}${remarks} (Percentage: ${currentPct})`);
                }
            });

            Utils.showPopup(
                'Promotion Results',
                `${promoted.length} promoted, ${notPromoted.length} not promoted.`,
                detailsList,
                'warning'
            );
        }
    },



    showPendingFeesErrorPopup(studentsWithPendingFees) {
        const displayList = studentsWithPendingFees.slice(0, 10);
        let message = 'The following students have pending fee balance:';

        Utils.showPopup(
            'Cannot Promote Students',
            message,
            displayList,
            'danger'
        );
    }

};

