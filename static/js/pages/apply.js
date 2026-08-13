/**
 * Public Admission Application Form
 * Handles the submission of new admission applications
 */

const Apply = {
    init() {
        console.log('Apply page initialized');

        // Set max date for DOB and other past dates
        if (typeof Utils !== 'undefined' && Utils.setMaxDateForPastDates) {
            Utils.setMaxDateForPastDates();
        }

        this.bindEvents();
    },

    bindEvents() {
        const form = document.getElementById('applicationForm');
        const submitBtn = document.getElementById('submitBtn');

        // Category "Other" toggle (radio buttons)
        const categoryOtherRadio = document.getElementById('category_other');
        const otherCategoryContainer = document.getElementById('otherCategoryContainer');
        const categoryOtherText = document.getElementById('category_other_text');

        if (categoryOtherRadio && otherCategoryContainer) {
            categoryOtherRadio.addEventListener('change', (e) => {
                if (e.target.checked) {
                    otherCategoryContainer.style.display = 'block';
                    categoryOtherText.setAttribute('required', 'required');
                } else {
                    otherCategoryContainer.style.display = 'none';
                    categoryOtherText.removeAttribute('required');
                    categoryOtherText.value = '';
                }
            });

            // Also handle when other category options are deselected
            const allCategoryRadios = document.querySelectorAll('input[name="category"]');
            allCategoryRadios.forEach(radio => {
                radio.addEventListener('change', (e) => {
                    if (e.target.value !== 'other') {
                        otherCategoryContainer.style.display = 'none';
                        categoryOtherText.removeAttribute('required');
                        categoryOtherText.value = '';
                    }
                });
            });
        }

        // Previous Board "Other" toggle (radio buttons)
        const boardOtherRadio = document.getElementById('board_other');
        const otherBoardContainer = document.getElementById('otherBoardContainer');
        const previousBoardOther = document.getElementById('previous_board_other');

        if (boardOtherRadio && otherBoardContainer) {
            boardOtherRadio.addEventListener('change', (e) => {
                if (e.target.checked) {
                    otherBoardContainer.style.display = 'block';
                    previousBoardOther.setAttribute('required', 'required');
                } else {
                    otherBoardContainer.style.display = 'none';
                    previousBoardOther.removeAttribute('required');
                    previousBoardOther.value = '';
                }
            });

            // Also handle when other board options are deselected
            const allBoardRadios = document.querySelectorAll('input[name="previous_board"]');
            allBoardRadios.forEach(radio => {
                radio.addEventListener('change', (e) => {
                    if (e.target.value !== 'other') {
                        otherBoardContainer.style.display = 'none';
                        previousBoardOther.removeAttribute('required');
                        previousBoardOther.value = '';
                    }
                });
            });
        }

        // Real-time validation for previous percentage
        const percentageInput = document.getElementById('previous_percentage');
        if (percentageInput) {
            percentageInput.addEventListener('input', (e) => {
                const input = e.target;
                const value = input.value.trim();
                const group = input.closest('.form-group') || input.closest('.col-md-6');

                // Remove existing error
                const existingError = group.querySelector('.field-error');
                if (existingError) {
                    existingError.remove();
                }
                input.style.borderColor = '';

                // Validate if value is not empty
                if (value) {
                    const numValue = parseFloat(value);
                    if (!isNaN(numValue)) {
                        if (numValue > 100) {
                            // Create error message element
                            const errorElement = document.createElement('div');
                            errorElement.className = 'field-error';
                            errorElement.style.color = '#dc2626';
                            errorElement.style.fontSize = '12px';
                            errorElement.style.marginTop = '4px';
                            errorElement.textContent = 'Percentage must be 100 or less';

                            if (group) {
                                group.appendChild(errorElement);
                                input.style.borderColor = '#dc2626';
                            }
                        } else if (numValue < 0) {
                            // Create error message element
                            const errorElement = document.createElement('div');
                            errorElement.className = 'field-error';
                            errorElement.style.color = '#dc2626';
                            errorElement.style.fontSize = '12px';
                            errorElement.style.marginTop = '4px';
                            errorElement.textContent = 'Percentage cannot be negative';

                            if (group) {
                                group.appendChild(errorElement);
                                input.style.borderColor = '#dc2626';
                            }
                        }
                    }
                }
            });
        }

        if (form && submitBtn) {
            submitBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.handleSubmit();
            });
        }
    },

    /**
     * Validate email format
     */
    validateEmail(email) {
        const emailRegex = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
        return emailRegex.test(email);
    },

    /**
     * Validate phone number (10 digits)
     */
    validatePhone(phone) {
        const phoneRegex = /^[6-9]\d{9}$/;
        return phoneRegex.test(phone);
    },

    /**
     * Check if email already exists
     */
    async checkEmailExists(email) {
        try {
            const response = await fetch(`/admissions/check-email/?email=${encodeURIComponent(email)}`);
            const data = await response.json();
            return data.exists || false;
        } catch (error) {
            console.error('Error checking email:', error);
            return false;
        }
    },

    /**
     * Check if phone already exists
     */
    async checkPhoneExists(phone) {
        try {
            const response = await fetch(`/admissions/check-phone/?phone=${encodeURIComponent(phone)}`);
            const data = await response.json();
            return data.exists || false;
        } catch (error) {
            console.error('Error checking phone:', error);
            return false;
        }
    },

    async handleSubmit() {
        const form = document.getElementById('applicationForm');
        const submitBtn = document.getElementById('submitBtn');
        const errorDiv = document.getElementById('formError');
        const successDiv = document.getElementById('formSuccess');

        // Reset messages
        errorDiv.style.display = 'none';
        successDiv.style.display = 'none';

        // Validate basic required fields (text inputs)
        const basicFields = ['first_name', 'last_name', 'email', 'phone', 'date_of_birth', 'admission_cycle', 'program_preference_1'];
        for (const fieldId of basicFields) {
            const field = document.getElementById(fieldId);
            if (field && field.hasAttribute('required') && !field.value.trim()) {
                errorDiv.textContent = 'Please fill in all required fields';
                errorDiv.style.display = 'block';
                field.focus();
                return;
            }
        }

        // Get form values
        const firstName = document.getElementById('first_name')?.value?.trim() || '';
        const lastName = document.getElementById('last_name')?.value?.trim() || '';
        const email = document.getElementById('email')?.value?.trim() || '';
        const phone = document.getElementById('phone')?.value?.trim() || '';
        const dateOfBirth = document.getElementById('date_of_birth')?.value || '';

        // Get gender from radio buttons
        const gender = document.querySelector('input[name="gender"]:checked')?.value || '';

        // Get category from radio buttons
        const category = document.querySelector('input[name="category"]:checked')?.value || '';
        const categoryOther = document.getElementById('category_other_text')?.value?.trim() || '';

        // Get previous board from radio buttons
        const previousBoard = document.querySelector('input[name="previous_board"]:checked')?.value || '';
        const previousBoardOther = document.getElementById('previous_board_other')?.value?.trim() || '';

        const admissionCycle = document.getElementById('admission_cycle')?.value || '';
        const programPreference1 = document.getElementById('program_preference_1')?.value || '';
        const programPreference2 = document.getElementById('program_preference_2')?.value || null;
        const entranceExamName = document.getElementById('entrance_exam_name')?.value?.trim() || '';
        const entranceExamRank = document.getElementById('entrance_exam_rank')?.value || '';
        const previousQualification = document.getElementById('previous_qualification')?.value?.trim() || '';
        const previousPercentage = document.getElementById('previous_percentage')?.value || '';
        const remarks = document.getElementById('remarks')?.value?.trim() || '';

        // Validate required fields
        if (!firstName || !lastName || !email || !phone || !dateOfBirth ||
            !gender || !category || !previousBoard || !admissionCycle || !programPreference1) {
            errorDiv.textContent = 'Please fill in all required fields';
            errorDiv.style.display = 'block';
            return;
        }

        // Validate "Other" category
        if (category === 'other' && !categoryOther) {
            errorDiv.textContent = 'Please specify your category when "Other" is selected';
            errorDiv.style.display = 'block';
            document.getElementById('category_other_text').focus();
            return;
        }

        // Validate "Other" board
        if (previousBoard === 'other' && !previousBoardOther) {
            errorDiv.textContent = 'Please specify your board when "Other" is selected';
            errorDiv.style.display = 'block';
            document.getElementById('previous_board_other').focus();
            return;
        }

        // Validate previous percentage (if provided)
        if (previousPercentage) {
            const percentageValue = parseFloat(previousPercentage);
            if (isNaN(percentageValue) || percentageValue < 0 || percentageValue > 100) {
                errorDiv.textContent = 'Previous percentage must be between 0 and 100';
                errorDiv.style.display = 'block';
                document.getElementById('previous_percentage').focus();
                return;
            }
        }

        // Validate email format
        if (!this.validateEmail(email)) {
            errorDiv.textContent = 'Please enter a valid email address';
            errorDiv.style.display = 'block';
            document.getElementById('email').focus();
            return;
        }

        // Validate phone format (10 digits, starts with 6-9)
        if (!this.validatePhone(phone)) {
            errorDiv.textContent = 'Please enter a valid 10-digit phone number starting with 6, 7, 8, or 9';
            errorDiv.style.display = 'block';
            document.getElementById('phone').focus();
            return;
        }

        // Show loading state
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Validating...';

        try {
            // Check if email already exists
            const emailExists = await this.checkEmailExists(email);
            if (emailExists) {
                errorDiv.textContent = 'This email address is already registered. Please use a different email or login to check your application status.';
                errorDiv.style.display = 'block';
                document.getElementById('email').focus();
                return;
            }

            // Check if phone already exists
            const phoneExists = await this.checkPhoneExists(phone);
            if (phoneExists) {
                errorDiv.textContent = 'This phone number is already registered. Please use a different phone number.';
                errorDiv.style.display = 'block';
                document.getElementById('phone').focus();
                return;
            }

            // Update loading state
            submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';

            // Collect form data
            const formData = {
                first_name: firstName,
                middle_name: document.getElementById('middle_name')?.value?.trim() || '',
                last_name: lastName,
                email: email,
                phone: phone,
                date_of_birth: dateOfBirth,
                gender: gender,
                category: category === 'other' ? categoryOther : category,
                previous_board: previousBoard === 'other' ? previousBoardOther : previousBoard,
                admission_cycle: admissionCycle,
                program_preference_1: programPreference1,
                program_preference_2: programPreference2,
                entrance_exam_name: entranceExamName,
                entrance_exam_rank: entranceExamRank,
                previous_qualification: previousQualification,
                previous_percentage: previousPercentage,
                remarks: remarks
            };

            // Submit application
            const response = await fetch('/admissions/applications/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(formData)
            });

            const data = await response.json();

            if (response.ok) {
                successDiv.innerHTML = `
                    <strong>Application Submitted Successfully!</strong><br>
                    Your application has been received. You will receive a confirmation email shortly.
                    <br><br>
                    Application ID: <strong>${data.id || data.application_id || 'Pending'}</strong>
                `;
                successDiv.style.display = 'block';
                form.reset();

                // Hide other containers
                document.getElementById('otherCategoryContainer').style.display = 'none';
                document.getElementById('otherBoardContainer').style.display = 'none';

                // Scroll to success message
                successDiv.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            } else {
                throw new Error(data.detail || data.message || 'Failed to submit application');
            }
        } catch (error) {
            console.error('Error submitting application:', error);
            errorDiv.textContent = error.message || 'Failed to submit application. Please try again.';
            errorDiv.style.display = 'block';
            errorDiv.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Application';
        }
    }
};

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    Apply.init();
});
