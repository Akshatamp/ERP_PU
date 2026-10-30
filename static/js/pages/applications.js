/**
 * Admission Applications Management
 * Handles CRUD operations for admission applications and merit list generation
 */

const Applications = {
    cyclesUrl: '/admissions/cycles/',
    applicationsUrl: '/admissions/applications/',
    data: [],
    selectedIds: [],
    filters: {
        search: '',
        cycle: '',
        status: '',
        category: ''
    },
    currentPage: 1,
    pageSize: 10,
    allData: [], // Store all data for printing
    isPrintingMode: false,

    init() {
        // Set max date for DOB and other past dates
        Utils.setMaxDateForPastDates();

        // Excel bulk import
        ImportHelper.init({
            importUrl: '/admissions/applications/import/',
            templateUrl: '/admissions/applications/import/template/',
            filename: 'admission_applications_import_template.xlsx',
            roles: ['super_admin', 'admin_staff'],
            onComplete: () => this.loadData(),
        });

        this.setupEventListeners();
        this.setupPrintListeners();
        this.loadCycles();
        this.loadPrograms();
        this.loadData();
        this.checkPermissions();
    },

    setupPrintListeners() {
        // Load all data before printing
        window.addEventListener('beforeprint', async () => {
            console.log('Before print - loading all data');
            await this.loadAllDataForPrint();
        });

        // Restore normal view after printing
        window.addEventListener('afterprint', () => {
            console.log('After print - restoring view');
            this.restoreAfterPrint();
        });

        // Fallback: restore view after 30 seconds if afterprint doesn't fire (user cancelled)
        let restoreTimeout;
        window.addEventListener('beforeprint', () => {
            clearTimeout(restoreTimeout);
            restoreTimeout = setTimeout(() => {
                if (this.isPrintingMode) {
                    console.log('Print fallback timeout - restoring view');
                    this.restoreAfterPrint();
                }
            }, 30000);
        });
    },

    checkPermissions() {
        const role = typeof Auth !== 'undefined' ? Auth.getRole() : localStorage.getItem('userRole');
        if (role === 'platform_admin' || role === 'super_admin' || role === 'admin_staff' || role === 'principal') {
            document.getElementById('addBtn').style.display = 'inline-flex';
            document.getElementById('generateMeritBtn').style.display = 'inline-flex';
            document.getElementById('bulkActionsBar').style.display = 'none';
            document.querySelectorAll('.js-admin-only').forEach(btn => btn.style.display = 'inline-flex');
        }
    },

    setupEventListeners() {
        // Search and filters
        document.getElementById('searchInput').addEventListener('input', (e) => {
            this.filters.search = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('cycleFilter').addEventListener('change', (e) => {
            this.filters.cycle = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.filters.status = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('categoryFilter').addEventListener('change', (e) => {
            this.filters.category = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('resetFilters').addEventListener('click', () => {
            this.filters = { search: '', cycle: '', status: '', category: '' };
            document.getElementById('searchInput').value = '';
            document.getElementById('cycleFilter').value = '';
            document.getElementById('statusFilter').value = '';
            document.getElementById('categoryFilter').value = '';
            this.currentPage = 1;
            this.loadData();
        });

        // Select all checkbox
        document.getElementById('selectAllCheckbox').addEventListener('change', (e) => {
            this.selectedIds = e.target.checked ?
                this.data.filter(item => item.status === 'applied' || item.status === 'shortlisted')
                    .map(item => item.id) : [];
            this.updateBulkActions();
            this.renderTable();
        });

        // Apply status button
        document.getElementById('applyStatusBtn').addEventListener('click', () => {
            this.applyBulkStatus();
        });

        // Form submission
        document.getElementById('saveBtn').addEventListener('click', () => {
            this.saveData();
        });

        // Generate merit list
        document.getElementById('generateMeritListBtn').addEventListener('click', () => {
            this.generateMeritList();
        });
    },

    async loadCycles() {
        try {
            const data = await Api.get(this.cyclesUrl);

            const filterSelect = document.getElementById('cycleFilter');
            const formSelect = document.getElementById('admission_cycle');
            const meritSelect = document.getElementById('meritCycleSelect');

            filterSelect.innerHTML = '<option value="">All Cycles</option>';
            formSelect.innerHTML = '<option value="">Select Cycle</option>';
            meritSelect.innerHTML = '<option value="">Select Cycle</option>';

            (data.results || data).forEach(cycle => {
                const option = `<option value="${cycle.id}">${this.escapeHtml(cycle.name)}</option>`;
                filterSelect.innerHTML += option;
                formSelect.innerHTML += option;
                meritSelect.innerHTML += option;
            });
        } catch (error) {
            console.error('Failed to load cycles:', error);
        }
    },

    async loadPrograms() {
        try {
            const data = await Api.get('/academic/programs/');

            const pref1Select = document.getElementById('program_preference_1');

            pref1Select.innerHTML = '<option value="">Select Program</option>';

            data.results.forEach(program => {
                const option = `<option value="${program.id}">${program.short_name} - ${program.name}</option>`;
                pref1Select.innerHTML += option;
            });
        } catch (error) {
            console.error('Failed to load programs:', error);
        }
    },

    async loadData() {
        try {
            const params = new URLSearchParams();
            if (this.filters.search) params.append('search', this.filters.search);
            if (this.filters.cycle) params.append('admission_cycle', this.filters.cycle);
            if (this.filters.status) params.append('status', this.filters.status);
            if (this.filters.category) params.append('category', this.filters.category);
            params.append('page', this.currentPage);
            params.append('page_size', this.pageSize);

            const data = await Api.get(`${this.applicationsUrl}?${params}`);

            this.data = data.results || data;
            this.renderTable();
            this.renderPagination(data.count);
        } catch (error) {
            console.error('Failed to load applications:', error);
            document.getElementById('table-body').innerHTML =
                '<tr><td colspan="8" class="text-center text-danger">Failed to load data</td></tr>';
        }
    },

    renderTable() {
        const tbody = document.getElementById('table-body');

        if (this.data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center">No applications found</td></tr>';
            return;
        }

        tbody.innerHTML = this.data.map(app => {
            const statusClass = this.getStatusClass(app.status);
            const isSelected = this.selectedIds.includes(app.id);
            const canSelect = app.status === 'applied' || app.status === 'shortlisted';

            return `
                <tr>
                    <td class="checkbox-column">
                        <input type="checkbox" class="app-checkbox"
                               data-id="${app.id}" ${isSelected ? 'checked' : ''}
                               ${!canSelect ? 'disabled' : ''}
                               onchange="Applications.toggleSelection(${app.id}, this.checked)">
                    </td>
                    <td><strong>${this.escapeHtml(app.application_number)}</strong></td>
                    <td>${this.escapeHtml(app.full_name || `${app.first_name || ''} ${app.last_name || ''}`)}</td>
                    <td>${this.escapeHtml(app.cycle_name || '-')}</td>
                    <td>
                        <div class="text-sm">${this.escapeHtml(app.program_preference_1_name || '-')}</div>
                    </td>
                    <td>${app.category_display || app.category || '-'}</td>
                    <td><span class="badge ${statusClass}">${app.status_display || app.status}</span></td>
                    <td>
                        <button class="btn btn-sm btn-info" onclick="Applications.viewDetails(${app.id})">
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="btn btn-sm btn-primary js-admin-only" onclick="Applications.editItem(${app.id})" style="display: none;">
                            <i class="fas fa-edit"></i>
                        </button>
                        ${this.canEnroll(app.status) ? `
                        <button class="btn btn-sm btn-success js-admin-only" onclick="Applications.convertToEnrolled(${app.id})" style="display: none;" title="Convert to Enrolled">
                            <i class="fas fa-user-graduate"></i> Enroll
                        </button>` : ''}
                    </td>
                </tr>
            `;
        }).join('');

        // Show admin-only buttons
        const role = typeof Auth !== 'undefined' ? Auth.getRole() : localStorage.getItem('userRole');
        if (role === 'platform_admin' || role === 'super_admin' || role === 'admin_staff' || role === 'principal') {
            document.querySelectorAll('.js-admin-only').forEach(btn => btn.style.display = 'inline-flex');
        }
    },

    renderPagination(totalCount) {
        const container = document.getElementById('pagination-container');
        const totalPages = Math.ceil(totalCount / this.pageSize);

        if (totalPages <= 1) {
            container.innerHTML = '';
            return;
        }

        let html = '<div class="pagination">';
        html += `<button class="btn btn-sm btn-secondary" ${this.currentPage === 1 ? 'disabled' : ''}
                  onclick="Applications.goToPage(${this.currentPage - 1})">
                    <i class="fas fa-chevron-left"></i>
                 </button>`;

        for (let i = 1; i <= totalPages; i++) {
            if (i === 1 || i === totalPages || (i >= this.currentPage - 1 && i <= this.currentPage + 1)) {
                html += `<button class="btn btn-sm ${i === this.currentPage ? 'btn-primary' : 'btn-secondary'}"
                          onclick="Applications.goToPage(${i})">${i}</button>`;
            } else if (i === this.currentPage - 2 || i === this.currentPage + 2) {
                html += '<span>...</span>';
            }
        }

        html += `<button class="btn btn-sm btn-secondary" ${this.currentPage === totalPages ? 'disabled' : ''}
                  onclick="Applications.goToPage(${this.currentPage + 1})">
                    <i class="fas fa-chevron-right"></i>
                 </button>`;
        html += '</div>';
        container.innerHTML = html;
    },

    goToPage(page) {
        this.currentPage = page;
        this.loadData();
    },

    toggleSelection(id, checked) {
        if (checked) {
            if (!this.selectedIds.includes(id)) {
                this.selectedIds.push(id);
            }
        } else {
            this.selectedIds = this.selectedIds.filter(sid => sid !== id);
        }
        this.updateBulkActions();
    },

    updateBulkActions() {
        const bulkBar = document.getElementById('bulkActionsBar');
        const countSpan = document.getElementById('selectedCount');
        const selectAllCheckbox = document.getElementById('selectAllCheckbox');

        countSpan.textContent = this.selectedIds.length;

        if (this.selectedIds.length > 0) {
            bulkBar.style.display = 'flex';
        } else {
            bulkBar.style.display = 'none';
        }

        // Update select all checkbox state
        const selectableCount = this.data.filter(item =>
            item.status === 'applied' || item.status === 'shortlisted'
        ).length;

        selectAllCheckbox.checked = selectableCount > 0 &&
            this.selectedIds.length === selectableCount;
    },

    async applyBulkStatus() {
        const newStatus = document.getElementById('bulkStatusSelect').value;
        if (!newStatus) {
            alert('Please select a status to apply');
            return;
        }

        if (this.selectedIds.length === 0) {
            alert('Please select at least one application');
            return;
        }

        if (!confirm(`Change status of ${this.selectedIds.length} applications to ${newStatus}?`)) {
            return;
        }

        try {
            console.log('Sending bulk status update request:', {
                application_ids: this.selectedIds,
                new_status: newStatus
            });

            const response = await Api.post('/admissions/applications/update-status/', {
                application_ids: this.selectedIds,
                new_status: newStatus
            });

            console.log('Bulk status update response:', response);

            // Check if the update was successful
            if (!response.success && response.updated_count === 0) {
                alert('Failed to update application status. Please try again.');
                return;
            }

            // Only clear selection and reload if we actually updated something
            if (response.updated_count > 0) {
                this.selectedIds = [];
                this.updateBulkActions();
                this.loadData();
            }

            // 207 multi-status: some applications succeeded, some failed
            if (response.errors && response.errors.length > 0) {
                alert('Some applications could not be updated:\n' + response.errors.join('\n'));
                return;
            }

            // Show centered popup for enrollment success
            if (newStatus === 'enrolled' && response.enrolled_count > 0) {
                Utils.showEnrollmentSuccessModal(response.enrolled_count, '', response.notification_ids);
            } else {
                this.showAlert('Status updated successfully');
            }
        } catch (error) {
            console.error('Failed to update status:', error);
            // Show more detailed error message
            let errorMsg = 'Failed to update status';
            if (error.data) {
                if (error.data.errors) {
                    errorMsg = 'Some applications could not be updated:\n' + error.data.errors.join('\n');
                } else if (error.data.error) {
                    errorMsg = 'Error: ' + error.data.error;
                } else if (error.data.detail) {
                    errorMsg = 'Error: ' + error.data.detail;
                }
            }
            alert(errorMsg);
        }
    },

    canEnroll(status) {
        return ['applied', 'shortlisted', 'waitlisted', 'offered', 'accepted'].includes(status);
    },

    async convertToEnrolled(id) {
        const app = this.data.find(a => a.id === id);
        const label = app ? app.application_number : `application #${id}`;

        if (!confirm(`Convert ${label} to Enrolled and create the student record?`)) {
            return;
        }

        try {
            const response = await Api.post('/admissions/applications/update-status/', {
                application_ids: [id],
                new_status: 'enrolled'
            });

            this.loadData();

            // 207 multi-status / error list: surface per-application failures
            if (response.errors && response.errors.length > 0) {
                alert('Enrollment failed:\n' + response.errors.join('\n'));
                return;
            }

            if (response.enrolled_count > 0) {
                Utils.showEnrollmentSuccessModal(response.enrolled_count, '', response.notification_ids);
            } else {
                this.showAlert(response.message || 'Application converted to Enrolled');
            }
        } catch (error) {
            console.error('Failed to convert to enrolled:', error);
            // Show detailed error message
            let errorMsg = 'Failed to convert to enrolled';

            // Log the full error object for debugging
            console.log('Full error object:', JSON.stringify(error, null, 2));

            if (error.data) {
                if (error.data.errors) {
                    errorMsg = 'Conversion errors:\n' + error.data.errors.join('\n');
                } else if (error.data.error) {
                    errorMsg = 'Error: ' + error.data.error;
                }
                // Handle detailed errors
                else if (error.data.detail) {
                    errorMsg = 'Error: ' + error.data.detail;
                }
                // Handle multi-status response with success but errors
                else if (error.data.success === false) {
                    errorMsg = 'Operation partially failed. Please check the following errors:\n';
                    if (error.data.errors && Array.isArray(error.data.errors)) {
                        errorMsg += error.data.errors.join('\n');
                    }
                }
            }

            // Show alert with the error message
            alert(errorMsg);
        }
    },

    openModal(id = null) {
        const modal = document.getElementById('applicationModal');
        const title = document.getElementById('modalTitle');
        const form = document.getElementById('applicationForm');

        form.reset();
        document.getElementById('applicationForm').dataset.id = '';

        if (id) {
            title.textContent = 'Edit Application';
            this.loadItemData(id);
        } else {
            title.textContent = 'New Application';
        }

        modal.style.display = 'flex';
    },

    closeModal() {
        document.getElementById('applicationModal').style.display = 'none';
    },

    openMeritModal() {
        document.getElementById('meritListModal').style.display = 'flex';
    },

    closeMeritModal() {
        document.getElementById('meritListModal').style.display = 'none';
    },

    async generateMeritList() {
        const cycleId = document.getElementById('meritCycleSelect').value;
        if (!cycleId) {
            alert('Please select an admission cycle');
            return;
        }

        try {
            const data = await Api.post('/admissions/merit-list/generate/', {
                cycle_id: parseInt(cycleId)
            });
            this.closeMeritModal();
            this.loadData();
            this.showAlert(`Merit list generated: ${data.total_ranked} applications ranked`);
        } catch (error) {
            console.error('Failed to generate merit list:', error);
            alert('Failed to generate merit list');
        }
    },

    async loadItemData(id) {
        try {
            const item = await Api.get(`${this.applicationsUrl}${id}/`);

            document.getElementById('application_id').value = item.id;
            document.getElementById('admission_cycle').value = item.admission_cycle || '';
            document.getElementById('first_name').value = item.first_name || '';
            document.getElementById('middle_name').value = item.middle_name || '';
            document.getElementById('last_name').value = item.last_name || '';
            document.getElementById('email').value = item.email || '';
            document.getElementById('phone').value = item.phone || '';
            document.getElementById('date_of_birth').value = item.date_of_birth || '';
            document.getElementById('gender').value = item.gender || '';
            document.getElementById('category').value = item.category || '';
            document.getElementById('program_preference_1').value = item.program_preference_1 || '';
            document.getElementById('entrance_exam_name').value = item.entrance_exam_name || '';
            document.getElementById('entrance_exam_rank').value = item.entrance_exam_rank || '';
            document.getElementById('previous_qualification').value = item.previous_qualification || '';
            document.getElementById('previous_percentage').value = item.previous_percentage || '';
            document.getElementById('remarks').value = item.remarks || '';
        } catch (error) {
            console.error('Failed to load application:', error);
        }
    },

    async saveData() {
        const form = document.getElementById('applicationForm');
        const id = form.dataset.id;
        const isEdit = !!id;

        const data = {
            admission_cycle: parseInt(document.getElementById('admission_cycle').value),
            first_name: document.getElementById('first_name').value,
            middle_name: document.getElementById('middle_name').value,
            last_name: document.getElementById('last_name').value,
            email: document.getElementById('email').value,
            phone: document.getElementById('phone').value,
            date_of_birth: document.getElementById('date_of_birth').value,
            gender: document.getElementById('gender').value,
            category: document.getElementById('category').value,
            program_preference_1: parseInt(document.getElementById('program_preference_1').value),
            entrance_exam_name: document.getElementById('entrance_exam_name').value,
            entrance_exam_rank: document.getElementById('entrance_exam_rank').value ?
                parseInt(document.getElementById('entrance_exam_rank').value) : null,
            previous_qualification: document.getElementById('previous_qualification').value,
            previous_percentage: document.getElementById('previous_percentage').value ?
                parseFloat(document.getElementById('previous_percentage').value) : null,
            remarks: document.getElementById('remarks').value
        };

        // Validation
        if (!data.admission_cycle || !data.first_name || !data.last_name ||
            !data.email || !data.phone || !data.date_of_birth ||
            !data.gender || !data.category || !data.program_preference_1) {
            alert('Please fill all required fields');
            return;
        }

        // Eligibility: previous percentage must be 35-100 (when provided)
        if (data.previous_percentage !== null &&
            (isNaN(data.previous_percentage) || data.previous_percentage < 35 || data.previous_percentage > 100)) {
            alert('Previous percentage must be between 35 and 100 (minimum 35% required)');
            document.getElementById('previous_percentage').focus();
            return;
        }

        try {
            const url = isEdit ? `${this.applicationsUrl}${id}/` : this.applicationsUrl;
            if (isEdit) {
                await Api.put(url, data);
            } else {
                await Api.post(url, data);
            }
            this.closeModal();
            this.loadData();
            this.showAlert(isEdit ? 'Application updated successfully' : 'Application created successfully');
        } catch (error) {
            console.error('Failed to save:', error);
            alert('Failed to save application');
        }
    },

    async viewDetails(id) {
        window.location.href = `/admissions/applications/${id}/detail/`;
    },

    editItem(id) {
        window.location.href = `/admissions/applications/${id}/edit/`;
    },

    getStatusClass(status) {
        const classes = {
            'applied': 'badge-info',
            'shortlisted': 'badge-primary',
            'waitlisted': 'badge-warning',
            'offered': 'badge-success',
            'accepted': 'badge-success',
            'rejected': 'badge-danger',
            'cancelled': 'badge-secondary'
        };
        return classes[status] || 'badge-secondary';
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },

    showAlert(message) {
        console.log(message);
    },

    /**
     * Load all data (without pagination) for printing
     */
    async loadAllDataForPrint() {
        try {
            const params = new URLSearchParams();
            if (this.filters.search) params.append('search', this.filters.search);
            if (this.filters.cycle) params.append('admission_cycle', this.filters.cycle);
            if (this.filters.status) params.append('status', this.filters.status);
            if (this.filters.category) params.append('category', this.filters.category);
            // Load all data by setting a very large page_size
            params.append('page_size', 10000);

            const data = await Api.get(`${this.applicationsUrl}?${params}`);

            // Store current state
            this.allData = this.data.slice();
            this.isPrintingMode = true;

            // Render all data without pagination
            this.data = data.results || data;
            this.renderAllForPrint();
        } catch (error) {
            console.error('Failed to load all data for print:', error);
            alert('Failed to load all data for printing');
        }
    },

    /**
     * Render table without pagination for printing
     */
    renderAllForPrint() {
        const tbody = document.getElementById('table-body');
        const paginationContainer = document.getElementById('pagination-container');

        if (this.data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center">No applications found</td></tr>';
            return;
        }

        // Hide pagination during print
        if (paginationContainer) {
            paginationContainer.style.display = 'none';
        }

        tbody.innerHTML = this.data.map(app => {
            const statusClass = this.getStatusClass(app.status);

            return `
                <tr>
                    <td><!-- Checkbox hidden for print --></td>
                    <td><strong>${this.escapeHtml(app.application_number)}</strong></td>
                    <td>${this.escapeHtml(app.full_name || `${app.first_name || ''} ${app.last_name || ''}`)}</td>
                    <td>${this.escapeHtml(app.cycle_name || '-')}</td>
                    <td>
                        <div class="text-sm">${this.escapeHtml(app.program_preference_1_name || '-')}</div>
                    </td>
                    <td>${app.category_display || app.category || '-'}</td>
                    <td><span class="badge ${statusClass}">${app.status_display || app.status}</span></td>
                    <td><!-- Actions hidden for print --></td>
                </tr>
            `;
        }).join('');
    },

    /**
     * Restore normal view after printing
     */
    restoreAfterPrint() {
        if (this.isPrintingMode) {
            this.isPrintingMode = false;
            this.data = this.allData;
            this.allData = [];
            this.currentPage = 1;

            // Show pagination again
            const paginationContainer = document.getElementById('pagination-container');
            if (paginationContainer) {
                paginationContainer.style.display = '';
            }

            this.loadData();
        }
    }
};
