const Designations = {
    state: {
        designations: [],
        departments: [],
        editingId: null,
        pagination: {
            count: 0,
            next: null,
            previous: null,
            currentPage: 1,
            totalPages: 1,
            pageSize: 25
        }
    },

    init() {
        if (!Auth.requireAuth()) return;
        this.bindEvents();
        this.loadDepartments();
        this.loadData();
    },

    bindEvents() {
        document.getElementById('addDesignationBtn').addEventListener('click', () => this.openModal());
        document.getElementById('designationSubmitBtn').addEventListener('click', (e) => {
            e.preventDefault();
            this.handleSubmit();
        });

        // Filters
        document.getElementById('deptFilter').addEventListener('change', () => this.loadData(1));
        document.getElementById('statusFilter').addEventListener('change', () => this.loadData(1));

        // Pagination controls
        document.getElementById('prevPageBtn').addEventListener('click', () => {
            if (this.state.pagination.currentPage > 1) {
                this.loadData(this.state.pagination.currentPage - 1);
            }
        });

        document.getElementById('nextPageBtn').addEventListener('click', () => {
            if (this.state.pagination.currentPage < this.state.pagination.totalPages) {
                this.loadData(this.state.pagination.currentPage + 1);
            }
        });
    },

    async loadDepartments() {
        try {
            const response = await Api.get('/academic/departments/');
            this.state.departments = response.results || response;

            // Populate department selects
            const populateSelect = (selectId) => {
                const select = document.getElementById(selectId);
                if (!select) return;
                select.innerHTML = '<option value="">General (All Departments)</option>';
                this.state.departments.forEach(dept => {
                    const option = document.createElement('option');
                    option.value = dept.id;
                    option.textContent = dept.name;
                    select.appendChild(option);
                });
            };

            populateSelect('designationDept');
            populateSelect('deptFilter');
        } catch (error) {
            console.error('Failed to load departments:', error);
        }
    },

    async loadData(page = 1) {
        try {
            const params = {
                page: page,
                page_size: this.state.pagination.pageSize
            };
            const deptFilter = document.getElementById('deptFilter').value;
            const statusFilter = document.getElementById('statusFilter').value;

            if (deptFilter) params.department = deptFilter;
            if (statusFilter !== '') params.is_active = statusFilter === 'true';

            const response = await Api.get('/hr/designations/', params);
            this.state.designations = response.results || [];

            // Update pagination state
            this.state.pagination = {
                count: response.count || 0,
                next: response.next,
                previous: response.previous,
                currentPage: page,
                totalPages: Math.ceil((response.count || 0) / this.state.pagination.pageSize),
                pageSize: this.state.pagination.pageSize
            };

            this.renderTable();
            this.renderPagination();
        } catch (error) {
            console.error('Failed to load designations:', error);
            Utils.showError('designationsTableBody', 'Failed to load designations');
        }
    },

    renderTable() {
        const tbody = document.getElementById('designationsTableBody');
        if (!this.state.designations.length) {
            tbody.innerHTML = '<tr><td colspan="6" class="text-center text-secondary">No designations found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.designations.map(d => `
            <tr>
                <td><span class="badge badge-info">${Utils.escapeHtml(d.code)}</span></td>
                <td><strong>${Utils.escapeHtml(d.title)}</strong></td>
                <td>${d.department_name ? Utils.escapeHtml(d.department_name) : '<span class="text-secondary">General</span>'}</td>
                <td>₹${(d.min_salary || 0).toLocaleString()} - ₹${(d.max_salary || 0).toLocaleString()}</td>
                <td>${Utils.getStatusBadge(d.is_active ? 'active' : 'inactive')}</td>
                <td>
                    <button class="btn btn-sm btn-primary" onclick="Designations.edit(${d.id})" ${!Auth.hasAnyRole('super_admin', 'admin_staff', 'hr_manager') ? 'disabled' : ''}>
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="Designations.delete(${d.id})" ${!Auth.hasRole('super_admin') ? 'disabled' : ''}>
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>
        `).join('');
    },

    renderPagination() {
        const pagination = this.state.pagination;
        const prevBtn = document.getElementById('prevPageBtn');
        const nextBtn = document.getElementById('nextPageBtn');
        const pageInfo = document.getElementById('paginationInfo');
        const pageNumbers = document.getElementById('pageNumbers');

        // Calculate start and end indices
        const startIndex = (pagination.currentPage - 1) * pagination.pageSize + 1;
        const endIndex = Math.min(pagination.currentPage * pagination.pageSize, pagination.count);

        // Update info text
        pageInfo.textContent = `Showing ${startIndex}-${endIndex} of ${pagination.count} entries`;

        // Update button states
        prevBtn.disabled = pagination.currentPage <= 1;
        nextBtn.disabled = pagination.currentPage >= pagination.totalPages;

        // Generate page numbers
        let pageHTML = '';
        const maxPagesToShow = 5;
        let startPage = Math.max(1, pagination.currentPage - Math.floor(maxPagesToShow / 2));
        let endPage = Math.min(pagination.totalPages, startPage + maxPagesToShow - 1);

        if (endPage - startPage < maxPagesToShow - 1) {
            startPage = Math.max(1, endPage - maxPagesToShow + 1);
        }

        for (let i = startPage; i <= endPage; i++) {
            pageHTML += `<button class="page-btn ${i === pagination.currentPage ? 'active' : ''}" data-page="${i}">${i}</button>`;
        }

        pageNumbers.innerHTML = pageHTML;

        // Add click handlers to page number buttons
        pageNumbers.querySelectorAll('.page-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const page = parseInt(btn.dataset.page);
                this.loadData(page);
            });
        });
    },

    openModal(id = null) {
        this.state.editingId = id;
        const modal = document.getElementById('designationModal');
        const title = document.getElementById('designationModalTitle');

        title.textContent = id ? 'Edit Designation' : 'Add Designation';

        if (id) {
            const designation = this.state.designations.find(d => d.id === id);
            if (designation) {
                document.getElementById('designationId').value = designation.id;
                document.getElementById('designationCode').value = designation.code;
                document.getElementById('designationTitle').value = designation.title;
                document.getElementById('designationDept').value = designation.department?.id || '';
                document.getElementById('designationStatus').value = designation.is_active ? 'true' : 'false';
                document.getElementById('designationMinSalary').value = designation.min_salary || '';
                document.getElementById('designationMaxSalary').value = designation.max_salary || '';
                document.getElementById('designationDescription').value = designation.description || '';
            }
        } else {
            document.getElementById('designationForm').reset();
            document.getElementById('designationId').value = '';
            document.getElementById('designationStatus').value = 'true';
        }

        this.clearErrors();
        modal.classList.add('active');
    },

    edit(id) {
        this.openModal(id);
    },

    async delete(id) {
        const designation = this.state.designations.find(d => d.id === id);
        if (!designation) return;

        // Confirm deletion
        const confirmed = confirm(
            `Are you sure you want to delete the designation "${designation.title}"?\n\n` +
            `This action cannot be undone.`
        );

        if (!confirmed) return;

        try {
            const response = await Api.delete(`/hr/designations/${id}/`);

            // Success - 204 No Content
            if (response === null) {
                Utils.showToast('Designation deleted successfully', 'success');
                this.loadData();
                return;
            }
        } catch (error) {
            console.error('Failed to delete designation:', error);

            // Handle different error types
            if (error.status === 400) {
                // Bad Request - likely protected/related objects
                const detail = error.data?.detail || 'Cannot delete designation: it is in use.';
                Utils.showToast(detail, 'danger');
            } else if (error.status === 403) {
                Utils.showToast('You do not have permission to delete designations.', 'danger');
            } else if (error.status === 404) {
                Utils.showToast('Designation not found.', 'danger');
            } else {
                Utils.showToast('Failed to delete designation. Please try again.', 'danger');
            }
        }
    },

    async handleSubmit() {
        this.clearErrors();

        const formData = {
            code: document.getElementById('designationCode').value.trim(),
            title: document.getElementById('designationTitle').value.trim(),
            department: document.getElementById('designationDept').value || null,
            is_active: document.getElementById('designationStatus').value === 'true',
            min_salary: parseFloat(document.getElementById('designationMinSalary').value) || 0,
            max_salary: parseFloat(document.getElementById('designationMaxSalary').value) || 0,
            description: document.getElementById('designationDescription').value.trim()
        };

        // Validation
        if (!formData.code) {
            this.showError('designationCode', 'Code is required');
            return;
        }
        if (!formData.title) {
            this.showError('designationTitle', 'Title is required');
            return;
        }
        if (formData.min_salary < 0) {
            this.showError('designationMinSalary', 'Minimum salary cannot be negative');
            return;
        }
        if (formData.max_salary < formData.min_salary) {
            this.showError('designationMaxSalary', 'Maximum salary cannot be less than minimum');
            return;
        }

        try {
            const btn = document.getElementById('designationSubmitBtn');
            btn.disabled = true;
            btn.textContent = 'Saving...';

            if (this.state.editingId) {
                await Api.patch(`/hr/designations/${this.state.editingId}/`, formData);
                Utils.showToast('Designation updated successfully', 'success');
            } else {
                await Api.post('/hr/designations/', formData);
                Utils.showToast('Designation created successfully', 'success');
            }

            closeDesignationModal();
            this.loadData();
        } catch (error) {
            console.error('Failed to save designation:', error);
            if (error.data) {
                Object.keys(error.data).forEach(field => {
                    const errorMsg = typeof error.data[field] === 'string'
                        ? error.data[field]
                        : error.data[field]?.[0] || 'Invalid value';
                    this.showError('designation' + field.charAt(0).toUpperCase() + field.slice(1), errorMsg);
                });
            } else {
                Utils.showToast('Failed to save designation', 'danger');
            }
        } finally {
            const btn = document.getElementById('designationSubmitBtn');
            btn.disabled = false;
            btn.textContent = 'Save';
        }
    },

    showError(field, message) {
        const errorEl = document.getElementById(field + '-error');
        if (errorEl) {
            errorEl.textContent = message;
            errorEl.style.display = 'block';
        }
    },

    clearErrors() {
        document.querySelectorAll('[id$="-error"]').forEach(el => {
            el.textContent = '';
            el.style.display = 'none';
        });
    }
};
