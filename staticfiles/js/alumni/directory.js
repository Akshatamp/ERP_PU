const AlumniDirectory = {
    init() {
        this.loadDirectory();
        this.setupSearch();
    },

    async loadDirectory() {
        try {
            const search = new URLSearchParams(window.location.search).get('search') || '';
            const response = await Api.get('/alumni/directory/', { search });
            const alumni = Array.isArray(response.data) ? response.data : (((response.data && response.data.results) || []));
            
            const container = document.getElementById('directory-container');
            
            container.innerHTML = `
                <div class="search-bar">
                    <input type="text" id="searchInput" class="form-control" placeholder="Search alumni..." value="${search}">
                    <button id="searchBtn" class="btn btn-primary">Search</button>
                </div>
                
                <div class="alumni-grid">
                    ${alumni.length > 0 ? alumni.map(alum => `
                        <div class="alumni-card">
                            <div class="alumni-avatar">
                                ${alum.profile_photo ? `<img src="${alum.profile_photo}" alt="${alum.user?.first_name}">` : '<div class="avatar-placeholder">' + (alum.user?.first_name?.[0] || 'A') + '</div>'}
                            </div>
                            <div class="alumni-info">
                                <h3>${alum.user?.first_name} ${alum.user?.last_name}</h3>
                                <p class="alumni-company">${alum.current_company || '-'}</p>
                                <p class="alumni-designation">${alum.designation || '-'}</p>
                                <p class="alumni-location">${alum.current_city || '-'}</p>
                                <a href="/alumni/directory/${alum.alumni_id}/" class="btn btn-sm btn-primary">View Profile</a>
                            </div>
                        </div>
                    `).join('') : '<p class="text-center">No alumni found</p>'}
                </div>
            `;
            
            document.getElementById('searchBtn').addEventListener('click', () => {
                const searchValue = document.getElementById('searchInput').value;
                window.location.href = `/alumni/directory/?search=${searchValue}`;
            });
        } catch (error) {
            console.error('Error loading directory:', error);
            Utils.showToast('Failed to load alumni directory', 'danger');
        }
    },

    setupSearch() {
        // Additional search setup if needed
    }
};
