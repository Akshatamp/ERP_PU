const StudentForm = {

    state: {

        currentStep: 1,

        totalSteps: 3,

        editId: null,

        departments: [],

        programs: [],

        semesters: [],

        sections: [],

        academicYears: []

    },



    // Helper function to safely set element values

    safeSetValue(elementId, value) {

        const element = document.getElementById(elementId);

        if (element) {

            element.value = value || '';

        } else {

            console.warn(`Element with id "${elementId}" not found`);

        }

    },



    // Helper function to safely set element text

    safeSetText(elementId, text) {

        const element = document.getElementById(elementId);

        if (element) {

            element.textContent = text || '';

        } else {

            console.warn(`Element with id "${elementId}" not found`);

        }

    },



    // Helper function to safely get element value

    safeGetValue(elementId) {

        const element = document.getElementById(elementId);

        if (element) {

            return element.value || '';

        } else {

            console.warn(`Element with id "${elementId}" not found`);

            return '';

        }

    },



    async init() {

        if (!Auth.requireAuth()) return;



        this.bindEvents();



        await this.loadDependencies();



        const urlParams = new URLSearchParams(window.location.search);

        const editId = urlParams.get('edit_id');



        if (editId) {

            this.state.editId = editId;

            await this.loadStudentData(editId);

        }

    },



    bindEvents() {

        // Navigation buttons - only attach if element exists

        const nextBtn1 = document.getElementById('nextBtn1');

        const nextBtn2 = document.getElementById('nextBtn2');

        const prevBtn2 = document.getElementById('prevBtn2');

        const prevBtn3 = document.getElementById('prevBtn3');

        const submitBtn = document.getElementById('submitBtn');

        const backToListBtn = document.getElementById('backToListBtn');



        if (nextBtn1) nextBtn1.addEventListener('click', () => this.nextStep(1));

        if (nextBtn2) nextBtn2.addEventListener('click', () => this.nextStep(2));

        if (prevBtn2) prevBtn2.addEventListener('click', () => this.prevStep(2));

        if (prevBtn3) prevBtn3.addEventListener('click', () => this.prevStep(3));

        if (submitBtn) submitBtn.addEventListener('click', () => this.handleSubmit());



        // Back button

        if (backToListBtn) {

            backToListBtn.addEventListener('click', () => {

                window.location.href = '/students/';

            });

        }



        // Dynamic dropdowns

        this.setupDynamicDropdowns();

    },



    setupDynamicDropdowns() {

        // Department change -> Load Programs

        const deptSelect = document.getElementById('department');

        if (!deptSelect) return;



        deptSelect.addEventListener('change', async (e) => {

            const deptId = e.target.value;

            const progSelect = document.getElementById('program');

            const semSelect = document.getElementById('current_year');

            const secSelect = document.getElementById('current_section');



            if (progSelect) progSelect.innerHTML = '<option value="">-- Select Program --</option>';

            if (semSelect) semSelect.innerHTML = '<option value="">-- Select Year --</option>';

            if (secSelect) secSelect.innerHTML = '<option value="">-- Select Year First --</option>';



            if (deptId) {

                if (progSelect) progSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                try {

                    const response = await Api.get(`/academic/programs/?department=${deptId}`);

                    this.state.programs = response.results || response;

                    progSelect.innerHTML = '<option value="">-- Select Program --</option>';

                    this.state.programs.forEach(prog => {

                        const option = document.createElement('option');

                        option.value = prog.id;

                        option.textContent = Utils.escapeHtml(prog.short_name || prog.name);

                        progSelect.appendChild(option);

                    });

                } catch (error) {

                    if (progSelect) progSelect.innerHTML = '<option value="">-- Select Program --</option>';

                }

            }

        });



        // Program change -> Load years

        const progSelect2 = document.getElementById('program');

        if (progSelect2) {

            progSelect2.addEventListener('change', async (e) => {

                const progId = e.target.value;

                const semSelect = document.getElementById('current_year');

                const secSelect = document.getElementById('current_section');



                if (semSelect) semSelect.innerHTML = '<option value="">-- Select Year --</option>';

                if (secSelect) secSelect.innerHTML = '<option value="">-- Select Year First --</option>';



                if (progId && semSelect) {

                    semSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                    try {

                        const response = await Api.get(`/academic/course-years/?program=${progId}`);

                        this.state.semesters = response.results || response;

                        semSelect.innerHTML = '<option value="">-- Select Year --</option>';

                        this.state.semesters.forEach(sem => {

                            const option = document.createElement('option');

                            option.value = sem.id;

                            option.textContent = `Year ${(sem.year_number)} - ${Utils.escapeHtml(sem.name || '')}`;

                            semSelect.appendChild(option);

                        });

                    } catch (error) {

                        if (semSelect) semSelect.innerHTML = '<option value="">-- Select Year --</option>';

                    }

                }

            });

        }



        // Year change -> Load Sections

        const semSelectChange = document.getElementById('current_year');

        if (semSelectChange) {

            semSelectChange.addEventListener('change', async (e) => {

                const semId = e.target.value;

                const secSelect = document.getElementById('current_section');



                if (secSelect) secSelect.innerHTML = '<option value="">-- Select Section --</option>';



                if (semId && secSelect) {

                    secSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                    try {

                        const response = await Api.get(`/academic/sections/?course_semester=${semId}`);

                        this.state.sections = response.results || response;

                        secSelect.innerHTML = '<option value="">-- Select Section --</option>';

                        this.state.sections.forEach(sec => {

                            const option = document.createElement('option');

                            option.value = sec.id;

                            option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;

                            secSelect.appendChild(option);

                        });

                    } catch (error) {

                        if (secSelect) secSelect.innerHTML = '<option value="">-- Select Section --</option>';

                    }

                }

            });

        }

    },



    async loadDependencies() {

        try {

            const [deptResp, yearResp] = await Promise.all([

                Api.get('/academic/departments/'),

                Api.get('/academic/academic-years/')

            ]);



            this.state.departments = deptResp.results || deptResp;

            this.state.academicYears = yearResp.results || yearResp;



            // Populate departments

            const deptSelect = document.getElementById('department');

            if (deptSelect) {

                deptSelect.innerHTML = '<option value="">-- Select Department --</option>';

                this.state.departments.forEach(dept => {

                    const option = document.createElement('option');

                    option.value = dept.id;

                    option.textContent = Utils.escapeHtml(dept.name);

                    deptSelect.appendChild(option);

                });

            }



            // Populate academic years

            const yearSelect = document.getElementById('academic_year');

            if (yearSelect) {

                yearSelect.innerHTML = '<option value="">-- Select Academic Year --</option>';

                this.state.academicYears.forEach(sem => {

                    const option = document.createElement('option');

                    option.value = year.id;

                    option.textContent = Utils.escapeHtml(year.year);

                    yearSelect.appendChild(option);

                });

            }

        } catch (error) {

            console.error('Failed to load dependencies:', error);

        }

    },



    async loadStudentData(editId) {

        try {

            const data = await Api.get(`/student/students/${editId}/`);



            // Populate Step 1: User Info

            // User Information

            this.safeSetValue('email', data.user?.email);

            this.safeSetValue('username', data.user?.username);

            this.safeSetValue('first_name', data.user?.first_name);

            this.safeSetValue('last_name', data.user?.last_name);



            // Student Information

            this.safeSetValue('phone', data.phone);

            this.safeSetValue('date_of_birth', data.date_of_birth);

            this.safeSetValue('gender', data.gender);

            this.safeSetValue('blood_group', data.blood_group);

            this.safeSetValue('category', data.category);

            this.safeSetValue('nationality', data.nationality || 'Indian');

            this.safeSetValue('religion', data.religion);

            this.safeSetValue('address', data.address);



            // Populate Step 2: Academic Info

            this.safeSetValue('student_id', data.student_id);



            // Load department first, then program, then semester, then section

            if (data.department) {

                await this.loadDepartmentForEdit(data);

            }



            this.safeSetValue('admission_date', data.admission_date);

            this.safeSetValue('admission_type', data.admission_type || 'regular');

            this.safeSetValue('academic_year', data.academic_year);



            // Populate Step 3: Parent Info

            if (data.parent_info) {

                const parent = data.parent_info;

                this.safeSetValue('father_name', parent.father_name);

                this.safeSetValue('father_occupation', parent.father_occupation);

                this.safeSetValue('father_phone', parent.father_phone);

                this.safeSetValue('father_email', parent.father_email);

                this.safeSetValue('mother_name', parent.mother_name);

                this.safeSetValue('mother_occupation', parent.mother_occupation);

                this.safeSetValue('mother_phone', parent.mother_phone);

                this.safeSetValue('guardian_name', parent.guardian_name);

                this.safeSetValue('guardian_phone', parent.guardian_phone);

                this.safeSetValue('annual_income', parent.annual_income);

                this.safeSetValue('parent_address', parent.address);

                this.safeSetValue('emergency_contact_name', parent.emergency_contact_name);

                this.safeSetValue('emergency_contact_phone', parent.emergency_contact_phone);

            }



            // Update page title

            this.safeSetText('formTitle', 'Edit Student');

            const passwordGroup = document.getElementById('passwordGroup');

            if (passwordGroup) {

                passwordGroup.style.display = 'none';

            }

        } catch (error) {

            console.error(error);

            console.log(error);



            Utils.showToast('Failed to load student data', 'danger');



            // window.location.href = '/students/';

        }

    },



    async loadDepartmentForEdit(data) {

        // Load programs for the department

        const deptId = data.department;

        try {

            const progResp = await Api.get(`/academic/programs/?department=${deptId}`);

            this.state.programs = progResp.results || progResp;



            const progSelect = document.getElementById('program');

            if (progSelect) {

                progSelect.innerHTML = '<option value="">-- Select Program --</option>';

                this.state.programs.forEach(prog => {

                    const option = document.createElement('option');

                    option.value = prog.id;

                    option.textContent = Utils.escapeHtml(prog.short_name || prog.name);

                    progSelect.appendChild(option);

                });

            }



            // Set department value

            this.safeSetValue('department', deptId);



            // If program exists, load semesters

            if (data.program) {

                await this.loadProgramForEdit(data);

            }

        } catch (error) {

            console.error('Failed to load programs:', error);

        }

    },



    async loadProgramForEdit(data) {

        const progId = data.program;

        try {

            const semResp = await Api.get(`/academic/course-years/?program=${progId}`);

            this.state.semesters = semResp.results || semResp;



            const semSelect = document.getElementById('current_year');

            if (semSelect) {

                semSelect.innerHTML = '<option value="">-- Select Year --</option>';

                this.state.semesters.forEach(sem => {

                    const option = document.createElement('option');

                    option.value = sem.id;

                    option.textContent = `Year ${(sem.year_number)} - ${Utils.escapeHtml(sem.name || '')}`;

                    semSelect.appendChild(option);

                });

            }



            // Set program value

            this.safeSetValue('program', progId);



            // If Year exists, load sections

            if (data.current_year) {

                await this.loadSemesterForEdit(data);

            }

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadSemesterForEdit(data) {

        const semId = data.current_year;

        try {

            const secResp = await Api.get(`/academic/sections/?course_semester=${semId}`);

            this.state.sections = secResp.results || secResp;



            const secSelect = document.getElementById('current_section');

            if (secSelect) {

                secSelect.innerHTML = '<option value="">-- Select Section --</option>';

                this.state.sections.forEach(sec => {

                    const option = document.createElement('option');

                    option.value = sec.id;

                    option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;

                    secSelect.appendChild(option);

                });

            }



            // Set Year value

            this.safeSetValue('current_year', semId);



            // Set section value

            if (data.current_section) {

                this.safeSetValue('current_section', data.current_section);

            }

        } catch (error) {

            console.error('Failed to load sections:', error);

        }

    },



    nextStep(currentStep) {

        const stepPanel = document.getElementById(`step${currentStep}`);

        if (!stepPanel) {

            console.warn(`Step panel with id 'step${currentStep}' not found`);

            return;

        }



        const requiredFields = stepPanel.querySelectorAll('[required]');

        let isValid = true;



        requiredFields.forEach(field => {

            if (!field.value.trim()) {

                isValid = false;

                field.classList.add('is-invalid');

            } else {

                field.classList.remove('is-invalid');

            }

        });



        if (!isValid) {

            Utils.showToast('Please fill in all required fields', 'warning');

            return;

        }



        // Update step indicators

        const currentStepItem = document.querySelector(`.step-item:nth-child(${currentStep})`);

        const nextStepItem = document.querySelector(`.step-item:nth-child(${currentStep + 1})`);

        if (currentStepItem) {

            currentStepItem.classList.remove('active');

            currentStepItem.classList.add('completed');

        }



        // Hide current panel, show next

        stepPanel.classList.remove('active');

        const nextStepPanel = document.getElementById(`step${currentStep + 1}`);

        if (nextStepPanel) {

            nextStepPanel.classList.add('active');

        }

        if (nextStepItem) {

            nextStepItem.classList.add('active');

        }



        // Update button visibility

        this.updateButtonVisibility(currentStep + 1);

    },



    prevStep(currentStep) {

        // Update step indicators

        const currentStepItem = document.querySelector(`.step-item:nth-child(${currentStep})`);

        const prevStepItem = document.querySelector(`.step-item:nth-child(${currentStep - 1})`);

        

        if (currentStepItem) {

            currentStepItem.classList.remove('active');

        }



        // Hide current panel, show previous

        const currentStepPanel = document.getElementById(`step${currentStep}`);

        const prevStepPanel = document.getElementById(`step${currentStep - 1}`);

        

        if (currentStepPanel) {

            currentStepPanel.classList.remove('active');

        }

        if (prevStepPanel) {

            prevStepPanel.classList.add('active');

        }

        if (prevStepItem) {

            prevStepItem.classList.remove('completed');

            prevStepItem.classList.add('active');

        }



        // Update button visibility

        this.updateButtonVisibility(currentStep - 1);

    },



    updateButtonVisibility(step) {

        const buttons = {

            'nextBtn1': step === 1,

            'nextBtn2': step === 2,

            'prevBtn2': step === 2,

            'prevBtn3': step === 3,

            'submitBtn': step === 3

        };



        for (const [btnId, shouldShow] of Object.entries(buttons)) {

            const btn = document.getElementById(btnId);

            if (btn) {

                btn.style.display = shouldShow ? 'inline-flex' : 'none';

            }

        }

    },



    async handleSubmit() {

        const submitBtn = document.getElementById('submitBtn');

        if (!submitBtn) {

            console.error('Submit button not found');

            return;

        }



        const btnText = submitBtn.querySelector('.btn-text');

        if (!btnText) {

            console.error('Submit button text element not found');

            return;

        }



        submitBtn.disabled = true;

        btnText.textContent = 'Submitting...';



        try {

            const formData = {

                user_data: {

                    email: this.safeGetValue('email').trim(),

                    username: this.safeGetValue('username').trim(),

                    first_name: this.safeGetValue('first_name').trim(),

                    last_name: this.safeGetValue('last_name').trim()

                },

                student_id: this.safeGetValue('student_id').trim(),

                department: this.safeGetValue('department') || null,

                program: this.safeGetValue('program') || null,

                current_year: this.safeGetValue('current_year') || null,

                current_section: this.safeGetValue('current_section') || null,

                date_of_birth: this.safeGetValue('date_of_birth'),

                gender: this.safeGetValue('gender'),

                blood_group: this.safeGetValue('blood_group'),

                category: this.safeGetValue('category'),

                nationality: this.safeGetValue('nationality'),

                religion: this.safeGetValue('religion'),

                phone: this.safeGetValue('phone').trim(),

                address: this.safeGetValue('address').trim(),

                admission_date: this.safeGetValue('admission_date'),

                admission_type: this.safeGetValue('admission_type'),

                academic_year: this.safeGetValue('academic_year'),

                parent_info_data: {

                    father_name: this.safeGetValue('father_name').trim(),

                    father_occupation: this.safeGetValue('father_occupation').trim(),

                    father_phone: this.safeGetValue('father_phone').trim(),

                    father_email: this.safeGetValue('father_email').trim(),

                    mother_name: this.safeGetValue('mother_name').trim(),

                    mother_occupation: this.safeGetValue('mother_occupation').trim(),

                    mother_phone: this.safeGetValue('mother_phone').trim(),

                    guardian_name: this.safeGetValue('guardian_name').trim(),

                    guardian_phone: this.safeGetValue('guardian_phone').trim(),

                    annual_income: this.safeGetValue('annual_income') ? parseFloat(this.safeGetValue('annual_income')) : null,

                    address: this.safeGetValue('parent_address').trim(),

                    emergency_contact_name: this.safeGetValue('emergency_contact_name').trim(),

                    emergency_contact_phone: this.safeGetValue('emergency_contact_phone').trim()

                }

            };



            // Only include password if creating new student

            if (!this.state.editId) {

                formData.user_data.password = this.safeGetValue('password');

            }



            if (this.state.editId) {

                await Api.patch(`/student/students/${this.state.editId}/`, formData);

                Utils.showToast('Student updated successfully', 'success');

            } else {

                await Api.post('/student/students/', formData);

                Utils.showToast('Student created successfully', 'success');

            }



            setTimeout(() => {

                window.location.href = '/students/';

            }, 1000);

        } catch (error) {

            Utils.showToast(error.data?.detail || 'Failed to save student', 'danger');

            submitBtn.disabled = false;

            btnText.textContent = 'Submit';

        }

    }

};
