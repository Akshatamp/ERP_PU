/**
 * Admission Cycles Management
 * Handles CRUD operations for admission cycles
 */

const AdmissionCycles = {
    baseUrl: '/admissions/cycles/',
    data: [],
    filters: {
        search: '',
        academic_year: '',
        program: '',
        status: ''
    },
    currentPage: 1,
    pageSize: 10,

    init() {
        this.setupEventListeners();
        this.loadAcademicYears();
        this.loadPrograms();
        this.loadData();
        this.checkPermissions();
    },

    checkPermissions() {
        const role = typeof Auth !== 'undefined' ? Auth.getRole() : localStorage.getItem('userRole');
        if (role === 'super_admin' || role === 'admin_staff' || role === 'principal') {
            document.getElementById('addBtn').style.display = 'inline-flex';
        }
    },

    setupEventListeners() {
        // Search and filters
        document.getElementById('searchInput').addEventListener('input', (e) => {
            this.filters.search = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('academicYearFilter').addEventListener('change', (e) => {
            this.filters.academic_year = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('programFilter').addEventListener('change', (e) => {
            this.filters.program = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('statusFilter').addEventListener('change', (e) => {
            this.filters.status = e.target.value;
            this.currentPage = 1;
            this.loadData();
        });

        document.getElementById('resetFilters').addEventListener('click', () => {
            this.filters = { search: '', academic_year: '', program: '', status: '' };
            document.getElementById('searchInput').value = '';
            document.getElementById('academicYearFilter').value = '';
            document.getElementById('programFilter').value = '';
            document.getElementById('statusFilter').value = '';
            this.currentPage = 1;
            this.loadData();
        });

        // Add button
        document.getElementById('addBtn').addEventListener('click', () => {
            this.openModal();
        });

        // Form submission
        document.getElementById('saveBtn').addEventListener('click', () => {
            this.saveData();
        });
    },

    async loadAcademicYears() {
        try {
            const data = await Api.get('/academic/academic-years/');

            const select = document.getElementById('academicYearFilter');
            const formSelect = document.getElementById('academic_year');

            select.innerHTML = '<option value="">All Academic Years</option>';
            formSelect.innerHTML = '<option value="">Select Academic Year</option>';

            (data.results || data).forEach(year => {
                const option = `<option value="${year.id}">${year.year}</option>`;
                select.innerHTML += option;
                formSelect.innerHTML += option;
            });
        } catch (error) {
            console.error('Failed to load academic years:', error);
        }
    },

    async loadPrograms() {
        try {
            const data = await Api.get('/academic/programs/');

            const select = document.getElementById('programFilter');
            const formSelect = document.getElementById('program');

            select.innerHTML = '<option value="">All Programs</option>';
            formSelect.innerHTML = '<option value="">Select Program</option>';

            (data.results || data).forEach(program => {
                const option = `<option value="${program.id}">${program.short_name} - ${program.name}</option>`;
                select.innerHTML += option;
                formSelect.innerHTML += option;
            });
        } catch (error) {
            console.error('Failed to load programs:', error);
        }
    },

    async loadData() {
        try {
            const params = new URLSearchParams();
            if (this.filters.search) params.append('search', this.filters.search);
            if (this.filters.academic_year) params.append('academic_year', this.filters.academic_year);
            if (this.filters.program) params.append('program', this.filters.program);
            if (this.filters.status) params.append('status', this.filters.status);
            params.append('page', this.currentPage);
            params.append('page_size', this.pageSize);

            const data = await Api.get(`${this.baseUrl}?${params}`);

            this.data = data.results || data;
            this.renderTable();
            this.renderPagination(data.count);
        } catch (error) {
            console.error('Failed to load admission cycles:', error);
            document.getElementById('table-body').innerHTML =
                '<tr><td colspan="8" class="text-center text-danger">Failed to load data</td></tr>';
        }
    },

    renderTable() {
        const tbody = document.getElementById('table-body');

        if (this.data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center">No admission cycles found</td></tr>';
            return;
        }

        tbody.innerHTML = this.data.map(cycle => {
            const statusClass = this.getStatusClass(cycle.status);
            const availableSeats = cycle.available_seats || 0;

            return `
                <tr>
                    <td><strong>${this.escapeHtml(cycle.name)}</strong></td>
                    <td>${this.escapeHtml(cycle.academic_year_name || '-')}</td>
                    <td>${this.escapeHtml(cycle.program_short_name || '-')}</td>
                    <td>
                        <div class="text-sm">${this.formatDate(cycle.start_date)}</div>
                        <div class="text-sm text-secondary">to ${this.formatDate(cycle.end_date)}</div>
                    </td>
                    <td>
                        <div>Total: ${cycle.total_seats}</div>
                        <div class="text-sm text-secondary">Reserved: ${cycle.reserved_seats}</div>
                    </td>
                    <td><strong class="${availableSeats > 0 ? 'text-success' : 'text-danger'}">${availableSeats}</strong></td>
                    <td><span class="badge ${statusClass}">${cycle.status_display || cycle.status}</span></td>
                    <td>
                        <button class="btn btn-sm btn-primary js-admin-only" onclick="AdmissionCycles.editItem(${cycle.id})" style="display: none;">
                            <i class="fas fa-edit"></i>
                        </button>
                        <button class="btn btn-sm btn-danger js-admin-only" onclick="AdmissionCycles.deleteItem(${cycle.id})" style="display: none;">
                            <i class="fas fa-trash"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join('');

        // Show admin-only buttons
        const role = typeof Auth !== 'undefined' ? Auth.getRole() : localStorage.getItem('userRole');
        if (role === 'super_admin' || role === 'admin_staff' || role === 'principal') {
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

        // Previous button
        html += `<button class="btn btn-sm btn-secondary" ${this.currentPage === 1 ? 'disabled' : ''}
                  onclick="AdmissionCycles.goToPage(${this.currentPage - 1})">
                    <i class="fas fa-chevron-left"></i>
                 </button>`;

        // Page numbers
        for (let i = 1; i <= totalPages; i++) {
            if (i === 1 || i === totalPages || (i >= this.currentPage - 1 && i <= this.currentPage + 1)) {
                html += `<button class="btn btn-sm ${i === this.currentPage ? 'btn-primary' : 'btn-secondary'}"
                          onclick="AdmissionCycles.goToPage(${i})">${i}</button>`;
            } else if (i === this.currentPage - 2 || i === this.currentPage + 2) {
                html += '<span>...</span>';
            }
        }

        // Next button
        html += `<button class="btn btn-sm btn-secondary" ${this.currentPage === totalPages ? 'disabled' : ''}
                  onclick="AdmissionCycles.goToPage(${this.currentPage + 1})">
                    <i class="fas fa-chevron-right"></i>
                 </button>`;

        html += '</div>';
        container.innerHTML = html;
    },

    goToPage(page) {
        this.currentPage = page;
        this.loadData();
    },

    openModal(id = null) {
        const modal = document.getElementById('cycleModal');
        const title = document.getElementById('modalTitle');
        const form = document.getElementById('cycleForm');

        // Reset form
        form.reset();
        document.getElementById('cycleForm').dataset.id = '';

        if (id) {
            title.textContent = 'Edit Admission Cycle';
            const item = this.data.find(d => d.id === id);
            if (item) {
                document.getElementById('name').value = item.name || '';
                document.getElementById('academic_year').value = item.academic_year || '';
                document.getElementById('program').value = item.program || '';
                document.getElementById('start_date').value = item.start_date || '';
                document.getElementById('end_date').value = item.end_date || '';
                document.getElementById('total_seats').value = item.total_seats || '';
                document.getElementById('reserved_seats').value = item.reserved_seats || '';
                document.getElementById('status').value = item.status || 'upcoming';
                document.getElementById('cycleForm').dataset.id = id;
            }
        } else {
            title.textContent = 'Add Admission Cycle';
        }

        modal.classList.add('active');
    },

    closeModal() {
        document.getElementById('cycleModal').classList.remove('active');
    },

    async saveData() {
        const form = document.getElementById('cycleForm');
        if (!form.reportValidity()) return;
        const id = form.dataset.id;
        const isEdit = !!id;

        const data = {
            name: document.getElementById('name').value,
            academic_year: parseInt(document.getElementById('academic_year').value),
            program: parseInt(document.getElementById('program').value),
            start_date: document.getElementById('start_date').value,
            end_date: document.getElementById('end_date').value,
            total_seats: parseInt(document.getElementById('total_seats').value),
            reserved_seats: parseInt(document.getElementById('reserved_seats').value) || 0,
            status: document.getElementById('status').value
        };

        // Validation
        if (!data.name || !data.academic_year || !data.program ||
            !data.start_date || !data.end_date || !data.total_seats) {
            alert('Please fill all required fields');
            return;
        }

        try {
            if (isEdit) {
                await Api.put(`${this.baseUrl}${id}/`, data);
            } else {
                await Api.post(this.baseUrl, data);
            }
            this.closeModal();
            this.loadData();
            this.showAlert(isEdit ? 'Admission cycle updated successfully' : 'Admission cycle created successfully');
        } catch (error) {
            console.error('Failed to save:', error);
            const msg = error.data ? Object.entries(error.data).map(([k, v]) => `${k}: ${v.join ? v.join(', ') : v}`).join('\n') : '';
            alert('Failed to save admission cycle\n\n' + msg);
        }
    },

    editItem(id) {
        this.openModal(id);
    },

    async deleteItem(id) {
        if (!confirm('Are you sure you want to delete this admission cycle?')) return;

        try {
            await Api.delete(`${this.baseUrl}${id}/`);
                this.loadData();
                this.showAlert('Admission cycle deleted successfully');
            } catch (error) {
                console.error('Failed to delete:', error);
                alert('Failed to delete admission cycle');
            }
    },

    getStatusClass(status) {
        const classes = {
            'upcoming': 'badge-info',
            'active': 'badge-success',
            'closed': 'badge-secondary'
        };
        return classes[status] || 'badge-secondary';
    },

    formatDate(dateStr) {
        if (!dateStr) return '-';
        const date = new Date(dateStr);
        return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
    },

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    },

    showAlert(message) {
        // You can implement a toast notification here
        console.log(message);
    }
};
