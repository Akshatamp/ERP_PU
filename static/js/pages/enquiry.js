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

        // Edit modal
        document.getElementById('closeModal').addEventListener('click', () => this.closeModal());
        document.getElementById('cancelEdit').addEventListener('click', () => this.closeModal());
        document.getElementById('editEnquiryForm').addEventListener('submit', (e) => this.handleEditSubmit(e));

        // Convert modal
        document.getElementById('closeConvertModal').addEventListener('click', () => this.closeConvertModal());
        document.getElementById('cancelConvert').addEventListener('click', () => this.closeConvertModal());
        document.getElementById('convertForm').addEventListener('submit', (e) => this.handleConvertSubmit(e));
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
        // Map field names to input IDs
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

        const inputId = fieldMap[fieldName];
        if (!inputId) return;

        const inputElement = document.getElementById(inputId);
        if (!inputElement) return;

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
        const formGroup = inputElement.closest('.form-group');
        if (formGroup) {
            formGroup.appendChild(errorElement);
            inputElement.style.borderColor = 'var(--danger)';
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
        const fieldIds = ['studentName', 'parentName', 'contactNo1', 'contactNo2', 'emailId', 'schoolName', 'percentage', 'pucCourse', 'remarks'];
        fieldIds.forEach(id => this.clearFieldError(id));
    },

    async validateEmail(email) {
        // Clear previous error for email field
        this.clearFieldError('emailId');

        // Skip validation if email is empty
        if (!email || email.trim() === '') {
            return;
        }

        try {
            // Check if email already exists
            const response = await Api.get('/enquiry/');
            const enquiries = response.results || response;
            const emailExists = enquiries.some(e => e.email_id && e.email_id.toLowerCase() === email.toLowerCase());

            if (emailExists) {
                this.showFieldError('email_id', 'An enquiry with this email already exists.');
            }
        } catch (error) {
            console.error('Email validation error:', error);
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
                cycleSelect.innerHTML += `<option value="${cycle.id}">${cycle.name} - ${cycle.program_short_name}</option>`;
            });

            // Load programs
            const programsResponse = await Api.get('/academic/programs/');
            const programs = programsResponse.results || programsResponse;

            const programSelects = [document.getElementById('convertProgram1'), document.getElementById('convertProgram2')];
            programSelects.forEach(select => {
                select.innerHTML = '<option value="">-- Select Program --</option>';
                programs.forEach(program => {
                    select.innerHTML += `<option value="${program.id}">${program.name} (${program.short_name})</option>`;
                });
            });
        } catch (error) {
            console.error('Failed to load admission cycles and programs:', error);
            this.showAlert('Failed to load admission data. Please try again.', 'danger');
        }
    },

    closeConvertModal() {
        const modal = document.getElementById('convertModal');
        modal.style.display = 'none';
        modal.classList.remove('active');
        document.getElementById('convertForm').reset();
    },

    async handleConvertSubmit(e) {
        e.preventDefault();

        const id = document.getElementById('convertEnquiryId').value;
        const formData = {
            admission_cycle: parseInt(document.getElementById('convertAdmissionCycle').value),
            program_preference_1: parseInt(document.getElementById('convertProgram1').value),
            program_preference_2: document.getElementById('convertProgram2').value ? parseInt(document.getElementById('convertProgram2').value) : null,
            date_of_birth: document.getElementById('convertDob').value,
            gender: document.getElementById('convertGender').value,
            category: document.getElementById('convertCategory').value,
            previous_board: document.getElementById('convertBoard').value,
            previous_qualification: document.getElementById('convertQualification').value
        };

        try {
            const response = await Api.post(`/enquiry/${id}/convert-to-application/`, formData);
            this.showSuccessAlert(`Enquiry converted successfully! Application Number: ${response.application_number}`);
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
