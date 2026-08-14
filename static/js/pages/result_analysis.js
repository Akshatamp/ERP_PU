const ResultAnalysis = {

    state: {

        academicYears: [],

        departments: [],

        programs: [],

        semesters: [],

        selectedAcademicYear: null,

        selectedDepartment: null,

        selectedProgram: null,

        selectedSemester: null,

        languageFilter: '',

        analysisData: null,

        chartInstances: {},

        scienceDepartmentId: null

    },



    init() {

        if (!Auth.requireAuth()) return;



        // Only management roles can access

        const role = Auth.getRole();

        const allowedRoles = ['super_admin', 'principal', 'hod', 'admin_staff'];

        if (!allowedRoles.includes(role)) {

            Utils.showToast('Access denied', 'danger');

            window.location.href = '/dashboard/';

            return;

        }



        this.bindEvents();

        this.loadInitialFilters();

    },



    bindEvents() {

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {

            this.state.selectedAcademicYear = e.target.value || null;

            this.state.selectedDepartment = null;

            this.state.selectedProgram = null;

            this.state.selectedYear = null;

            document.getElementById('departmentFilter').value = '';

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('programFilter').disabled = true;

            document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

            document.getElementById('yearFilter').disabled = true;

            this.hideAnalysis();

        });



        document.getElementById('departmentFilter').addEventListener('change', (e) => {

            this.state.selectedDepartment = e.target.value || null;

            this.state.selectedProgram = null;

            this.state.selectedYear = null;

            document.getElementById('programFilter').innerHTML = '<option value="">Program</option>';

            document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';



            if (e.target.value) {

                this.loadPrograms(e.target.value);

            } else {

                document.getElementById('programFilter').disabled = true;

                document.getElementById('yearFilter').disabled = true;

            }

            this.hideAnalysis();

        });



        document.getElementById('programFilter').addEventListener('change', (e) => {

            this.state.selectedProgram = e.target.value || null;

            this.state.selectedYear = null;

            document.getElementById('yearFilter').value = '';



            if (e.target.value) {

                this.loadSemesters(e.target.value);

            } else {

                document.getElementById('yearFilter').disabled = true;

                document.getElementById('yearFilter').innerHTML = '<option value="">Year</option>';

            }

            this.hideAnalysis();

        });



        document.getElementById('yearFilter').addEventListener('change', (e) => {

            this.state.selectedYear = e.target.value || null;
            this.state.selectedSemester = e.target.value || null;

        });



        document.getElementById('analyzeBtn').addEventListener('click', () => this.loadAnalysis());

        document.getElementById('languageFilter').addEventListener('change', (e) => {
            this.state.languageFilter = e.target.value || '';
            this.hideAnalysis();
        });

    },



    hideAnalysis() {

        document.getElementById('analysisContent').style.display = 'none';

        document.getElementById('emptyState').style.display = 'flex';

        document.getElementById('loadingState').style.display = 'none';



        // Destroy charts

        Object.values(this.state.chartInstances).forEach(chart => chart?.destroy());

        this.state.chartInstances = {};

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

            const deptSelect = document.getElementById('departmentFilter');

            deptSelect.innerHTML = '<option value="">Department</option>';

            this.state.departments.forEach(dept => {

                const option = document.createElement('option');

                option.value = dept.id;

                option.textContent = Utils.escapeHtml(dept.name);

                deptSelect.appendChild(option);

            });

            // Set Science as default
            if (scienceDept) {
                deptSelect.value = scienceDept.id;
                // Load programs for Science department
                this.loadPrograms(scienceDept.id);
            }



            document.getElementById('emptyState').style.display = 'flex';

        } catch (error) {

            console.error('Failed to load filters:', error);

            Utils.showToast('Failed to load filters', 'danger');

        }

    },



    async loadPrograms(departmentId) {

        try {

            const response = await Api.get('academic/programs/', { department: departmentId });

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

            const response = await Api.get('academic/course-years/', { program: programId });

            this.state.semesters = response.results || response;

            const select = document.getElementById('yearFilter');

            select.innerHTML = '<option value="">Year</option>';

            this.state.semesters.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                // Fixed: show year_number and academic_year_year from serializer
                option.textContent = `Year ${Utils.escapeHtml(sem.year_number || '')} - ${Utils.escapeHtml(sem.academic_year_year || '')}`;

                select.appendChild(option);

            });

            select.disabled = false;

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadAnalysis() {

        if (!this.state.selectedSemester) {

            Utils.showToast('Please select academic year, department, program, and year', 'warning');

            return;

        }



        document.getElementById('emptyState').style.display = 'none';

        document.getElementById('analysisContent').style.display = 'none';

        document.getElementById('loadingState').style.display = 'block';



        try {

            const ayId = this.state.selectedAcademicYear || this.state.semesters.find(s => s.id === this.state.selectedSemester)?.academic_year;

            const response = await Api.get('/reports/result-analysis/', {

                course_semester_id: this.state.selectedSemester,

                academic_year_id: ayId,

                language: this.state.languageFilter

            });



            this.state.analysisData = response;

            this.renderAnalysis();

        } catch (error) {

            console.error('Failed to load analysis:', error);

            Utils.showToast('Failed to load analysis data', 'danger');

            document.getElementById('loadingState').style.display = 'none';

            document.getElementById('emptyState').style.display = 'flex';

        }

    },



    renderAnalysis() {

        const data = this.state.analysisData;

        if (!data) return;



        document.getElementById('loadingState').style.display = 'none';

        document.getElementById('analysisContent').style.display = 'block';



        // Update stats

        const totalStudents = data.total_students || 0;

        const totalResults = data.total_results || 0;

        const passCount = data.pass_count || 0;

        const failCount = data.fail_count || 0;

        const distinctionCount = data.distinction_count || 0;



        document.getElementById('totalStudents').textContent = totalStudents;

        document.getElementById('passCount').textContent = passCount;

        document.getElementById('failCount').textContent = failCount;

        document.getElementById('distinctionCount').textContent = distinctionCount;



        const passPct = totalResults > 0 ? ((passCount / totalResults) * 100).toFixed(1) : 0;

        const failPct = totalResults > 0 ? ((failCount / totalResults) * 100).toFixed(1) : 0;



        document.getElementById('passPercentage').textContent = passPct + '%';

        document.getElementById('failPercentage').textContent = failPct + '%';



        // Build Pass/Fail Chart

        this.buildDoughnutChart('passFailChart', ['Pass', 'Fail'], [passCount, failCount], ['#14B8A6', '#EF4444']);



        // Build Grade Distribution Chart

        const gradeDist = data.grade_distribution || {};

        const gradeLabels = ['O', 'A+', 'A', 'B+', 'B', 'C', 'P', 'F'];

        const gradeData = gradeLabels.map(g => gradeDist[g] || 0);

        const gradeColors = ['#166534', '#22C55E', '#2563EB', '#06B6D4', '#F59E0B', '#F59E0B', '#64748B', '#EF4444'];



        this.buildBarChart('gradeDistributionChart', gradeLabels, gradeData, 'Number of Students', gradeColors);



        // Render Toppers

        this.renderToppers(data.toppers || []);

    },



    buildDoughnutChart(canvasId, labels, data, colors) {

        if (this.state.chartInstances[canvasId]) {

            this.state.chartInstances[canvasId].destroy();

        }



        const ctx = document.getElementById(canvasId)?.getContext('2d');

        if (!ctx) return;



        this.state.chartInstances[canvasId] = new Chart(ctx, {

            type: 'doughnut',

            data: {

                labels,

                datasets: [{

                    data,

                    backgroundColor: colors,

                    borderWidth: 0

                }]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                plugins: {

                    legend: {

                        position: 'bottom',

                        labels: {

                            padding: 20,

                            usePointStyle: true

                        }

                    }

                },

                cutout: '65%'

            }

        });

    },



    buildBarChart(canvasId, labels, data, label, colors) {

        if (this.state.chartInstances[canvasId]) {

            this.state.chartInstances[canvasId].destroy();

        }



        const ctx = document.getElementById(canvasId)?.getContext('2d');

        if (!ctx) return;



        this.state.chartInstances[canvasId] = new Chart(ctx, {

            type: 'bar',

            data: {

                labels,

                datasets: [{

                    label,

                    data,

                    backgroundColor: colors,

                    borderRadius: 6,

                    borderSkipped: false

                }]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                scales: {

                    y: {

                        beginAtZero: true,

                        grid: { color: '#f0f0f0' },

                        ticks: { stepSize: 1 }

                    },

                    x: { grid: { display: false } }

                },

                plugins: {

                    legend: { display: false }

                }

            }

        });

    },



    renderToppers(toppers) {

        const list = document.getElementById('toppersList');



        if (!toppers || toppers.length === 0) {

            list.innerHTML = '<li class="custom-list-item"><span class="text-secondary">No toppers data available</span></li>';

            return;

        }



        list.innerHTML = toppers.map((topper, idx) => {

            const student = topper.student_details || topper;

            return `

                <li class="custom-list-item">

                    <div class="custom-list-item-left">

                        <span class="custom-list-item-title">

                            <span style="display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 24px; background: var(--primary); color: white; border-radius: 50%; font-size: 12px; font-weight: bold; margin-right: 8px;">#${idx + 1}</span>

                            ${Utils.escapeHtml(student.first_name || '')} ${Utils.escapeHtml(student.last_name || '')}

                        </span>

                        <span class="custom-list-item-sub">

                            ${Utils.escapeHtml(student.roll_number || student.student_id || '')} | ${Utils.escapeHtml(topper.program_name || '')}

                        </span>

                    </div>

                    <div class="custom-list-item-right">

                        <strong style="font-size: 16px; color: var(--primary);">${topper.sgpa ? topper.sgpa.toFixed(2) : '0.00'}</strong>

                        <span style="font-size: 12px; color: var(--text-secondary);">SGPA</span>

                    </div>

                </li>

            `;

        }).join('');

    }

};

