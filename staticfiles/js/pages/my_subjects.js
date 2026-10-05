const MySubjects = {

    state: {
        isStudent: false,
        studentProfile: null,
        registrations: [],
        electiveOptions: [],
        electiveSelection: null,
        inFlight: false
    },

    init() {
        if (!Auth.requireAuth()) return;

        const role = Auth.getRole();
        const user = Api.getUser();

        if (role !== 'student' || !user || !user.student_profile) {
            document.getElementById('accessDenied').style.display = 'block';
            return;
        }

        this.state.isStudent = true;
        this.state.studentProfile = user.student_profile;

        const studentYear = user.student_profile.current_year;
        document.getElementById('studentInfo').textContent = `${user.first_name || ''} ${user.last_name || ''}`.trim() || 'Student';
        document.getElementById('subjectsSection').style.display = 'block';

        this.loadRegistrations();
        if (studentYear) {
            this.loadElectiveData(studentYear);
        } else {
            document.getElementById('electiveLoading').textContent = 'Course year not assigned yet.';
        }

        document.getElementById('submitElectiveBtn').addEventListener('click', () => this.submitElective());
    },

    async loadRegistrations() {
        try {
            const response = await Api.get('/student/my-subjects/');
            this.state.registrations = response.results || response || [];
            this.renderRegistrations();
        } catch (error) {
            Utils.showToast('Failed to load subjects: ' + (error.data?.detail || error.message), 'danger');
        }
    },

    renderRegistrations() {
        const tbody = document.getElementById('subjectsBody');
        if (!this.state.registrations.length) {
            tbody.innerHTML = '<tr><td colspan="3" class="text-center text-secondary">Your section\'s timetable has not been published yet.</td></tr>';
            return;
        }
        tbody.innerHTML = this.state.registrations.map(reg => `
            <tr>
                <td>${Utils.escapeHtml(reg.subject_code || '')}</td>
                <td>${Utils.escapeHtml(reg.subject_name || '')}</td>
                <td><span class="badge badge-success">${Utils.escapeHtml(reg.status || 'registered')}</span></td>
            </tr>
        `).join('');
    },

    async loadElectiveData(courseYearId) {
        try {
            const [subjectsResponse, selectionResponse] = await Promise.all([
                Api.get('/academic/course-subjects/', { course_year: courseYearId, is_elective: true, page_size: 100 }),
                Api.get('/enrollment/elective-selections/')
            ]);

            this.state.electiveOptions = subjectsResponse.results || subjectsResponse || [];
            const selections = selectionResponse.results || selectionResponse || [];
            this.state.electiveSelection = selections.length ? selections[0] : null;

            this.renderElective();
        } catch (error) {
            document.getElementById('electiveLoading').textContent = 'Failed to load elective options.';
            Utils.showToast('Failed to load elective options', 'danger');
        }
    },

    renderElective() {
        const statusDiv = document.getElementById('electiveStatus');
        const form = document.getElementById('electiveForm');
        const loading = document.getElementById('electiveLoading');
        loading.style.display = 'none';

        const selection = this.state.electiveSelection;

        if (selection) {
            form.style.display = 'none';
            statusDiv.style.display = 'block';
            if (selection.is_approved) {
                statusDiv.innerHTML = `
                    <div class="alert alert-success" style="margin: 0;">
                        <strong>${Utils.escapeHtml(selection.elective_subject_name || 'Your language')}</strong>
                        <span class="badge badge-success">Approved</span>
                    </div>`;
            } else {
                statusDiv.innerHTML = `
                    <div class="alert alert-warning" style="margin: 0;">
                        <strong>${Utils.escapeHtml(selection.elective_subject_name || 'Your language')}</strong>
                        <span class="badge badge-warning">Pending HOD approval</span>
                    </div>`;
            }
            return;
        }

        if (!this.state.electiveOptions.length) {
            statusDiv.style.display = 'block';
            statusDiv.innerHTML = '<div class="alert alert-info" style="margin: 0;">No optional language subjects are available for your course year yet.</div>';
            return;
        }

        const select = document.getElementById('elective_subject');
        select.innerHTML = '<option value="">-- Select Language --</option>' + this.state.electiveOptions.map(subject => `
            <option value="${subject.id}">${Utils.escapeHtml(subject.subject_name || subject.id)} (${Utils.escapeHtml(subject.subject_code || '')})</option>
        `).join('');
        form.style.display = 'block';
    },

    async submitElective() {
        if (this.state.inFlight) return;

        const select = document.getElementById('elective_subject');
        const courseYearId = this.state.studentProfile.current_year;

        if (!select.value) {
            Utils.showToast('Please select an optional language', 'warning');
            return;
        }

        this.state.inFlight = true;
        const btn = document.getElementById('submitElectiveBtn');
        btn.disabled = true;

        try {
            await Api.post('/enrollment/elective-selections/', {
                course_year: courseYearId,
                chosen_elective_subject: select.value
            });
            Utils.showToast('Optional language choice submitted for approval', 'success');
            await this.loadElectiveData(courseYearId);
        } catch (error) {
            const msg = error.data?.chosen_elective_subject || error.data?.course_year || error.data?.detail || error.message;
            Utils.showToast('Failed to submit choice: ' + (Array.isArray(msg) ? msg.join(', ') : msg), 'danger');
        } finally {
            this.state.inFlight = false;
            btn.disabled = false;
        }
    }
};
