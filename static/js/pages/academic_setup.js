const AcademicSetup = {
    state: {
        counts: {}
    },

    init() {
        if (!Auth.requireAuth()) return;
        this.loadSetupData();
    },

    async loadSetupData() {
        try {
            // Load counts from all academic entities
            const [academicYears, degreeLevels, departments, programs, years, sections, subjects, courseSubjects] = await Promise.all([
                Api.get('/academic/academic-years/'),
                Api.get('/academic/degree-levels/'),
                Api.get('/academic/departments/'),
                Api.get('/academic/programs/'),
                Api.get('/academic/course-years/'),
                Api.get('/academic/sections/'),
                Api.get('/academic/subjects/'),
                Api.get('/academic/course-subjects/')
            ]);

            this.state.counts = {
                academicYears: academicYears.count || academicYears.length || 0,
                degreeLevels: degreeLevels.count || degreeLevels.length || 0,
                departments: departments.count || departments.length || 0,
                programs: programs.count || programs.length || 0,
                years: years.count || years.length || 0,
                sections: sections.count || sections.length || 0,
                subjects: subjects.count || subjects.length || 0,
                courseSubjects: courseSubjects.count || courseSubjects.length || 0
            };

            this.updateUI();
        } catch (error) {
            console.error('Failed to load setup data:', error);
        }
    },

    updateUI() {
        // Update counts
        document.getElementById('academicYearsCount').textContent = this.state.counts.academicYears;
        document.getElementById('degreeLevelsCount').textContent = this.state.counts.degreeLevels;
        document.getElementById('departmentsCount').textContent = this.state.counts.departments;
        document.getElementById('programsCount').textContent = this.state.counts.programs;
        document.getElementById('yearsCount').textContent = this.state.counts.years;
        document.getElementById('sectionsCount').textContent = this.state.counts.sections;
        document.getElementById('subjectsCount').textContent = this.state.counts.subjects;
        document.getElementById('courseSubjectsCount').textContent = this.state.counts.courseSubjects;

        // Update progress bars and status
        this.updateProgress('academicYears', this.state.counts.academicYears, 1);
        this.updateProgress('degreeLevels', this.state.counts.degreeLevels, 1);
        this.updateProgress('departments', this.state.counts.departments, 1);
        this.updateProgress('programs', this.state.counts.programs, 1);
        this.updateProgress('years', this.state.counts.years, 1);
        this.updateProgress('sections', this.state.counts.sections, 1);
        this.updateProgress('subjects', this.state.counts.subjects, 1);
    },

    updateProgress(entity, count, minimumRequired) {
        const progressBar = document.getElementById(`${entity}Progress`);
        const statusText = document.getElementById(`${entity}Status`);

        if (count === 0) {
            progressBar.style.width = '0%';
            progressBar.className = 'progress-fill bg-danger';
            statusText.textContent = 'Not Configured';
            statusText.className = 'progress-value text-danger';
        } else if (count < minimumRequired) {
            const percentage = (count / minimumRequired) * 100;
            progressBar.style.width = `${percentage}%`;
            progressBar.className = 'progress-fill bg-warning';
            statusText.textContent = 'Partial';
            statusText.className = 'progress-value text-warning';
        } else {
            progressBar.style.width = '100%';
            progressBar.className = 'progress-fill bg-success';
            statusText.textContent = 'Configured';
            statusText.className = 'progress-value text-success';
        }
    }
};
