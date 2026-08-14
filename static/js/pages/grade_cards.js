const GradeCards = {

    state: {

        isStudent: false,

        studentId: null,

        academicYears: [],

        departments: [],

        programs: [],

        years: [],

        selectedAcademicYear: null,

        selectedDepartment: null,

        selectedProgram: null,

        selectedYear: null,

        gradeCards: [],

        studentResults: [],

        performanceData: null,

        scienceDepartmentId: null,

        languageFilter: ''

    },



    init() {

        if (!Auth.requireAuth()) return;



        const role = Auth.getRole();

        this.state.isStudent = role === 'student';



        this.bindEvents();

        this.loadInitialData();

    },



    bindEvents() {

        document.getElementById('academicYearFilter').addEventListener('change', async (e) => {

            this.state.selectedAcademicYear = e.target.value || null;

            this.state.selectedProgram = null;

            this.state.selectedYear = null;

            const currentDept = this.state.selectedDepartment;

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('programFilter').disabled = true;

            document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

            document.getElementById('yearFilter').disabled = true;

            document.getElementById('actionButtons').style.display = 'none';

            document.getElementById('studentsCard').style.display = 'none';

            document.getElementById('summaryStats').style.display = 'none';

            document.getElementById('selectedStudentGradeCard').style.display = 'none';

            if (currentDept) {

                await this.loadPrograms(currentDept);

            }

        });



        document.getElementById('departmentFilter').addEventListener('change', async (e) => {

            this.state.selectedDepartment = e.target.value || null;

            this.state.selectedProgram = null;

            this.state.selectedYear = null;

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';



            if (e.target.value) {

                await this.loadPrograms(e.target.value);

            } else {

                document.getElementById('programFilter').disabled = true;

                document.getElementById('yearFilter').disabled = true;

            }

            document.getElementById('actionButtons').style.display = 'none';

            document.getElementById('studentsCard').style.display = 'none';

            document.getElementById('summaryStats').style.display = 'none';

        });



        document.getElementById('programFilter').addEventListener('change', async (e) => {

            this.state.selectedProgram = e.target.value || null;

            this.state.selectedYear = null;

            document.getElementById('yearFilter').value = '';



            if (e.target.value) {

                await this.loadYears(e.target.value);

            } else {

                document.getElementById('yearFilter').disabled = true;

                document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

            }

            document.getElementById('actionButtons').style.display = 'none';

            document.getElementById('studentsCard').style.display = 'none';

            document.getElementById('summaryStats').style.display = 'none';

        });



        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.selectedYear = e.target.value || null;

            if (e.target.value) {

                this.loadStudentsForYear();

            } else {

                document.getElementById('actionButtons').style.display = 'none';

                document.getElementById('studentsCard').style.display = 'none';

                document.getElementById('summaryStats').style.display = 'none';

            }

        });



        document.getElementById('loadStudentsBtn').addEventListener('click', () => {

            if (!this.state.selectedYear) {

                Utils.showToast('Please select academic year, department, program, and year', 'warning');

                return;

            }

            this.loadStudentsForYear();

        });



        document.getElementById('languageFilter').addEventListener('change', (e) => {

            this.state.languageFilter = e.target.value;

            if (this.state.selectedYear) {

                this.loadStudentsForYear();

            }

        });



        document.getElementById('processResultsBtn').addEventListener('click', () => this.processResults());

        document.getElementById('verifyResultsBtn').addEventListener('click', () => this.verifyResults());

        document.getElementById('approveResultsBtn').addEventListener('click', () => this.approveResults());

        document.getElementById('generateGradeCardsBtn').addEventListener('click', () => this.generateGradeCards());

        document.getElementById('publishGradeCardsBtn').addEventListener('click', () => this.publishGradeCards());



        document.getElementById('printBtn').addEventListener('click', () => {

            const container = document.getElementById('gradeCardsContainer');

            const loadingSpinner = container.querySelector('.loading-spinner');

            if (loadingSpinner && loadingSpinner.style.display !== 'none') {

                Utils.showToast('Please wait for grade cards to load', 'warning');

                return;

            }

            document.body.classList.add('printing-grade-card-student');

            window.print();

            setTimeout(() => {

                document.body.classList.remove('printing-grade-card-student');

            }, 1000);

        });



        document.getElementById('gradeCardModalClose').addEventListener('click', () => this.closeModal());

        document.getElementById('closeModalBtn').addEventListener('click', () => this.closeModal());

        document.getElementById('gradeCardModal').addEventListener('click', (e) => {

            if (e.target.id === 'gradeCardModal') this.closeModal();

        });

        document.getElementById('printModalBtn').addEventListener('click', () => {

            document.body.classList.add('printing-grade-card-modal');

            window.print();

            setTimeout(() => {

                document.body.classList.remove('printing-grade-card-modal');

            }, 1000);

        });

    },



    async loadInitialData() {

        if (this.state.isStudent) {

            await this.loadStudentGradeCards();

        } else {

            await this.loadManagementFilters();

        }

    },



    async loadStudentGradeCards() {

        const user = Api.getUser();

        if (!user || !user.student_profile) {

            Utils.showToast('Student profile not found', 'danger');

            return;

        }

        this.state.studentId = user.student_profile.id;

        try {

            const perfResponse = await Api.get(`/result/grade-cards/student-performance/?student_id=${this.state.studentId}`);

            this.state.performanceData = perfResponse;

            if (perfResponse.current_percentage !== undefined && perfResponse.current_percentage !== null) {

                document.getElementById('currentCgpa').textContent = parseFloat(perfResponse.current_percentage).toFixed(2) + '%';

                document.getElementById('totalCredits').textContent = perfResponse.years_completed || 0;

                document.getElementById('cgpaBox').style.display = 'flex';

            }

            const response = await Api.get(`/result/grade-cards/?student=${this.state.studentId}&is_published=true`);

            this.state.gradeCards = response.results || response;

            this.renderStudentGradeCards();

        } catch (error) {

            console.error('Failed to load grade cards:', error);

            document.getElementById('gradeCardsContainer').innerHTML = `

                <div class="error-container">

                    <div class="error-icon">&#9888;</div>

                    <p class="error-message">Failed to load grade cards</p>

                </div>

            `;

        }

    },



    renderStudentGradeCards() {

        const container = document.getElementById('gradeCardsContainer');

        const noGradeCards = document.getElementById('noGradeCards');

        if (!this.state.gradeCards || this.state.gradeCards.length === 0) {

            container.innerHTML = '';

            noGradeCards.style.display = 'flex';

            document.getElementById('printBtn').style.display = 'none';

            return;

        }

        noGradeCards.style.display = 'none';

        document.getElementById('printBtn').style.display = 'inline-flex';

        document.getElementById('studentView').style.display = 'block';

        container.innerHTML = this.state.gradeCards.map(gc => this.renderGradeCardDocument(gc)).join('');

    },



    renderGradeCardDocument(gradeCard, studentInfo = null) {

        const student = studentInfo || gradeCard.student_details || {};

        const results = gradeCard.results || [];

        const hasFailed = results.some(r => r.result === 'F' || r.result === 'FAIL' || !r.is_pass);



        return `

            <div class="gc-document" style="margin-bottom: 40px;">

                <div class="gc-college-header">

                    <h1>PUC College of Science & Commerce</h1>

                    <p>Statement of Grades</p>

                </div>

                <div class="gc-student-info">

                    <div><strong>Name:</strong> ${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}</div>

                    <div><strong>Roll No:</strong> ${Utils.escapeHtml(student.roll_number || student.student_id || '-')}</div>

                    <div><strong>Student ID:</strong> ${Utils.escapeHtml(student.student_id || '-')}</div>

                    <div><strong>Program:</strong> ${Utils.escapeHtml(student.program_name || gradeCard.program_name || '-')}</div>

                    <div><strong>Year:</strong> ${Utils.escapeHtml(gradeCard.year_name || '-')}</div>

                    <div><strong>Academic Year:</strong> ${Utils.escapeHtml(gradeCard.academic_year_name || '-')}</div>

                    ${gradeCard.generated_date ? `<div><strong>Generated Date:</strong> ${Utils.formatDateTime(gradeCard.generated_date)}</div>` : ''}

                </div>

                <table class="gc-table">

                    <thead>

                        <tr>

                            <th>Sl No</th>

                            <th>Subject Code</th>

                            <th>Subject Name</th>

                            <th>Max Marks</th>

                            <th>Internal</th>

                            <th>External</th>

                            <th>Total</th>

                            <th>Grade</th>

                            <th>Result</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${results.map((r, idx) => `

                            <tr>

                                <td>${idx + 1}</td>

                                <td>${Utils.escapeHtml(r.subject_code || '-')}</td>

                                <td>${Utils.escapeHtml(r.subject_name || '-')}</td>

                                <td>${r.max_marks || '-'}</td>

                                <td>${r.internal_marks || '-'}</td>

                                <td>${r.external_marks || '-'}</td>

                                <td>${r.total_marks || '-'}</td>

                                <td class="grade-${(r.grade || '').replace('+', '-plus')}">${Utils.escapeHtml(r.grade || '-')}</td>

                                <td>${r.is_pass ? '<span style="color: green;">PASS</span>' : '<span style="color: red;">FAIL</span>'}</td>

                            </tr>

                        `).join('')}

                    </tbody>

                    <tfoot>

                        <tr>

                            <td colspan="3"><strong>Total</strong></td>

                            <td><strong>${gradeCard.max_marks || 0}</strong></td>

                            <td>-</td>

                            <td>-</td>

                            <td><strong>${gradeCard.total_marks || 0}</strong></td>

                            <td><strong>${Utils.escapeHtml(gradeCard.overall_grade || '-')}</strong></td>

                            <td>-</td>

                        </tr>

                        <tr>

                            <td colspan="3"><strong>Overall Percentage</strong></td>

                            <td colspan="5">-</td>

                            <td><strong>${gradeCard.percentage ? parseFloat(gradeCard.percentage).toFixed(2) + '%' : '-'}</strong></td>

                        </tr>

                    </tfoot>

                </table>

                <div class="gc-result-status ${hasFailed ? 'fail' : 'pass'}">

                    RESULT: ${gradeCard.result_status ? gradeCard.result_status.toUpperCase() : (hasFailed ? 'FAIL' : 'PASS')}

                </div>

                <div style="margin-top: 30px; display: flex; justify-content: space-between; font-size: 12px;">

                    <div>

                        <p style="margin: 0;"><strong>Grade Card ID:</strong> ${gradeCard.id || '-'}</p>

                        <p style="margin: 0;"><strong>Status:</strong> ${gradeCard.is_published ? 'Published' : 'Draft'}</p>

                        <p style="margin: 0;"><strong>Date:</strong> ${gradeCard.generated_date ? Utils.formatDate(gradeCard.generated_date) : '-'}</p>

                    </div>

                    <div style="text-align: right;">

                        <p style="margin: 0;"><strong>Principal</strong></p>

                        <p style="margin: 5px 0 0 0; font-style: italic;">(Signature)</p>

                    </div>

                </div>

            </div>

        `;

    },



    async loadManagementFilters() {

        try {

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

            const deptResponse = await Api.get('/academic/departments/');

            this.state.departments = deptResponse.results || deptResponse;

            // Find Science department
            let scienceDept = this.state.departments.find(dept => dept.code === 'SCI');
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

            });

            document.getElementById('managementView').style.display = 'block';

            if (this.state.selectedAcademicYear && this.state.departments.length > 0) {
                // Use Science department as default, or first department if Science not found
                const defaultDept = scienceDept || this.state.departments[0];
                document.getElementById('departmentFilter').value = defaultDept.id;

                this.state.selectedDepartment = defaultDept.id;

                await this.loadPrograms(defaultDept.id);

            }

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

            if (this.state.programs.length > 0) {

                const firstProg = this.state.programs[0];

                select.value = firstProg.id;

                this.state.selectedProgram = firstProg.id;

                await this.loadYears(firstProg.id);

            }

        } catch (error) {

            console.error('Failed to load programs:', error);

        }

    },



    async loadYears(programId) {

        try {

            // Fixed: use 'program' parameter instead of 'course'
            const response = await Api.get(`/academic/course-years/?program=${programId}`);

            this.state.years = response.results || response;

            const select = document.getElementById('yearFilter');

            select.innerHTML = '<option value="">Year</option>';

            this.state.years.forEach(yr => {

                const option = document.createElement('option');

                option.value = yr.id;

                // Fixed: use academic_year_year from serializer instead of academic_year_name
                option.textContent = `Year ${Utils.escapeHtml(yr.year_number || '')} - ${Utils.escapeHtml(yr.academic_year_year || '')}`;

                select.appendChild(option);

            });

            select.disabled = false;

            if (this.state.years.length > 0) {

                const firstYear = this.state.years[0];

                select.value = firstYear.id;

                this.state.selectedYear = firstYear.id;

                await this.loadStudentsForYear();

            }

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadStudentsForYear() {

        if (!this.state.selectedYear) return;

        const tbody = document.getElementById('studentsTableBody');

        tbody.innerHTML = '<tr><td colspan="5" class="text-center text-secondary">Loading students...</td></tr>';

        document.getElementById('studentsCard').style.display = 'block';

        try {

            const params = {

                course_year: this.state.selectedYear

            };

            if (this.state.languageFilter) params.language = this.state.languageFilter;

            const response = await Api.get('/result/grade-cards/student-results/', params);

            this.state.studentResults = response.results || response;

            this.renderStudentsTable();

            this.updateSummaryStats();

            document.getElementById('actionButtons').style.display = 'flex';

            document.getElementById('summaryStats').style.display = 'grid';

            // Show appropriate action buttons based on result statuses
            this.updateActionButtons();

        } catch (error) {

            console.error('Failed to load students:', error);

            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-danger">Failed to load students</td></tr>';

        }

    },



    updateActionButtons() {

        // Check if there are processed results that need verification
        // This would require fetching result statuses from API

        // For now, show verify button if there are grade cards (implies processing was done)
        const hasGradeCards = this.state.studentResults && this.state.studentResults.some(sr => sr.has_grade_card);

        if (hasGradeCards) {

            document.getElementById('verifyResultsBtn').style.display = 'inline-flex';

        }

    },



    renderStudentsTable() {

        const tbody = document.getElementById('studentsTableBody');

        if (!this.state.studentResults || this.state.studentResults.length === 0) {

            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-secondary">No students found</td></tr>';

            return;

        }

        tbody.innerHTML = this.state.studentResults.map(sr => {

            const student = sr.student_details || {};

            const resultStatus = sr.result_status || 'Pending';

            return `

                <tr style="cursor: pointer;" onclick="GradeCards.viewStudentGradeCard('${sr.id || sr.student_id}')">

                    <td>${Utils.escapeHtml(student.roll_number || student.student_id || '-')}</td>

                    <td>${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}</td>

                    <td><strong>${sr.percentage !== null && sr.percentage !== undefined ? parseFloat(sr.percentage).toFixed(2) + '%' : '-'}</strong></td>

                    <td>${Utils.getStatusBadge(resultStatus.toLowerCase())}</td>

                    <td>

                        ${sr.has_grade_card ? `

                            <button class="btn btn-sm btn-primary" onclick="event.stopPropagation(); GradeCards.viewStudentGradeCard('${sr.id || sr.student_id}')">

                                <i class="fas fa-eye"></i> View

                            </button>

                        ` : `

                            <span class="text-secondary" style="font-size: 13px;">Not Generated</span>

                        `}

                    </td>

                </tr>

            `;

        }).join('');

    },



    updateSummaryStats() {

        const total = this.state.studentResults.length;

        const pass = this.state.studentResults.filter(sr => sr.result_status === 'pass' || sr.result_status === 'PASS').length;

        const fail = this.state.studentResults.filter(sr => sr.result_status === 'fail' || sr.result_status === 'FAIL').length;

        const atkt = this.state.studentResults.filter(sr => sr.result_status === 'compartment' || sr.result_status === 'COMPARTMENT').length;

        const pending = this.state.studentResults.filter(sr => sr.result_status === 'pending' || sr.result_status === 'PENDING' || !sr.result_status).length;

        document.getElementById('totalStudentsStat').textContent = total;

        document.getElementById('passCountStat').textContent = pass;

        document.getElementById('failCountStat').textContent = fail;

        document.getElementById('atktCountStat').textContent = atkt;

        const pendingCountStat = document.getElementById('pendingCountStat');
        if (pendingCountStat) {
            pendingCountStat.textContent = pending;
        }

    },



    async processResults() {

        if (!this.state.selectedYear) {

            Utils.showToast('Please select a year', 'warning');

            return;

        }

        const confirmed = await Utils.confirm('This will process results for all students in the selected year. Continue?');

        if (!confirmed) return;

        const btn = document.getElementById('processResultsBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';

        try {

            await Api.post('/result/results/process/', {

                course_year_id: this.state.selectedYear

            });

            Utils.showToast('Results processed successfully', 'success');

            // Show the verify button after processing
            document.getElementById('verifyResultsBtn').style.display = 'inline-flex';

            await this.loadStudentsForYear();

        } catch (error) {

            Utils.showToast('Failed to process results. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-cogs"></i> <span>Process Results</span>';

        }

    },



    async verifyResults() {

        if (!this.state.selectedYear) {

            Utils.showToast('Please select a year', 'warning');

            return;

        }

        const confirmed = await Utils.confirm('This will verify all processed results for the selected year. Continue?');

        if (!confirmed) return;

        const btn = document.getElementById('verifyResultsBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Verifying...';

        try {

            await Api.post('/result/results/verify/', {

                course_year_id: this.state.selectedYear

            });

            Utils.showToast('Results verified successfully', 'success');

            // Show the approve button after verification
            document.getElementById('approveResultsBtn').style.display = 'inline-flex';

            await this.loadStudentsForYear();

        } catch (error) {

            Utils.showToast('Failed to verify results. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-check-double"></i> <span>Verify Results</span>';

        }

    },



    async approveResults() {

        if (!this.state.selectedYear) {

            Utils.showToast('Please select a year', 'warning');

            return;

        }

        const confirmed = await Utils.confirm('This will approve all verified results and publish them for grade card generation. Continue?');

        if (!confirmed) return;

        const btn = document.getElementById('approveResultsBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Approving...';

        try {

            await Api.post('/result/results/approve/', {

                course_year_id: this.state.selectedYear

            });

            Utils.showToast('Results approved and published successfully', 'success');

            await this.loadStudentsForYear();

        } catch (error) {

            Utils.showToast('Failed to approve results. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-thumbs-up"></i> <span>Approve Results</span>';

        }

    },



    async generateGradeCards() {

        if (!this.state.selectedYear) {

            Utils.showToast('Please select a year', 'warning');

            return;

        }

        const confirmed = await Utils.confirm('This will generate grade cards for all students. Continue?');

        if (!confirmed) return;

        const btn = document.getElementById('generateGradeCardsBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';

        try {

            const ayId = this.state.selectedAcademicYear || this.state.years.find(y => y.id === this.state.selectedYear)?.academic_year;

            await Api.post('/result/grade-cards/generate/', {

                course_year_id: this.state.selectedYear,

                academic_year_id: ayId

            });

            Utils.showToast('Grade cards generated successfully', 'success');

            await this.loadStudentsForYear();

        } catch (error) {

            Utils.showToast('Failed to generate grade cards. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-file-alt"></i> <span>Generate Grade Cards</span>';

        }

    },



    async publishGradeCards() {

        if (!this.state.selectedYear) {

            Utils.showToast('Please select a year', 'warning');

            return;

        }

        const confirmed = await Utils.confirm('This will publish grade cards and make them visible to students. Continue?');

        if (!confirmed) return;

        const btn = document.getElementById('publishGradeCardsBtn');

        btn.disabled = true;

        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Publishing...';

        try {

            await Api.post('/result/grade-cards/publish/', {

                course_year_id: this.state.selectedYear

            });

            Utils.showToast('Grade cards published successfully', 'success');

        } catch (error) {

            Utils.showToast('Failed to publish grade cards. ' + (error.data?.detail || ''), 'danger');

        } finally {

            btn.disabled = false;

            btn.innerHTML = '<i class="fas fa-paper-plane"></i> <span>Publish Grade Cards</span>';

        }

    },



    async viewStudentGradeCard(gradeCardId) {

        try {

            const response = await Api.get(`/result/grade-cards/student-grade-card/?grade_card_id=${gradeCardId}`);

            const gradeCard = response;

            if (!gradeCard) {

                Utils.showToast('Grade card not found', 'danger');

                return;

            }

            document.getElementById('modalStudentName').textContent =

                `${gradeCard.student_details?.first_name || ''} ${gradeCard.student_details?.last_name || ''}`.trim();

            document.getElementById('gradeCardModalBody').innerHTML =

                this.renderGradeCardDocument(gradeCard, gradeCard.student_details);

            document.getElementById('gradeCardModal').classList.add('active');

        } catch (error) {

            console.error('Failed to load grade card:', error);

            Utils.showToast('Failed to load grade card. ' + (error.data?.error || error.message || ''), 'danger');

        }

    },



    closeModal() {

        document.getElementById('gradeCardModal').classList.remove('active');

    }

};
