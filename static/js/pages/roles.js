const Roles = {

    state: {

        page: 1

    },



    init() {

        if (!Auth.requireAuth()) return;



        this.bindEvents();

        this.loadData();

    },



    bindEvents() {

        // Pagination is handled via onclick in renderPagination

    },



    async loadData() {

        Utils.showLoading('table-body');



        try {

            const params = {

                page: this.state.page

            };



            const response = await Api.get('/auth/roles/', params);

            this.renderTable(response.results || []);

            Utils.renderPagination('pagination-container', response.page || 1, response.total_pages || 1, 'Roles.goTo');

        } catch (error) {

            Utils.showError('table-body', 'Failed to load roles. ' + (error.data?.detail || 'Please try again.'), () => this.loadData());

        }

    },



    renderTable(data) {

        const tbody = document.getElementById('table-body');

        if (!tbody) return;



        if (!data || data.length === 0) {

            tbody.innerHTML = '<tr><td colspan="4" class="text-center text-secondary">No roles found</td></tr>';

            return;

        }



        tbody.innerHTML = data.map(item => `

            <tr>

                <td><span class="badge badge-primary">${Utils.escapeHtml(item.display_name || item.name)}</span></td>

                <td><code class="text-secondary">${Utils.escapeHtml(item.name)}</code></td>

                <td>${item.hierarchy_level !== undefined && item.hierarchy_level !== null ? Utils.escapeHtml(item.hierarchy_level) : '-'}</td>

                <td>${item.description ? Utils.escapeHtml(item.description) : '-'}</td>

            </tr>

        `).join('');

    },



    goTo(page) {

        this.state.page = page;

        this.loadData();

    }

};

