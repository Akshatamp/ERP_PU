const Performance = {

    state: {
        reviews: [],
        cycles: [],
        employees: [],
        currentReview: null,
        ratings: [
            { value: 1, label: '1 - Poor', color: 'danger' },
            { value: 2, label: '2 - Below Average', color: 'warning' },
            { value: 3, label: '3 - Average', color: 'info' },
            { value: 4, label: '4 - Good', color: 'primary' },
            { value: 5, label: '5 - Excellent', color: 'success' }
        ]
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        if (!['super_admin', 'hr_manager', 'principal', 'hod'].includes(role)) {
            Utils.showToast('Access denied', 'danger');
            window.location.href = '/dashboard/';
            return;
        }

        this.bindEvents();
        this.loadInitialData();
    },

    bindEvents() {
        document.getElementById('filterBtn').addEventListener('click', () => this.loadReviews());
        document.getElementById('cycleFilter').addEventListener('change', () => this.loadReviews());
        document.getElementById('statusFilter').addEventListener('change', () => this.loadReviews());

        document.getElementById('createReviewBtn').addEventListener('click', () => this.openCreateModal());
        document.getElementById('reviewSubmitBtn').addEventListener('click', () => this.submitReview());

        // Cycle management
        const manageCyclesBtn = document.getElementById('manageCyclesBtn');
        if (manageCyclesBtn) {
            manageCyclesBtn.addEventListener('click', () => this.openCyclesModal());
        }
    },

    async loadInitialData() {
        try {
            // Load employees
            const empResponse = await Api.get('/hr/employees/', { limit: 100 });
            this.state.employees = empResponse.results || empResponse;

            // Load cycles
            try {
                const cycleResponse = await Api.get('/hr/performance-cycles/');
                this.state.cycles = cycleResponse.results || cycleResponse;
                console.log('Loaded cycles:', this.state.cycles);
                this.populateCycleSelect();
            } catch (cycleError) {
                console.error('Failed to load cycles:', cycleError);
                this.state.cycles = [];
                this.populateCycleSelect();
            }

            await this.loadReviews();
        } catch (error) {
            console.error('Failed to load initial data:', error);
        }
    },

    populateCycleSelect() {
        const filterSelect = document.getElementById('cycleFilter');
        const reviewSelect = document.getElementById('reviewCycle');

        [filterSelect, reviewSelect].forEach(select => {
            if (select) {
                const currentVal = select.value;
                select.innerHTML = select.id === 'cycleFilter' ? '<option value="">All Cycles</option>' : '<option value="">Select Cycle</option>';
                this.state.cycles.forEach(cycle => {
                    select.innerHTML += `<option value="${cycle.id}">${Utils.escapeHtml(cycle.name)} - ${Utils.escapeHtml(cycle.academic_year_name || '')}</option>`;
                });
                if (currentVal) select.value = currentVal;
            }
        });
    },

    populateEmployeeSelect() {
        const select = document.getElementById('reviewEmployee');
        select.innerHTML = '<option value="">Select Employee</option>';

        this.state.employees.forEach(emp => {
            const name = `${emp.user_details?.first_name || ''} ${emp.user_details?.last_name || ''}`.trim() || emp.employee_id;
            select.innerHTML += `<option value="${emp.id}">${Utils.escapeHtml(name)} (${Utils.escapeHtml(emp.employee_id)})</option>`;
        });
    },

    populateRatingSelect() {
        const select = document.getElementById('reviewRating');
        select.innerHTML = '';
        this.state.ratings.forEach(rating => {
            select.innerHTML += `<option value="${rating.value}">${rating.label}</option>`;
        });
    },

    async loadReviews() {
        const tbody = document.getElementById('reviewsTableBody');
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">Loading reviews...</td></tr>';

        try {
            const params = { ordering: '-created_at' };
            const cycleFilter = document.getElementById('cycleFilter').value;
            const statusFilter = document.getElementById('statusFilter').value;

            if (cycleFilter) params.cycle = cycleFilter;
            if (statusFilter) params.status = statusFilter;

            const response = await Api.get('/hr/performance-reviews/', params);
            this.state.reviews = response.results || response;
            this.renderReviews();
        } catch (error) {
            console.error('Failed to load reviews:', error);
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-danger">Failed to load reviews</td></tr>';
        }
    },

    renderReviews() {
        const tbody = document.getElementById('reviewsTableBody');

        if (!this.state.reviews || this.state.reviews.length === 0) {
            tbody.innerHTML = '<tr><td colspan="8" class="text-center text-secondary">No performance reviews found</td></tr>';
            return;
        }

        tbody.innerHTML = this.state.reviews.map(review => {
            const rating = this.state.ratings.find(r => r.value === review.rating);
            const ratingBadge = rating ? `<span class="badge badge-${rating.color}">${rating.label}</span>` : review.rating;

            return `
                <tr>
                    <td>${Utils.escapeHtml(review.employee_name || '-')}</td>
                    <td><code>${Utils.escapeHtml(review.employee_id || '-')}</code></td>
                    <td>${Utils.escapeHtml(review.cycle_name || '-')}</td>
                    <td>${ratingBadge}</td>
                    <td>${Utils.escapeHtml(review.reviewer_name || '-')}</td>
                    <td>${Utils.escapeHtml(review.comments?.substring(0, 50) || '')}${review.comments?.length > 50 ? '...' : ''}</td>
                    <td>${Utils.getStatusBadge(review.status)}</td>
                    <td>
                        ${review.status === 'draft' ? `
                            <button class="btn btn-sm btn-success" onclick="Performance.submitReviewForApproval(${review.id})">
                                <i class="fas fa-paper-plane"></i> Submit
                            </button>
                        ` : ''}
                        <button class="btn btn-sm btn-light" onclick="Performance.viewReview(${review.id})">
                            <i class="fas fa-eye"></i>
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    },

    openCreateModal() {
        document.getElementById('reviewForm').reset();
        this.populateEmployeeSelect();
        this.populateRatingSelect();
        this.populateCycleSelect();
        document.getElementById('reviewModal').classList.add('active');
    },

    async submitReview() {
        const form = document.getElementById('reviewForm');
        if (!form.checkValidity()) {
            form.reportValidity();
            return;
        }

        const employee = document.getElementById('reviewEmployee').value;
        const cycle = document.getElementById('reviewCycle').value;

        if (!employee || !cycle) {
            Utils.showToast('Please select employee and cycle', 'warning');
            return;
        }

        const data = {
            employee: employee,
            cycle: cycle,
            rating: parseInt(document.getElementById('reviewRating').value),
            strengths: document.getElementById('reviewStrengths').value.trim(),
            areas_for_improvement: document.getElementById('reviewImprovements').value.trim(),
            comments: document.getElementById('reviewComments').value.trim(),
            goals_for_next_period: document.getElementById('reviewGoals').value.trim()
        };

        const btn = document.getElementById('reviewSubmitBtn');
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Saving...';

        try {
            await Api.post('/hr/performance-reviews/', data);
            Utils.showToast('Performance review saved successfully', 'success');
            document.getElementById('reviewModal').classList.remove('active');
            await this.loadReviews();
        } catch (error) {
            Utils.showToast('Failed to save review. ' + (error.data?.detail || ''), 'danger');
        } finally {
            btn.disabled = false;
            btn.innerHTML = 'Save Review';
        }
    },

    async submitReviewForApproval(id) {
        const confirmed = await Utils.confirm('Are you sure you want to submit this review for approval?');
        if (!confirmed) return;

        try {
            await Api.post(`/hr/performance-reviews/${id}/submit/`, {});
            Utils.showToast('Review submitted successfully', 'success');
            await this.loadReviews();
        } catch (error) {
            Utils.showToast('Failed to submit review: ' + (error.data?.detail || error.message || 'Unknown error'), 'danger');
        }
    },

    async viewReview(id) {
        try {
            const review = await Api.get(`/hr/performance-reviews/${id}/`);
            const rating = this.state.ratings.find(r => r.value === review.rating);

            alert(`
Performance Review Details
-------------------------
Employee: ${review.employee_name}
Cycle: ${review.cycle_name}
Reviewer: ${review.reviewer_name || 'N/A'}
Rating: ${rating?.label || review.rating}
Status: ${review.status?.toUpperCase()}

Strengths:
${review.strengths || 'N/A'}

Areas for Improvement:
${review.areas_for_improvement || 'N/A'}

Comments:
${review.comments || 'N/A'}

Goals for Next Period:
${review.goals_for_next_period || 'N/A'}
            `);
        } catch (error) {
            Utils.showToast('Failed to load review details', 'danger');
        }
    },

    openCyclesModal() {
        // This would open a modal to manage performance cycles
        Utils.showToast('Cycle management feature coming soon', 'info');
    }
};
