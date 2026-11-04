const StudentForm = {

    state: {

        currentStep: 1,

        totalSteps: 3,

        editId: null,

        originalEmail: null, // Store original email for editing

        originalUsername: null, // Store original username for editing

        departments: [],

        programs: [],

        semesters: [],

        sections: [],

        academicYears: [],

        promotionLocked: false,

        fullyLocked: false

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

        // Set max date for DOB and other past dates
        Utils.setMaxDateForPastDates();

        this.bindEvents();



        await this.loadDependencies();



        // Set admission date max to today
        this.setAdmissionDateMax();



        const urlParams = new URLSearchParams(window.location.search);

        const editId = urlParams.get('edit_id');



        if (editId) {

            this.state.editId = editId;

            // Elective registration only happens at creation - hide it in edit mode
            const electiveGroup = document.getElementById('electiveFormGroup');
            if (electiveGroup) electiveGroup.style.display = 'none';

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

        if (submitBtn) submitBtn.addEventListener('click', (e) => { e.preventDefault(); this.handleSubmit(); });



        // Back button

        if (backToListBtn) {

            backToListBtn.addEventListener('click', () => {

                window.location.href = '/students/';

            });

        }



        // Dynamic dropdowns

        this.setupDynamicDropdowns();



        // Email validation on blur
        const emailField = document.getElementById('email');
        if (emailField) {
            console.log('Email field found, attaching blur event listener');
            emailField.addEventListener('blur', (e) => {
                console.log('Email blur event triggered, value:', e.target.value);
                this.validateEmail(e.target.value);
            });
        } else {
            console.log('Email field not found!');
        }

        // Religion dropdown change handler
        const religionSelect = document.getElementById('religion');
        if (religionSelect) {
            religionSelect.addEventListener('change', (e) => this.handleReligionChange(e.target.value));
        }

        // Load admission cycles
        this.loadAdmissionCycles();

        // Phone validation on blur
        const phoneField = document.getElementById('phone');
        if (phoneField) {
            phoneField.addEventListener('blur', (e) => this.validatePhone(e.target.value, 'phone'));
        }

        // Parent phone validations
        const fatherPhoneField = document.getElementById('father_phone');
        if (fatherPhoneField) {
            fatherPhoneField.addEventListener('blur', (e) => this.validatePhone(e.target.value, 'father_phone'));
        }

        const motherPhoneField = document.getElementById('mother_phone');
        if (motherPhoneField) {
            motherPhoneField.addEventListener('blur', (e) => this.validatePhone(e.target.value, 'mother_phone'));
        }

        const guardianPhoneField = document.getElementById('guardian_phone');
        if (guardianPhoneField) {
            guardianPhoneField.addEventListener('blur', (e) => this.validatePhone(e.target.value, 'guardian_phone'));
        }

        const emergencyPhoneField = document.getElementById('emergency_contact_phone');
        if (emergencyPhoneField) {
            emergencyPhoneField.addEventListener('blur', (e) => this.validatePhone(e.target.value, 'emergency_contact_phone'));
        }

        // Parent email validations (format only, not duplicates)
        const fatherEmailField = document.getElementById('father_email');
        if (fatherEmailField) {
            fatherEmailField.addEventListener('blur', (e) => {
                const email = e.target.value;
                // Clear previous error
                const element = document.getElementById('father_email');
                if (element) {
                    element.style.borderColor = '';
                    const formGroup = element.closest('.form-group');
                    if (formGroup) {
                        const errorElement = formGroup.querySelector('.field-error');
                        if (errorElement) {
                            errorElement.remove();
                        }
                    }
                }
                // Validate format only
                if (email && email.trim() !== '') {
                    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
                    if (!emailRegex.test(email)) {
                        this.showFieldError('father_email', 'Please enter a valid email address.');
                    }
                }
            });
        }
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

                const progId = document.getElementById('program').value;

                const secSelect = document.getElementById('current_section');

                // Load elective languages for the selected year
                this.loadElectives(semId);



                if (secSelect) secSelect.innerHTML = '<option value="">-- Select Section --</option>';



                if (semId && progId && secSelect) {

                    secSelect.innerHTML = '<option value="" disabled>Loading...</option>';

                    try {

                        // Filter sections by both course_year and program
                        const response = await Api.get(`/academic/sections/?course_year=${semId}&program=${progId}`);

                        this.state.sections = response.results || response;

                        secSelect.innerHTML = '<option value="">-- Select Section --</option>';

                        let hasAvailableSection = false;

                        this.state.sections.forEach(sec => {

                            const option = document.createElement('option');

                            option.value = sec.id;

                            // Check if section is at full capacity (enrolled >= capacity)
                            const currentCount = sec.current_count || 0;
                            const capacity = sec.capacity || 0;

                            if (currentCount >= capacity) {
                                // Section is full - disable it
                                option.disabled = true;
                                option.textContent = `Section ${Utils.escapeHtml(sec.name)} (Full)`;
                                option.style.color = '#9ca3af';
                            } else {
                                // Section has available seats
                                option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;
                                hasAvailableSection = true;
                            }

                            secSelect.appendChild(option);
                        });

                        // Show warning if all sections are full
                        if (!hasAvailableSection && this.state.sections.length > 0) {
                            Utils.showToast('All sections for this year are at full capacity', 'warning');
                        }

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

                this.state.academicYears.forEach(ay => {

                    const option = document.createElement('option');

                    option.value = ay.id;

                    option.textContent = Utils.escapeHtml(ay.year);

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
            this.state.originalEmail = data.user?.email; // Store original email for validation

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

            // Students with a promotion record are academically locked:
            // department/program/year/section/AY etc. cannot be edited.
            this.applyPromotionLock(data);

        } catch (error) {

            console.error(error);

            console.log(error);



            Utils.showToast('Failed to load student data', 'danger');



            // window.location.href = '/students/';

        }

    },

    applyPromotionLock(data) {
        if (!data) {
            this.state.promotionLocked = false;
            this.state.fullyLocked = false;
            return;
        }

        // Graduated student: the ENTIRE record is read-only
        if (data.status === 'passed') {
            this.state.promotionLocked = true;
            this.state.fullyLocked = true;

            const form = document.getElementById('studentForm');
            if (form) {
                form.querySelectorAll('input, select, textarea, button').forEach(el => {
                    el.disabled = true;
                });
            }

            ['nextBtn1', 'nextBtn2', 'submitBtn'].forEach(id => {
                const btn = document.getElementById(id);
                if (btn) btn.disabled = true;
            });

            const banner = document.createElement('div');
            banner.className = 'alert alert-warning';
            banner.style.marginBottom = '20px';
            banner.innerHTML = `
                <i class="fas fa-lock"></i>
                <strong>${Utils.escapeHtml(data.student_id || 'This student')}</strong> has passed and completed the course.
                The student record is read-only and cannot be edited.
            `;

            if (form && form.parentNode) {
                form.parentNode.insertBefore(banner, form);
            }
            return;
        }

        this.state.fullyLocked = false;

        if (!data.has_promotion_record) {
            this.state.promotionLocked = false;
            return;
        }

        this.state.promotionLocked = true;

        const lockedFieldIds = [
            'student_id', 'department', 'program', 'current_year',
            'current_section', 'academic_year', 'admission_cycle'
        ];

        lockedFieldIds.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.disabled = true;
        });

        const statusLabel = data.promotion_record_status === 'approved'
            ? 'an approved'
            : 'a pending';

        const banner = document.createElement('div');
        banner.className = 'alert alert-warning';
        banner.style.marginBottom = '20px';
        banner.innerHTML = `
            <i class="fas fa-lock"></i>
            <strong>${Utils.escapeHtml(data.student_id || 'This student')}</strong> has ${statusLabel} promotion record.
            Academic details (Department, Program, Year, Section, Academic Year) are locked.
            Reject/delete the promotion record in <em>Promotions &gt; Approval Queue</em> to unlock them.
        `;

        const form = document.getElementById('studentForm');
        if (form && form.parentNode) {
            form.parentNode.insertBefore(banner, form);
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

            const secResp = await Api.get(`/academic/sections/?course_year=${semId}`);

            this.state.sections = secResp.results || secResp;



            const secSelect = document.getElementById('current_section');

            if (secSelect) {

                secSelect.innerHTML = '<option value="">-- Select Section --</option>';

                this.state.sections.forEach(sec => {

                    const option = document.createElement('option');

                    option.value = sec.id;

                    // Check if section is at full capacity
                    const currentCount = sec.current_count || 0;
                    const capacity = sec.capacity || 0;

                    // If editing and this is the student's current section, allow it even if full
                    const isCurrentSection = data.current_section === sec.id;

                    if (currentCount >= capacity && !isCurrentSection) {
                        option.disabled = true;
                        option.textContent = `Section ${Utils.escapeHtml(sec.name)} (Full)`;
                        option.style.color = '#9ca3af';
                    } else if (currentCount >= capacity && isCurrentSection) {
                        option.textContent = `Section ${Utils.escapeHtml(sec.name)} (Current - Full)`;
                    } else {
                        option.textContent = `Section ${Utils.escapeHtml(sec.name)}`;
                    }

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



    async loadElectives(courseYearId) {

        const electiveSelect = document.getElementById('elective');

        if (!electiveSelect) return;



        if (!courseYearId) {

            electiveSelect.innerHTML = '<option value="">-- Select Year First --</option>';

            return;

        }



        electiveSelect.innerHTML = '<option value="" disabled>Loading...</option>';

        try {

            const response = await Api.get('/academic/course-subjects/', {

                course_year: courseYearId,

                is_elective: true,

                page_size: 100

            });

            const electives = response.results || response;



            electiveSelect.innerHTML = '<option value="">-- Select Elective --</option>';

            electives.forEach(cs => {

                const option = document.createElement('option');

                option.value = cs.id;

                option.textContent = Utils.escapeHtml(cs.subject_name || cs.subject_code || `Subject ${cs.id}`);

                electiveSelect.appendChild(option);

            });



            if (electives.length === 0) {

                electiveSelect.innerHTML = '<option value="">-- No electives for this year --</option>';

            }

        } catch (error) {

            console.error('Failed to load electives:', error);

            electiveSelect.innerHTML = '<option value="">-- Failed to load electives --</option>';

        }

    },



    async handleSubmit() {

        // Graduated students are read-only: never send a PATCH
        if (this.state.fullyLocked) {
            Utils.showPopup(
                'Record Read-Only',
                'This student has passed and completed the course. The student record cannot be edited.',
                null,
                'warning'
            );
            return;
        }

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

        // Validate email before submission
        const email = this.safeGetValue('email').trim();
        if (email) {
            await this.validateEmail(email, 'email');
            // Check if there are any field errors after validation
            const emailField = document.getElementById('email');
            if (emailField) {
                const formGroup = emailField.closest('.form-group');
                if (formGroup && formGroup.querySelector('.field-error')) {
                    return; // Don't submit if there's an error
                }
            }
        }

        // Validate father_email format before submission (not duplicates)
        const fatherEmail = this.safeGetValue('father_email').trim();
        if (fatherEmail) {
            const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
            if (!emailRegex.test(fatherEmail)) {
                this.showFieldError('father_email', 'Please enter a valid email address.');
                return;
            }
        }

        // Elective is required when creating a student (registration happens at creation)
        const electiveGroup = document.getElementById('electiveFormGroup');
        const electiveVisible = electiveGroup && electiveGroup.style.display !== 'none';
        const electiveValue = this.safeGetValue('elective');
        if (!this.state.editId && electiveVisible && !electiveValue) {
            Utils.showToast('Please select an elective (language) for the student', 'warning');
            return;
        }

        submitBtn.disabled = true;

        btnText.textContent = 'Submitting...';



        try {

            const formData = {

                user_data: {

                    email: this.safeGetValue('email').trim(),

                    first_name: this.safeGetValue('first_name').trim(),

                    last_name: this.safeGetValue('last_name').trim()

                },

                // student_id is auto-generated, don't send it
                department: this.safeGetValue('department') || null,

                program: this.safeGetValue('program') || null,

                current_year: this.safeGetValue('current_year') || null,

                current_section: this.safeGetValue('current_section') || null,

                elective: this.state.editId ? null : (this.safeGetValue('elective') || null),

                date_of_birth: this.safeGetValue('date_of_birth'),

                gender: this.safeGetValue('gender'),

                blood_group: this.safeGetValue('blood_group'),

                category: this.safeGetValue('category'),

                nationality: this.safeGetValue('nationality'),

                religion: this.safeGetValue('religion') === 'other' ? this.safeGetValue('other_religion').trim() : this.safeGetValue('religion'),

                phone: this.safeGetValue('phone').trim(),

                address: this.safeGetValue('address').trim(),

                admission_date: this.safeGetValue('admission_date'),

                admission_type: this.safeGetValue('admission_type'),

                academic_year: this.safeGetValue('academic_year') || null,

                admission_cycle: this.safeGetValue('admission_cycle') || null,

                emergency_contact_name: this.safeGetValue('emergency_contact_name').trim(),

                emergency_contact_phone: this.safeGetValue('emergency_contact_phone').trim(),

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

                    address: this.safeGetValue('parent_address').trim()

                }

            };


            if (this.state.editId) {

                await Api.patch(`/student/students/${this.state.editId}/`, formData);

                Utils.showToast('Student updated successfully', 'success');

                // Redirect after a short delay
                setTimeout(() => {
                    window.location.href = '/students/';
                }, 1500);

            } else {

                const response = await Api.post('/student/students/', formData);

                Utils.showToast('Student created successfully', 'success');

                // Send Welcome WhatsApp if checkbox is checked
                const sendWhatsapp = document.getElementById('sendWelcomeWhatsApp')?.checked;
                if (sendWhatsapp && response?.id) {
                    try {
                        await Api.post(`/student/students/${response.id}/send-welcome-whatsapp/`);
                        Utils.showToast('Welcome WhatsApp sent successfully', 'success');
                    } catch (whatsappError) {
                        console.error('Welcome WhatsApp failed:', whatsappError);
                        Utils.showToast('Student created, but Welcome WhatsApp failed to send', 'warning');
                    }
                }

                // Redirect after a short delay
                setTimeout(() => {
                    window.location.href = '/students/';
                }, 1500);
            }

        } catch (error) {

            Utils.showToast(error.data?.detail || 'Failed to save student', 'danger');

            submitBtn.disabled = false;

            btnText.textContent = 'Submit';

        }

    },



    async validateEmail(email, fieldId = 'email') {
        console.log('validateEmail called with email:', email, 'fieldId:', fieldId);

        // Clear previous error for email field
        const element = document.getElementById(fieldId);
        if (!element) {
            console.log('Element not found for fieldId:', fieldId);
            return;
        }

        console.log('Element found:', element);

        element.style.borderColor = '';
        const formGroup = element.closest('.form-group');
        console.log('Form group found:', formGroup);

        if (formGroup) {
            const errorElement = formGroup.querySelector('.field-error');
            if (errorElement) {
                errorElement.remove();
                console.log('Previous error removed');
            }
        }

        // Skip validation if email is empty
        if (!email || email.trim() === '') {
            console.log('Email is empty, skipping validation');
            return;
        }

        // Validate email format
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(email)) {
            console.log('Email format invalid');
            this.showFieldError(fieldId, 'Please enter a valid email address.');
            return;
        }

        console.log('Email format valid, proceeding to duplicate check');

        // Only check for duplicates for the main student email field, not parent emails
        if (fieldId === 'email') {
            try {
                console.log('Checking for duplicate email:', email);

                // Check if email already exists in the system (auth users - for students created through student form)
                const authResponse = await Api.get('/auth/users/');
                const authUsers = authResponse.results || authResponse;
                console.log('Total auth users found:', authUsers.length);

                // If editing and checking the main email field, exclude the original email
                const originalEmail = this.state.originalEmail;
                const authEmailExists = authUsers.some(u => {
                    if (u.email && u.email.toLowerCase() === email.toLowerCase()) {
                        // If editing and this is the current student's original email, allow it
                        if (originalEmail && u.email.toLowerCase() === originalEmail.toLowerCase()) {
                            return false;
                        }
                        return true;
                    }
                    return false;
                });

                console.log('Email exists in auth users:', authEmailExists);

                if (authEmailExists) {
                    console.log('Showing error: User with this email already exists (from auth users)');
                    this.showFieldError(fieldId, 'User with this email already exists');
                    return;
                }

                // Also check if email exists in student records (to be comprehensive)
                const studentResponse = await Api.get('/student/students/');
                const students = studentResponse.results || studentResponse;
                console.log('Total students found:', students.length);
                const studentEmailExists = students.some(s => {
                    if (s.user && s.user.email && s.user.email.toLowerCase() === email.toLowerCase()) {
                        // If editing and this is the current student's original email, allow it
                        if (originalEmail && s.user.email.toLowerCase() === originalEmail.toLowerCase()) {
                            return false;
                        }
                        return true;
                    }
                    return false;
                });

                console.log('Email exists in student records:', studentEmailExists);

                if (studentEmailExists) {
                    console.log('Showing error: User with this email already exists (from student records)');
                    this.showFieldError(fieldId, 'User with this email already exists');
                }
            } catch (error) {
                console.error('Email validation error:', error);
            }
        }
    },



    async validateUsername(username, fieldId = 'username') {
        // Clear previous error for username field
        const element = document.getElementById(fieldId);
        if (element) {
            element.style.borderColor = '';
            const formGroup = element.closest('.form-group');
            if (formGroup) {
                const errorElement = formGroup.querySelector('.field-error');
                if (errorElement) {
                    errorElement.remove();
                }
            }
        }

        // Skip validation if username is empty
        if (!username || username.trim() === '') {
            return;
        }

        // Validate username format (alphanumeric and underscores only)
        const usernameRegex = /^[a-zA-Z0-9_]{3,20}$/;
        if (!usernameRegex.test(username)) {
            this.showFieldError(fieldId, 'Username must be 3-20 characters (letters, numbers, underscores only).');
            return;
        }

        // Check if username already exists
        try {
            const response = await Api.get('/auth/users/');
            const users = response.results || response;
            const usernameExists = users.some(u => u.username && u.username.toLowerCase() === username.toLowerCase());

            if (usernameExists) {
                this.showFieldError(fieldId, 'This username is already taken.');
            }
        } catch (error) {
            console.error('Username validation error:', error);
        }
    },



    validatePassword(password, fieldId = 'password') {
        // Clear previous error for password field
        const element = document.getElementById(fieldId);
        if (element) {
            element.style.borderColor = '';
            const formGroup = element.closest('.form-group');
            if (formGroup) {
                const errorElement = formGroup.querySelector('.field-error');
                if (errorElement) {
                    errorElement.remove();
                }
            }
        }

        // Skip validation if password is empty
        if (!password || password.trim() === '') {
            return;
        }

        // Validate password strength
        if (password.length < 8) {
            this.showFieldError(fieldId, 'Password must be at least 8 characters long.');
            return;
        }

        // Check for at least one uppercase letter
        if (!/[A-Z]/.test(password)) {
            this.showFieldError(fieldId, 'Password must contain at least one uppercase letter.');
            return;
        }

        // Check for at least one lowercase letter
        if (!/[a-z]/.test(password)) {
            this.showFieldError(fieldId, 'Password must contain at least one lowercase letter.');
            return;
        }

        // Check for at least one number
        if (!/[0-9]/.test(password)) {
            this.showFieldError(fieldId, 'Password must contain at least one number.');
            return;
        }

        // Check for at least one special character
        if (!/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password)) {
            this.showFieldError(fieldId, 'Password must contain at least one special character.');
        }
    },



    validatePhone(phone, fieldId) {
        // Clear previous error for phone field
        const element = document.getElementById(fieldId);
        if (element) {
            element.style.borderColor = '';
            const formGroup = element.closest('.form-group');
            if (formGroup) {
                const errorElement = formGroup.querySelector('.field-error');
                if (errorElement) {
                    errorElement.remove();
                }
            }
        }

        // Skip validation if phone is empty
        if (!phone || phone.trim() === '') {
            return;
        }

        // Validate phone format (10 digits for Indian numbers)
        const phoneRegex = /^[6-9]\d{9}$/;
        if (!phoneRegex.test(phone)) {
            this.showFieldError(fieldId, 'Please enter a valid 10-digit phone number starting with 6, 7, 8, or 9.');
        }
    },



    showFieldError(fieldId, message) {
        console.log('showFieldError called for field:', fieldId, 'with message:', message);
        const element = document.getElementById(fieldId);
        if (!element) {
            console.log('Element not found for fieldId:', fieldId);
            return;
        }

        // Remove existing error if any
        const formGroup = element.closest('.form-group');
        if (formGroup) {
            const errorElement = formGroup.querySelector('.field-error');
            if (errorElement) {
                errorElement.remove();
            }
        }

        // Create error message element
        const errorElement = document.createElement('div');
        errorElement.className = 'field-error';
        errorElement.style.color = 'var(--danger)';
        errorElement.style.fontSize = '12px';
        errorElement.style.marginTop = '4px';
        errorElement.textContent = message;

        // Insert error after the input's parent form-group
        if (formGroup) {
            formGroup.appendChild(errorElement);
            element.style.borderColor = 'var(--danger)';
            console.log('Error element added to form group');
        } else {
            console.log('Form group not found for element');
        }
    },



    setAdmissionDateMax() {
        const admissionDateField = document.getElementById('admission_date');
        if (admissionDateField) {
            const today = new Date().toISOString().split('T')[0];
            admissionDateField.max = today;
            admissionDateField.value = today;
        }
    },



    handleReligionChange(religionValue) {
        const otherReligionGroup = document.getElementById('otherReligionGroup');
        const otherReligionInput = document.getElementById('other_religion');

        if (religionValue === 'other') {
            if (otherReligionGroup) {
                otherReligionGroup.style.display = 'block';
            }
            if (otherReligionInput) {
                otherReligionInput.required = true;
            }
        } else {
            if (otherReligionGroup) {
                otherReligionGroup.style.display = 'none';
            }
            if (otherReligionInput) {
                otherReligionInput.required = false;
                otherReligionInput.value = '';
            }
        }
    },



    async loadAdmissionCycles() {
        try {
            const admissionCycleSelect = document.getElementById('admission_cycle');
            if (!admissionCycleSelect) return;

            const response = await Api.get('/admissions/cycles/');
            const cycles = response.results || response;

            admissionCycleSelect.innerHTML = '<option value="">-- Select Admission Cycle (Optional) --</option>';
            cycles.forEach(cycle => {
                const availableSeats = cycle.available_seats !== undefined ? cycle.available_seats : 'N/A';
                admissionCycleSelect.innerHTML += `<option value="${cycle.id}">${cycle.name} - ${cycle.program_short_name} (Available Seats: ${availableSeats})</option>`;
            });
        } catch (error) {
            console.error('Failed to load admission cycles:', error);
        }
    }

};
