const EnquiryForm = {

    state: {
        enquiries: [],
        editingId: null
    },

    init() {
        console.log('EnquiryForm init called');
        if (!Auth.requireAuth()) return;

        // Check if user is super admin
        if (!Auth.hasRole('super_admin')) {
            Utils.showToast('Only super admin can access enquiry management', 'danger');
            return;
        }

        // Set max date for DOB and other past dates
        Utils.setMaxDateForPastDates();

        this.bindEvents();
        this.setDefaultDate();
        this.loadEnquiries();
    },

    bindEvents() {
        // Form submission
        document.getElementById('enquiryForm').addEventListener('submit', (e) => this.handleSubmit(e));

        // Reset button
        document.getElementById('resetBtn').addEventListener('click', () => this.resetForm());

        // Search functionality
        document.getElementById('searchEnquiry').addEventListener('input', (e) => this.handleSearch(e));

        // Email validation on blur
        document.getElementById('emailId').addEventListener('blur', (e) => this.validateEmail(e.target.value));

        // Phone validation on blur
        document.getElementById('contactNo1').addEventListener('blur', (e) => this.validatePhone(e.target.value, 'contactNo1'));
        document.getElementById('contactNo2').addEventListener('blur', (e) => this.validatePhone(e.target.value, 'contactNo2'));

        // Edit modal
        document.getElementById('closeModal').addEventListener('click', () => this.closeModal());
        document.getElementById('cancelEdit').addEventListener('click', () => this.closeModal());
        document.getElementById('editEnquiryForm').addEventListener('submit', (e) => this.handleEditSubmit(e));

        // Phone validation for edit modal fields
        document.getElementById('editContactNo1').addEventListener('blur', (e) => this.validatePhone(e.target.value, 'editContactNo1'));
        document.getElementById('editContactNo2').addEventListener('blur', (e) => this.validatePhone(e.target.value, 'editContactNo2'));

        // Email validation for edit modal
        document.getElementById('editEmailId').addEventListener('blur', (e) => this.validateEmail(e.target.value, 'editEmailId'));

        // Convert modal
        document.getElementById('closeConvertModal').addEventListener('click', () => this.closeConvertModal());
        document.getElementById('cancelConvert').addEventListener('click', () => this.closeConvertModal());
        document.getElementById('convertForm').addEventListener('submit', (e) => this.handleConvertSubmit(e));
        
        // Category dropdown change handler for convert modal
        const convertCategorySelect = document.getElementById('convertCategory');
        if (convertCategorySelect) {
            convertCategorySelect.addEventListener('change', (e) => this.handleConvertCategoryChange(e.target.value));
        }
    },

    setDefaultDate() {
        const today = new Date().toISOString().split('T')[0];
        document.getElementById('enquiryDate').value = today;
    },

    async loadEnquiries() {
        try {
            const response = await Api.get('/enquiry/');
            this.state.enquiries = response.results || response;
            this.renderEnquiryList();
        } catch (error) {
            console.error('Failed to load enquiries:', error);
            this.showAlert('Failed to load enquiries. Please try again.', 'danger');
        }
    },

    renderEnquiryList(enquiries = this.state.enquiries) {
        const tbody = document.getElementById('enquiryTableBody');
        
        if (enquiries.length === 0) {
            tbody.innerHTML = '<tr><td colspan="10" class="text-center text-secondary">No enquiries found</td></tr>';
            return;
        }

        tbody.innerHTML = enquiries.map(enquiry => `
            <tr data-id="${enquiry.id}">
                <td><span class="badge badge-info">${Utils.escapeHtml(enquiry.enquiry_no)}</span></td>
                <td>${Utils.escapeHtml(enquiry.date)}</td>
                <td>${Utils.escapeHtml(enquiry.student_name)}</td>
                <td>${Utils.escapeHtml(enquiry.parent_name)}</td>
                <td>${Utils.escapeHtml(enquiry.contact_no_1)}</td>
                <td>${Utils.escapeHtml(enquiry.school_name)}</td>
                <td>${Utils.escapeHtml(enquiry.percentage)}%</td>
                <td><span class="badge badge-primary">${Utils.escapeHtml(enquiry.puc_course)}</span></td>
                <td><span class="badge ${this.getStatusBadgeClass(enquiry.status)}">${Utils.escapeHtml(enquiry.status_display || enquiry.status)}</span></td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="EnquiryForm.editEnquiry(${enquiry.id})">
                        <i class="fas fa-edit"></i>
                    </button>
                    ${enquiry.status !== 'converted' ? `
                    <button class="btn btn-sm btn-success" onclick="EnquiryForm.showConvertModal(${enquiry.id})" title="Convert to Application">
                        <i class="fas fa-exchange-alt"></i>
                    </button>
                    ` : ''}
                    <button class="btn btn-sm btn-danger" onclick="EnquiryForm.deleteEnquiry(${enquiry.id})">
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>
        `).join('');
    },

    async handleSubmit(e) {
        e.preventDefault();

        // Clear previous field errors
        this.clearFieldErrors();

        // Validate Contact No. 1 (required field)
        const contactNo1 = document.getElementById('contactNo1').value;
        if (!contactNo1 || contactNo1.trim() === '') {
            this.showFieldError('contactNo1', 'Contact No. 1 is required.');
            return;
        }
        this.validatePhone(contactNo1, 'contactNo1');

        // Validate Contact No. 2 if provided
        const contactNo2 = document.getElementById('contactNo2').value;
        if (contactNo2 && contactNo2.trim() !== '') {
            this.validatePhone(contactNo2, 'contactNo2');
        }

        // Validate email if provided
        const emailId = document.getElementById('emailId').value;
        if (emailId && emailId.trim() !== '') {
            await this.validateEmail(emailId, 'emailId');
        }

        // Check if there are any validation errors
        if (document.querySelector('.field-error')) {
            return;
        }

        const formData = {
            student_name: document.getElementById('studentName').value,
            parent_name: document.getElementById('parentName').value,
            contact_no_1: document.getElementById('contactNo1').value,
            contact_no_2: document.getElementById('contactNo2').value,
            email_id: document.getElementById('emailId').value,
            school_name: document.getElementById('schoolName').value,
            percentage: parseFloat(document.getElementById('percentage').value),
            puc_course: document.getElementById('pucCourse').value,
            remarks: document.getElementById('remarks').value
        };

        try {
            const submitBtn = document.getElementById('submitBtn');
            const btnText = submitBtn.querySelector('span');
            submitBtn.disabled = true;
            btnText.textContent = 'Saving...';

            await Api.post('/enquiry/', formData);

            this.showSuccessAlert('Enquiry saved successfully!');
            this.resetForm();
            this.loadEnquiries();

        } catch (error) {
            console.error('Enquiry save error:', error);
            if (error.data) {
                if (typeof error.data === 'string') {
                    this.showAlert(error.data, 'danger');
                } else if (error.data.detail) {
                    this.showAlert(error.data.detail, 'danger');
                } else {
                    // Show field-specific errors below each input
                    for (const [key, value] of Object.entries(error.data)) {
                        const errorMessage = Array.isArray(value) ? value.join(', ') : value;
                        this.showFieldError(key, errorMessage);
                    }
                }
            } else {
                this.showAlert(error.message || 'Please try again.', 'danger');
            }
        } finally {
            const submitBtn = document.getElementById('submitBtn');
            const btnText = submitBtn.querySelector('span');
            submitBtn.disabled = false;
            btnText.textContent = 'Save Enquiry';
        }
    },

    editEnquiry(id) {
        const enquiry = this.state.enquiries.find(e => e.id === id);
        if (!enquiry) return;

        document.getElementById('editEnquiryId').value = enquiry.id;
        document.getElementById('editStudentName').value = enquiry.student_name;
        document.getElementById('editParentName').value = enquiry.parent_name;
        document.getElementById('editContactNo1').value = enquiry.contact_no_1;
        document.getElementById('editContactNo2').value = enquiry.contact_no_2 || '';
        document.getElementById('editEmailId').value = enquiry.email_id || '';
        document.getElementById('editSchoolName').value = enquiry.school_name;
        document.getElementById('editPercentage').value = enquiry.percentage;
        document.getElementById('editPucCourse').value = enquiry.puc_course;
        document.getElementById('editStatus').value = enquiry.status || 'pending';
        document.getElementById('editRemarks').value = enquiry.remarks || '';

        const modal = document.getElementById('editModal');
        modal.style.display = 'flex';
        modal.classList.add('active');
    },

    async handleEditSubmit(e) {
        e.preventDefault();

        // Clear previous field errors
        this.clearFieldErrors();

        // Validate Contact No. 1 (required field)
        const editContactNo1 = document.getElementById('editContactNo1').value;
        if (!editContactNo1 || editContactNo1.trim() === '') {
            this.showFieldError('editContactNo1', 'Contact No. 1 is required.');
            return;
        }
        this.validatePhone(editContactNo1, 'editContactNo1');

        // Validate Contact No. 2 if provided
        const editContactNo2 = document.getElementById('editContactNo2').value;
        if (editContactNo2 && editContactNo2.trim() !== '') {
            this.validatePhone(editContactNo2, 'editContactNo2');
        }

        // Validate email if provided
        const editEmailId = document.getElementById('editEmailId').value;
        if (editEmailId && editEmailId.trim() !== '') {
            await this.validateEmail(editEmailId, 'editEmailId');
        }

        // Check if there are any validation errors
        if (document.querySelector('.field-error')) {
            return;
        }

        const id = document.getElementById('editEnquiryId').value;
        const formData = {
            student_name: document.getElementById('editStudentName').value,
            parent_name: document.getElementById('editParentName').value,
            contact_no_1: document.getElementById('editContactNo1').value,
            contact_no_2: document.getElementById('editContactNo2').value,
            email_id: document.getElementById('editEmailId').value,
            school_name: document.getElementById('editSchoolName').value,
            percentage: parseFloat(document.getElementById('editPercentage').value),
            puc_course: document.getElementById('editPucCourse').value,
            status: document.getElementById('editStatus').value,
            remarks: document.getElementById('editRemarks').value
        };

        try {
            await Api.patch(`/enquiry/${id}/`, formData);
            this.showSuccessAlert('Enquiry updated successfully!');
            this.closeModal();
            this.loadEnquiries();
        } catch (error) {
            console.error('Enquiry update error:', error);
            let errorMsg = 'Failed to update enquiry. ';
            if (error.data) {
                if (typeof error.data === 'string') {
                    errorMsg += error.data;
                } else if (error.data.detail) {
                    errorMsg += error.data.detail;
                } else {
                    const errors = [];
                    for (const [key, value] of Object.entries(error.data)) {
                        if (Array.isArray(value)) {
                            errors.push(`${key}: ${value.join(', ')}`);
                        } else {
                            errors.push(`${key}: ${value}`);
                        }
                    }
                    errorMsg += errors.join('; ');
                }
            } else {
                errorMsg += error.message || 'Please try again.';
            }
            this.showAlert(errorMsg, 'danger');
        }
    },

    closeModal() {
        const modal = document.getElementById('editModal');
        modal.style.display = 'none';
        modal.classList.remove('active');
        document.getElementById('editEnquiryForm').reset();
    },

    async deleteEnquiry(id) {
        if (!confirm('Are you sure you want to delete this enquiry?')) {
            return;
        }

        try {
            await Api.delete(`/enquiry/${id}/`);
            this.showSuccessAlert('Enquiry deleted successfully!');
            this.loadEnquiries();
        } catch (error) {
            console.error('Enquiry delete error:', error);
            this.showAlert('Failed to delete enquiry. Please try again.', 'danger');
        }
    },

    handleSearch(e) {
        const searchTerm = e.target.value.toLowerCase();
        const filtered = this.state.enquiries.filter(enquiry => 
            enquiry.student_name.toLowerCase().includes(searchTerm) ||
            enquiry.parent_name.toLowerCase().includes(searchTerm) ||
            enquiry.contact_no_1.includes(searchTerm) ||
            enquiry.school_name.toLowerCase().includes(searchTerm) ||
            enquiry.enquiry_no.toLowerCase().includes(searchTerm)
        );
        this.renderEnquiryList(filtered);
    },

    resetForm() {
        document.getElementById('enquiryForm').reset();
        this.setDefaultDate();
        this.hideAlert();
    },

    showAlert(message, type) {
        const alertBox = document.getElementById('formAlert');
        alertBox.textContent = message;
        alertBox.className = `alert alert-${type}`;
        alertBox.style.display = 'block';
        document.getElementById('successAlert').style.display = 'none';
    },

    showSuccessAlert(message) {
        const alertBox = document.getElementById('successAlert');
        alertBox.textContent = message;
        alertBox.style.display = 'block';
        document.getElementById('formAlert').style.display = 'none';
    },

    hideAlert() {
        document.getElementById('formAlert').style.display = 'none';
        document.getElementById('successAlert').style.display = 'none';
    },

    showFieldError(fieldName, message) {
        // Check if fieldName is already a valid input ID
        let inputId = fieldName;
        const inputElement = document.getElementById(fieldName);

        // If not found, try mapping from field names to input IDs
        if (!inputElement) {
            const fieldMap = {
                'student_name': 'studentName',
                'parent_name': 'parentName',
                'contact_no_1': 'contactNo1',
                'contact_no_2': 'contactNo2',
                'email_id': 'emailId',
                'school_name': 'schoolName',
                'percentage': 'percentage',
                'puc_course': 'pucCourse',
                'remarks': 'remarks'
            };
            inputId = fieldMap[fieldName];
        }

        const finalInputElement = document.getElementById(inputId);
        if (!finalInputElement) return;

        // Remove existing error if any
        this.clearFieldError(inputId);

        // Create error message element
        const errorElement = document.createElement('div');
        errorElement.className = 'field-error';
        errorElement.style.color = 'var(--danger)';
        errorElement.style.fontSize = '12px';
        errorElement.style.marginTop = '4px';
        errorElement.textContent = message;

        // Insert error after the input's parent form-group
        const formGroup = finalInputElement.closest('.form-group');
        if (formGroup) {
            formGroup.appendChild(errorElement);
            finalInputElement.style.borderColor = 'var(--danger)';
        }
    },

    clearFieldError(inputId) {
        const inputElement = document.getElementById(inputId);
        if (!inputElement) return;

        const formGroup = inputElement.closest('.form-group');
        if (formGroup) {
            const errorElement = formGroup.querySelector('.field-error');
            if (errorElement) {
                errorElement.remove();
            }
            inputElement.style.borderColor = '';
        }
    },

    clearFieldErrors() {
        const fieldIds = ['studentName', 'parentName', 'contactNo1', 'contactNo2', 'emailId', 'schoolName', 'percentage', 'pucCourse', 'remarks',
                          'editContactNo1', 'editContactNo2', 'editEmailId'];
        fieldIds.forEach(id => this.clearFieldError(id));
    },

    async validateEmail(email, fieldId = 'emailId') {
        // Clear previous error for email field
        this.clearFieldError(fieldId);

        // Skip validation if email is empty
        if (!email || email.trim() === '') {
            return;
        }

        // Validate email format
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(email)) {
            this.showFieldError(fieldId, 'Please enter a valid email address.');
            return;
        }

        try {
            // Check if email already exists in the system (auth users - for students created through student form)
            const authResponse = await Api.get('/auth/users/');
            const authUsers = authResponse.results || authResponse;
            const authEmailExists = authUsers.some(u => u.email && u.email.toLowerCase() === email.toLowerCase());

            if (authEmailExists) {
                this.showFieldError(fieldId, 'User with this email already exists');
                return;
            }

            // Also check if email exists in student records (for students created through student form)
            try {
                const studentResponse = await Api.get('/student/students/');
                const students = studentResponse.results || studentResponse;
                const studentEmailExists = students.some(s => s.user && s.user.email && s.user.email.toLowerCase() === email.toLowerCase());

                if (studentEmailExists) {
                    this.showFieldError(fieldId, 'User with this email already exists');
                    return;
                }
            } catch (studentError) {
                console.log('Student records check failed (might not have access):', studentError);
                // Continue even if student check fails
            }

            // Also check if email exists in enquiries (excluding current enquiry if editing)
            const enquiryResponse = await Api.get('/enquiry/');
            const enquiries = enquiryResponse.results || enquiryResponse;

            // If editing, exclude the current enquiry from the check
            const currentEnquiryId = document.getElementById('editEnquiryId')?.value;
            const enquiryEmailExists = enquiries.some(e => {
                if (e.email_id && e.email_id.toLowerCase() === email.toLowerCase()) {
                    // If editing, allow if it's the same enquiry
                    if (currentEnquiryId && e.id == currentEnquiryId) {
                        return false;
                    }
                    return true;
                }
                return false;
            });

            if (enquiryEmailExists) {
                this.showFieldError(fieldId, 'User with this email already exists');
            }
        } catch (error) {
            console.error('Email validation error:', error);
        }
    },

    validatePhone(phone, fieldId) {
        // Clear previous error for phone field
        this.clearFieldError(fieldId);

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

    getStatusBadgeClass(status) {
        const statusClasses = {
            'pending': 'badge-warning',
            'accepted': 'badge-success',
            'rejected': 'badge-danger',
            'converted': 'badge-info'
        };
        return statusClasses[status] || 'badge-secondary';
    },

    async showConvertModal(id) {
        const enquiry = this.state.enquiries.find(e => e.id === id);
        if (!enquiry) return;

        document.getElementById('convertEnquiryId').value = enquiry.id;
        document.getElementById('convertEnquiryDetails').textContent =
            `Enquiry: ${enquiry.enquiry_no} | Student: ${enquiry.student_name} | Course: ${enquiry.puc_course}`;

        // Load admission cycles and programs
        await this.loadAdmissionCyclesAndPrograms();

        const modal = document.getElementById('convertModal');
        modal.style.display = 'flex';
        modal.classList.add('active');
    },

    async loadAdmissionCyclesAndPrograms() {
        try {
            // Load admission cycles
            const cyclesResponse = await Api.get('/admissions/cycles/');
            const cycles = cyclesResponse.results || cyclesResponse;

            const cycleSelect = document.getElementById('convertAdmissionCycle');
            cycleSelect.innerHTML = '<option value="">-- Select Admission Cycle --</option>';
            cycles.forEach(cycle => {
                const availableSeats = cycle.available_seats !== undefined ? cycle.available_seats : 'N/A';
                cycleSelect.innerHTML += `<option value="${cycle.id}" data-program-id="${cycle.program}">${cycle.name} - ${cycle.program_short_name} (Available Seats: ${availableSeats})</option>`;
            });

            // Add event listener to cycle select to filter programs
            cycleSelect.addEventListener('change', (e) => this.loadProgramsForCycle(e.target.value));

            // Initially clear program dropdowns
            const programSelect1 = document.getElementById('convertProgram1');
            const programSelect2 = document.getElementById('convertProgram2');

            if (programSelect1) {
                programSelect1.innerHTML = '<option value="">-- Select Admission Cycle First --</option>';
            }
            if (programSelect2) {
                programSelect2.innerHTML = '<option value="">-- Select Admission Cycle First --</option>';
            }
        } catch (error) {
            console.error('Failed to load admission cycles and programs:', error);
            this.showAlert('Failed to load admission data. Please try again.', 'danger');
        }
    },

    async loadProgramsForCycle(cycleId) {
        const programSelect1 = document.getElementById('convertProgram1');
        const programSelect2 = document.getElementById('convertProgram2');

        if (!cycleId) {
            if (programSelect1) {
                programSelect1.innerHTML = '<option value="">-- Select Admission Cycle First --</option>';
            }
            if (programSelect2) {
                programSelect2.innerHTML = '<option value="">-- Select Admission Cycle First --</option>';
            }
            return;
        }

        try {
            // Get the selected cycle to find its program
            const cycleSelect = document.getElementById('convertAdmissionCycle');
            const selectedOption = cycleSelect.options[cycleSelect.selectedIndex];
            const programId = selectedOption.getAttribute('data-program-id');

            if (programId) {
                // Load the specific program
                const programResponse = await Api.get(`/academic/programs/${programId}/`);
                const program = programResponse;

                if (programSelect1) {
                    programSelect1.innerHTML = '<option value="">-- Select Program --</option>';
                    programSelect1.innerHTML += `<option value="${program.id}">${program.name} (${program.short_name})</option>`;
                }
                if (programSelect2) {
                    programSelect2.innerHTML = '<option value="">-- Select Program --</option>';
                    programSelect2.innerHTML += `<option value="${program.id}">${program.name} (${program.short_name})</option>`;
                }
            } else {
                // Fallback: load all programs if program_id not available
                const programsResponse = await Api.get('/academic/programs/');
                const programs = programsResponse.results || programsResponse;

                if (programSelect1) {
                    programSelect1.innerHTML = '<option value="">-- Select Program --</option>';
                    programs.forEach(program => {
                        programSelect1.innerHTML += `<option value="${program.id}">${program.name} (${program.short_name})</option>`;
                    });
                }
                if (programSelect2) {
                    programSelect2.innerHTML = '<option value="">-- Select Program --</option>';
                    programs.forEach(program => {
                        programSelect2.innerHTML += `<option value="${program.id}">${program.name} (${program.short_name})</option>`;
                    });
                }
            }
        } catch (error) {
            console.error('Failed to load programs for cycle:', error);
            this.showAlert('Failed to load programs. Please try again.', 'danger');
        }
    },

    closeConvertModal() {
        const modal = document.getElementById('convertModal');
        modal.style.display = 'none';
        modal.classList.remove('active');
        document.getElementById('convertForm').reset();
        // Reset other category field
        const otherCategoryGroup = document.getElementById('otherCategoryGroup');
        const otherCategoryInput = document.getElementById('other_category');
        if (otherCategoryGroup) {
            otherCategoryGroup.style.display = 'none';
        }
        if (otherCategoryInput) {
            otherCategoryInput.value = '';
            otherCategoryInput.required = false;
        }
    },

    handleConvertCategoryChange(categoryValue) {
        const otherCategoryGroup = document.getElementById('otherCategoryGroup');
        const otherCategoryInput = document.getElementById('other_category');

        if (categoryValue === 'other') {
            if (otherCategoryGroup) {
                otherCategoryGroup.style.display = 'block';
            }
            if (otherCategoryInput) {
                otherCategoryInput.required = true;
            }
        } else {
            if (otherCategoryGroup) {
                otherCategoryGroup.style.display = 'none';
            }
            if (otherCategoryInput) {
                otherCategoryInput.required = false;
                otherCategoryInput.value = '';
            }
        }
    },

    async handleConvertSubmit(e) {
        e.preventDefault();

        const id = document.getElementById('convertEnquiryId').value;
        const categoryValue = document.getElementById('convertCategory').value;
        const otherCategory = document.getElementById('other_category').value;
        
        // Use other_category value if "other" is selected
        const finalCategory = categoryValue === 'other' ? otherCategory : categoryValue;
        
        const formData = {
            admission_cycle: parseInt(document.getElementById('convertAdmissionCycle').value),
            program_preference_1: parseInt(document.getElementById('convertProgram1').value),
            date_of_birth: document.getElementById('convertDob').value,
            gender: document.getElementById('convertGender').value,
            category: finalCategory,
            previous_board: document.getElementById('convertBoard').value,
            previous_qualification: document.getElementById('convertQualification').value
        };

        try {
            const response = await Api.post(`/enquiry/${id}/convert-to-application/`, formData);
            const message = response.student_id
                ? `Enquiry converted successfully! Application: ${response.application_number}, Student ID: ${response.student_id.toUpperCase()}`
                : `Enquiry converted successfully! Application Number: ${response.application_number}`;
            this.showSuccessAlert(message);
            this.closeConvertModal();
            this.loadEnquiries();
        } catch (error) {
            console.error('Convert error:', error);
            let errorMsg = 'Failed to convert enquiry. ';
            if (error.data) {
                if (typeof error.data === 'string') {
                    errorMsg += error.data;
                } else if (error.data.detail) {
                    errorMsg += error.data.detail;
                } else {
                    const errors = [];
                    for (const [key, value] of Object.entries(error.data)) {
                        if (Array.isArray(value)) {
                            errors.push(`${key}: ${value.join(', ')}`);
                        } else {
                            errors.push(`${key}: ${value}`);
                        }
                    }
                    errorMsg += errors.join('; ');
                }
            } else {
                errorMsg += error.message || 'Please try again.';
            }
            this.showAlert(errorMsg, 'danger');
        }
    }
};

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    EnquiryForm.init();
});
