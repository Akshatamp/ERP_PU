const ATTACHMENT_ZOOM_STEP = 0.25;
const ATTACHMENT_ZOOM_MIN = 0.25;
const ATTACHMENT_ZOOM_MAX = 4;
const ATTACHMENT_SCROLL_STEP = 0.25;

const TimetableView = {

    state: {

        viewType: 'section',

        // Timetable grid columns (days), managed from the builder - DB-backed
        columns: [],

        academicYears: [],

        programs: [],

        semesters: [],

        sections: [],

        faculty: [],

        timeSlots: [],

        timetableData: null,

        sectionContext: null,

        facultyContext: null,

        canAddEntry: false,

        canManageTimeSlots: false,

        attachmentUrls: [],

        attachmentRequestId: 0,

        filterRequestId: 0,

        timetableSectionId: ''

    },



    init() {

        if (!Auth.requireAuth()) return;

        if (Auth.getRole() === 'student') {
            this.initStudentMode();
            return;
        }

        this.bindEvents();

        this.loadAcademicYears();

        this.loadTimeSlots();

        this.loadColumns();

        this.checkPermissions();

    },

    initStudentMode() {
        // Hide the filter controls and the builder toolbar; students only see their own timetable
        const controls = document.querySelector('.timetable-controls');
        if (controls && controls.closest('.card')) {
            controls.closest('.card').style.display = 'none';
        }

        const toolbar = document.getElementById('ttToolbar');
        if (toolbar) {
            toolbar.style.display = 'none';
        }

        const printBtn = document.getElementById('printBtn');
        if (printBtn) {
            printBtn.addEventListener('click', () => window.print());
        }

        Promise.all([this.loadTimeSlots(), this.loadColumns()]).then(() => this.loadStudentTimetable());
    },

    async loadStudentTimetable() {
        const user = Api.getUser();
        if (!user || !user.student_profile) {
            Utils.showToast('Student profile not found', 'danger');
            return;
        }

        const sp = user.student_profile;
        const tbody = document.getElementById('grid-body');

        if (!sp.current_section || !sp.academic_year) {
            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Your section or academic year is not assigned yet.</td></tr>';
            return;
        }

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading timetable...</td></tr>';

        try {
            const response = await Api.get('/timetable/timetable/by-section/', {
                section_id: sp.current_section,
                academic_year_id: sp.academic_year
            });
            this.state.timetableSectionId = String(sp.current_section || '');
            this.state.timetableData = response;
            this.renderGrid();
            this.renderAttachments();
        } catch (error) {
            Utils.showError('grid-body', 'Failed to load timetable. ' + (error.data?.detail || 'Please try again.'), () => this.loadStudentTimetable());
        }
    },



    bindEvents() {

        // View type toggle

        document.querySelectorAll('input[name="viewType"]').forEach(radio => {

            radio.addEventListener('change', (e) => {

                this.state.viewType = e.target.value;

                this.toggleViewFilters();

                this.clearGrid();

            });

        });



        // Fetch button
        document.getElementById('fetchBtn').addEventListener('click', () => this.fetchTimetable());



        // Print button

        document.getElementById('printBtn').addEventListener('click', () => window.print());



        // Add Time Slot button

        const addTimeSlotBtn = document.getElementById('addTimeSlotBtn');
        if (addTimeSlotBtn) {
            addTimeSlotBtn.addEventListener('click', () => this.showAddTimeSlotModal());
        }



        // Builder toolbar: add a column / add a time-slot row
        const ttAddColBtn = document.getElementById('ttAddColBtn');
        if (ttAddColBtn) {
            ttAddColBtn.addEventListener('click', () => this.showAddColumnModal());
        }
        const ttAddSlotBtn = document.getElementById('ttAddSlotBtn');
        if (ttAddSlotBtn) {
            ttAddSlotBtn.addEventListener('click', () => this.showAddTimeSlotModal());
        }

        // Add Column modal
        const ttCloseColumnModal = document.getElementById('ttCloseColumnModal');
        if (ttCloseColumnModal) {
            ttCloseColumnModal.addEventListener('click', () => this.hideColumnModal());
        }
        const ttCancelColumn = document.getElementById('ttCancelColumn');
        if (ttCancelColumn) {
            ttCancelColumn.addEventListener('click', () => this.hideColumnModal());
        }
        const ttSaveColumn = document.getElementById('ttSaveColumn');
        if (ttSaveColumn) {
            ttSaveColumn.addEventListener('click', () => this.saveColumn());
        }

        // Delete button inside the entry modal
        const ttEntryDelete = document.getElementById('ttEntryDelete');
        if (ttEntryDelete) {
            ttEntryDelete.addEventListener('click', () => this.deleteEntryFromModal());
        }



        // Time Slot Modal events

        const closeTimeSlotModal = document.getElementById('closeTimeSlotModal');
        if (closeTimeSlotModal) {
            closeTimeSlotModal.addEventListener('click', () => this.hideTimeSlotModal());
        }

        const cancelTimeSlot = document.getElementById('cancelTimeSlot');
        if (cancelTimeSlot) {
            cancelTimeSlot.addEventListener('click', () => this.hideTimeSlotModal());
        }

        const saveTimeSlot = document.getElementById('saveTimeSlot');
        if (saveTimeSlot) {
            saveTimeSlot.addEventListener('click', () => this.saveTimeSlot());
        }

        // Add Timetable Entry modal (the + icon on empty grid cells)
        const closeTtEntryModal = document.getElementById('closeTtEntryModal');
        if (closeTtEntryModal) {
            closeTtEntryModal.addEventListener('click', () => this.hideEntryModal());
        }
        const cancelTtEntry = document.getElementById('cancelTtEntry');
        if (cancelTtEntry) {
            cancelTtEntry.addEventListener('click', () => this.hideEntryModal());
        }
        const saveTtEntry = document.getElementById('saveTtEntry');
        if (saveTtEntry) {
            saveTtEntry.addEventListener('click', () => this.saveEntryModal());
        }
        const ttEntryFaculty = document.getElementById('ttEntryFaculty');
        if (ttEntryFaculty) {
            ttEntryFaculty.addEventListener('change', () => this.onEntryFacultyChange());
        }
        const ttEntryRoomType = document.getElementById('ttEntryRoomType');
        if (ttEntryRoomType) {
            ttEntryRoomType.addEventListener('change', () => this.onEntryRoomTypeChange());
        }



        // Section filter dropdowns

        document.getElementById('academicYear').addEventListener('change', (e) => {

            const programSelect = document.getElementById('program');

            programSelect.innerHTML = '<option value="">-- Select Program --</option>';

            programSelect.disabled = !e.target.value;

            this.resetSectionDropdowns();



            if (e.target.value) {

                this.loadPrograms(e.target.value);

            }

        });



        document.getElementById('program').addEventListener('change', (e) => {

            const semesterSelect = document.getElementById('semester');

            semesterSelect.innerHTML = '<option value="">-- Select Year --</option>';

            semesterSelect.disabled = !e.target.value;

            document.getElementById('section').innerHTML = '<option value="">-- Select Year First --</option>';

            document.getElementById('section').disabled = true;



            if (e.target.value) {

                const academicYearId = document.getElementById('academicYear').value;
                this.loadSemesters(e.target.value, academicYearId);

            }

        });



        document.getElementById('semester').addEventListener('change', (e) => {

            const sectionSelect = document.getElementById('section');

            sectionSelect.innerHTML = '<option value="">-- Select Section --</option>';

            sectionSelect.disabled = !e.target.value;



            if (e.target.value) {

                const programId = document.getElementById('program').value;
                this.loadSections(e.target.value, programId);

            }

        });



        // Faculty filter dropdowns

        document.getElementById('facultyAcademicYear').addEventListener('change', (e) => {

            const facultySelect = document.getElementById('faculty');

            facultySelect.innerHTML = '<option value="">-- Select Faculty --</option>';

            facultySelect.disabled = !e.target.value;

            // Reset section dropdown
            const sectionSelect = document.getElementById('facultySection');
            sectionSelect.innerHTML = '<option value="">-- All Sections --</option>';
            sectionSelect.disabled = true;

            if (e.target.value) {

                this.loadFaculty(e.target.value);

            }

        });

        // Load sections when faculty is selected
        document.getElementById('faculty').addEventListener('change', (e) => {
            const sectionSelect = document.getElementById('facultySection');
            sectionSelect.innerHTML = '<option value="">-- All Sections --</option>';
            if (e.target.value) {
                this.loadFacultySections(e.target.value, document.getElementById('facultyAcademicYear').value);
            } else {
                sectionSelect.disabled = true;
            }
        });

    },



    toggleViewFilters() {

        const sectionFilters = document.getElementById('sectionFilters');

        const facultyFilters = document.getElementById('facultyFilters');



        if (this.state.viewType === 'section') {

            sectionFilters.style.display = 'block';

            facultyFilters.style.display = 'none';

        } else {

            sectionFilters.style.display = 'none';

            facultyFilters.style.display = 'block';

        }

    },



    resetSectionDropdowns() {

        document.getElementById('semester').innerHTML = '<option value="">-- Select Program First --</option>';

        document.getElementById('semester').disabled = true;

        document.getElementById('section').innerHTML = '<option value="">-- Select Year First --</option>';

        document.getElementById('section').disabled = true;

    },



    async loadAcademicYears() {

        try {

            const response = await Api.get('/academic/academic-years/');

            this.state.academicYears = response.results || response;



            const sectionYearSelect = document.getElementById('academicYear');

            const facultyYearSelect = document.getElementById('facultyAcademicYear');



            sectionYearSelect.innerHTML = '<option value="">-- Select Academic Year --</option>';

            facultyYearSelect.innerHTML = '<option value="">-- Select Academic Year --</option>';



            this.state.academicYears.forEach(year => {

                const option1 = document.createElement('option');

                option1.value = year.id;

                option1.textContent = Utils.escapeHtml(year.year);

                sectionYearSelect.appendChild(option1);



                const option2 = document.createElement('option');

                option2.value = year.id;

                option2.textContent = Utils.escapeHtml(year.year);

                facultyYearSelect.appendChild(option2);

            });

        } catch (error) {

            console.error('Failed to load academic years:', error);

        }

    },



    // The filter dropdowns form a chain (Academic Year -> Program -> Year ->
    // Section) and each step is an async load. Changing an earlier step again
    // before its request resolves would otherwise let the slower, now-stale
    // response win and repopulate a dropdown from the previous academic year,
    // leaving Academic Year and Year describing different years. Every loader
    // claims a ticket and drops out once a newer one has been issued.
    async loadPrograms(academicYearId) {

        const requestId = ++this.state.filterRequestId;

        try {

            const response = await Api.get(`/academic/programs/?academic_year=${academicYearId}`);

            if (requestId !== this.state.filterRequestId) return;

            this.state.programs = response.results || response;



            const select = document.getElementById('program');

            select.innerHTML = '<option value="">-- Select Program --</option>';



            const user = Api.getUser();

            const userDept = user?.employee_profile?.department;



            let programsToShow = this.state.programs;



            // If HOD, filter by their department

            if (Auth.hasRole('hod') && userDept) {

                programsToShow = this.state.programs.filter(p => p.department === userDept);

            }



            programsToShow.forEach(prog => {

                const option = document.createElement('option');

                option.value = prog.id;

                option.textContent = Utils.escapeHtml(prog.short_name || prog.name);

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load programs:', error);

        }

    },



    async loadSemesters(programId, academicYearId = null) {

        const requestId = ++this.state.filterRequestId;

        try {

            const selectedAcademicYearId = academicYearId || document.getElementById('academicYear')?.value || '';
            let url = `/academic/course-years/?program=${programId}`;
            if (selectedAcademicYearId) {
                url += `&academic_year=${selectedAcademicYearId}`;
            }

            const response = await Api.get(url);

            if (requestId !== this.state.filterRequestId) return;

            this.state.semesters = response.results || response;



            const select = document.getElementById('semester');

            select.innerHTML = '<option value="">-- Select Year --</option>';



            this.state.semesters.forEach(sem => {

                const option = document.createElement('option');

                option.value = sem.id;

                option.textContent = `Year ${(sem.year_number)} - ${Utils.escapeHtml(sem.name || '')}`;

                select.appendChild(option);

            });

        } catch (error) {

            console.error('Failed to load years:', error);

        }

    },



    async loadSections(semesterId, programId = null) {

        const requestId = ++this.state.filterRequestId;

        try {

            // Filter by course_year, and optionally by program
            let url = `/academic/sections/?course_year=${semesterId}`;
            if (programId) {
                url += `&program=${programId}`;
            }

            const response = await Api.get(url);

            if (requestId !== this.state.filterRequestId) return;

            this.state.sections = response.results || response;



            const select = document.getElementById('section');

            select.innerHTML = '<option value="">-- Select Section --</option>';



            // Group sections by program for better organization
            const groupedByProgram = {};
            this.state.sections.forEach(sec => {
                const programName = sec.course_year_program || 'Unknown Program';
                if (!groupedByProgram[programName]) {
                    groupedByProgram[programName] = [];
                }
                groupedByProgram[programName].push(sec);
            });

            // Create optgroups for each program
            Object.keys(groupedByProgram).sort().forEach(programName => {
                const optgroup = document.createElement('optgroup');
                optgroup.label = programName;

                groupedByProgram[programName].forEach(sec => {
                    const option = document.createElement('option');
                    option.value = sec.id;
                    option.textContent = `SECTION ${Utils.escapeHtml(sec.name)}`;
                    optgroup.appendChild(option);
                });

                select.appendChild(optgroup);
            });

        } catch (error) {

            console.error('Failed to load sections:', error);

        }

    },



    async loadFaculty(academicYearId) {

        try {

            console.log('[LoadFaculty] Loading faculty...');

            const response = await Api.get(`/auth/users/?role=faculty&is_active=true`);

            this.state.faculty = response.results || response;

            console.log('[LoadFaculty] Faculty data loaded:', this.state.faculty);



            const select = document.getElementById('faculty');

            select.innerHTML = '<option value="">-- Select Faculty --</option>';



            // Faculty can only view their own timetable - restrict the dropdown to self
            if (Auth.getRole() === 'faculty') {
                const me = Api.getUser();
                if (me && me.id) {
                    const option = document.createElement('option');
                    option.value = me.id;
                    const parts = [me.first_name, me.last_name].filter(n => n && n.trim());
                    option.textContent = parts.length > 0 ? parts.join(' ') : (me.username || me.email || 'My Timetable');
                    select.appendChild(option);
                    select.value = me.id;
                }
                return;
            }



            this.state.faculty.forEach(fac => {
                const option = document.createElement('option');
                option.value = fac.id;

                // Build a clean display name - try multiple fields
                let displayName = 'Unknown';

                // Try full_name first
                if (fac.full_name && fac.full_name.trim() && fac.full_name !== ' ') {
                    displayName = fac.full_name.trim();
                }
                // Try first_name + last_name
                else if (fac.first_name || fac.last_name) {
                    const parts = [fac.first_name, fac.last_name].filter(n => n && n && n.trim());
                    if (parts.length > 0) {
                        displayName = parts.join(' ');
                    }
                }
                // Try username
                if (displayName === 'Unknown' && fac.username) {
                    displayName = fac.username;
                }
                // Try email
                if (displayName === 'Unknown' && fac.email) {
                    displayName = fac.email.split('@')[0];
                }
                // Fallback to ID
                if (displayName === 'Unknown') {
                    displayName = `Faculty ${fac.id}`;
                }

                console.log('Faculty member:', fac.id, '→', displayName);
                option.textContent = displayName;

                select.appendChild(option);
            });

        } catch (error) {

            console.error('Failed to load faculty:', error);

        }

    },

    async loadFacultySections(facultyId, academicYearId) {
        const sectionSelect = document.getElementById('facultySection');
        sectionSelect.innerHTML = '<option value="">-- All Sections --</option>';
        sectionSelect.disabled = true;
        try {
            const params = { faculty: facultyId, is_active: true };
            if (academicYearId) params.academic_year = academicYearId;
            const response = await Api.get('/academic/faculty-subject-allocations/', params);
            const allocations = response.results || response;
            const seen = new Set();
            allocations.forEach(a => {
                if (a.section && !seen.has(a.section)) {
                    seen.add(a.section);
                    const option = document.createElement('option');
                    option.value = a.section;
                    option.textContent = a.section_name || `Section ${a.section}`;
                    sectionSelect.appendChild(option);
                }
            });
            sectionSelect.disabled = seen.size === 0;
        } catch (error) {
            console.error('Failed to load faculty sections:', error);
        }
    },



    async loadTimeSlots() {

        try {

            const response = await Api.get('/timetable/time-slots/');

            this.state.timeSlots = response.results || response;

        } catch (error) {

            console.error('Failed to load time slots:', error);

        }

    },



    async loadColumns() {

        try {

            const response = await Api.get('/timetable/columns/');

            this.state.columns = response.results || response;

        } catch (error) {

            console.error('Failed to load columns:', error);

        }

    },



    async fetchTimetable() {

        if (this.state.viewType === 'section') {

            await this.fetchSectionTimetable();

        } else {

            await this.fetchFacultyTimetable();

        }

    },



    async fetchSectionTimetable() {

        const sectionId = document.getElementById('section').value;

        const academicYearId = document.getElementById('academicYear').value;



        if (!sectionId || !academicYearId) {

            Utils.showToast('Please select academic year and section', 'warning');

            return;

        }



        const programId = document.getElementById('program').value || '';

        const sectionObj = (this.state.sections || []).find(s => String(s.id) === String(sectionId));

        this.state.sectionContext = {

            academic_year: academicYearId,

            program: programId,

            course_year: sectionObj ? sectionObj.course_year : '',

            section: sectionId

        };



        const tbody = document.getElementById('grid-body');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading timetable...</td></tr>';



        try {

            const params = {

                section_id: sectionId,

                academic_year_id: academicYearId

            };



            const response = await Api.get('/timetable/timetable/by-section/', params);

            this.state.timetableSectionId = String(sectionId || '');

            this.state.timetableData = response;

            this.renderGrid();

            this.renderAttachments();

        } catch (error) {

            Utils.showError('grid-body', 'Failed to load timetable. ' + (error.data?.detail || 'Please try again.'), () => this.fetchSectionTimetable());

        }

    },


    releaseAttachmentUrls() {

        this.state.attachmentUrls.forEach(url => URL.revokeObjectURL(url));

        this.state.attachmentUrls = [];

    },


    trackAttachmentUrl(url) {

        this.state.attachmentUrls.push(url);

        return url;

    },


    // The file endpoint is auth-gated, so attachments are streamed as blobs
    // rather than linked as raw media URLs. Everyone below HOD must name a
    // section the batch covers, and the documents on screen belong to the
    // timetable that was loaded, so the section is taken from that rather than
    // from the filter dropdowns.
    //
    // Reading the dropdowns was wrong twice over: a student has no filter at
    // all (their timetable comes from their profile, and the filter card is
    // hidden), and a staff member who changed the section without re-fetching
    // would have had the documents on screen requested as a different section.
    attachmentFileParams() {

        const sectionId = this.attachmentSectionId();

        return sectionId ? { section_id: sectionId } : {};

    },


    attachmentSectionId() {

        return this.state.timetableSectionId || '';

    },


    attachmentFileUrl(attachment, kind) {

        return '/timetable/timetable-entries/import/batches/' + attachment.id + '/' + kind + '/';

    },


    renderAttachments() {

        const card = document.getElementById('ttAttachmentsCard');

        const container = document.getElementById('ttAttachments');

        if (!card || !container) return;

        this.releaseAttachmentUrls();

        const requestId = ++this.state.attachmentRequestId;

        const attachments = (this.state.timetableData && this.state.timetableData.attachments) || [];

        if (!attachments.length) {

            card.style.display = 'none';

            container.innerHTML = '';

            return;

        }

        container.innerHTML = '';

        attachments.forEach(attachment => {

            const block = document.createElement('section');

            block.className = 'tt-doc';

            block.appendChild(this.attachmentHeader(attachment));

            if (attachment.has_image) {

                const stage = document.createElement('div');

                stage.className = 'tt-doc-stage';

                stage.dataset.kind = 'image';

                block.appendChild(this.attachmentToolbar(stage, true));

                block.appendChild(stage);

                this.syncAttachmentZoom(stage);

                this.loadAttachmentImage(attachment, requestId, stage);

            }

            if (attachment.has_pdf) {

                const stage = document.createElement('div');

                stage.className = 'tt-doc-stage tt-doc-stage-pdf';

                stage.dataset.kind = 'pdf';

                block.appendChild(this.attachmentToolbar(stage, false));

                block.appendChild(stage);

                this.syncAttachmentZoom(stage);

                this.loadAttachmentPdf(attachment, requestId, stage);

            }

            container.appendChild(block);

        });

        card.style.display = 'block';

    },


    attachmentHeader(attachment) {

        const kinds = [];

        if (attachment.has_image) kinds.push(['image', 'Download image']);

        if (attachment.has_pdf) kinds.push(['pdf', 'Download PDF']);

        const head = document.createElement('header');

        head.className = 'tt-doc-head';

        const icon = document.createElement('i');

        icon.className = 'fas ' + (kinds.length > 1 ? 'fa-paperclip' : (attachment.has_image ? 'fa-file-image' : 'fa-file-pdf'));

        const text = document.createElement('div');

        text.className = 'tt-doc-text';

        const name = document.createElement('div');

        name.className = 'tt-doc-name';

        name.textContent = attachment.source_filename || 'Timetable import';

        const sub = document.createElement('div');

        sub.className = 'tt-doc-sub';

        sub.textContent = [attachment.academic_year_label, this.formatDate(attachment.created_at)]

            .filter(Boolean)

            .join(' · ');

        text.appendChild(name);

        text.appendChild(sub);

        head.appendChild(icon);

        head.appendChild(text);

        const actions = document.createElement('div');

        actions.className = 'tt-doc-actions';

        kinds.forEach(([kind, label]) => {

            const download = document.createElement('button');

            download.type = 'button';

            download.className = 'btn btn-secondary tt-doc-download';

            download.innerHTML = '<i class="fas fa-download"></i> <span>' + label + '</span>';

            download.addEventListener('click', () => this.downloadAttachment(attachment, kind));

            actions.appendChild(download);

        });

        head.appendChild(actions);

        return head;

    },


    // The toolbar is a sibling of the stage, never a child: the loaders clear
    // the stage's own innerHTML when the blob lands, which would take the
    // controls with it.
    attachmentToolbar(stage, verticalScroll) {

        stage.dataset.zoom = '1';

        const tools = document.createElement('div');

        tools.className = 'tt-doc-tools';

        const tool = (role, icon, title, handler) => {

            const button = document.createElement('button');

            button.type = 'button';

            button.className = 'tt-doc-tool';

            button.dataset.role = role;

            button.title = title;

            button.setAttribute('aria-label', title);

            button.innerHTML = '<i class="fas ' + icon + '"></i>';

            button.addEventListener('click', handler);

            tools.appendChild(button);

            return button;

        };

        const label = document.createElement('span');

        label.className = 'tt-doc-zoom';

        label.textContent = '100%';

        const reset = document.createElement('button');

        reset.type = 'button';

        reset.className = 'tt-doc-reset';

        reset.dataset.role = 'zoom-reset';

        reset.textContent = 'Reset';

        reset.title = 'Reset to 100%';

        reset.addEventListener('click', () => this.setAttachmentZoom(stage, 1));

        tool('zoom-out', 'fa-minus', 'Zoom out', () => this.zoomAttachment(stage, -ATTACHMENT_ZOOM_STEP));

        tools.appendChild(label);

        tool('zoom-in', 'fa-plus', 'Zoom in', () => this.zoomAttachment(stage, ATTACHMENT_ZOOM_STEP));

        tools.appendChild(reset);

        tools.appendChild(this.attachmentSeparator());

        tool('scroll-left', 'fa-arrow-left', 'Scroll left', () => this.scrollAttachmentStage(stage, -1, 0));

        if (verticalScroll) {

            tool('scroll-up', 'fa-arrow-up', 'Scroll up', () => this.scrollAttachmentStage(stage, 0, -1));

            tool('scroll-down', 'fa-arrow-down', 'Scroll down', () => this.scrollAttachmentStage(stage, 0, 1));

        }

        tool('scroll-right', 'fa-arrow-right', 'Scroll right', () => this.scrollAttachmentStage(stage, 1, 0));

        return tools;

    },


    attachmentSeparator() {

        const separator = document.createElement('span');

        separator.className = 'tt-doc-sep';

        return separator;

    },


    attachmentZoomParts(stage) {

        const tools = stage.previousElementSibling;

        if (!tools || !tools.classList.contains('tt-doc-tools')) return null;

        return {
            label: tools.querySelector('.tt-doc-zoom'),
            reset: tools.querySelector('[data-role="zoom-reset"]'),
            out: tools.querySelector('[data-role="zoom-out"]'),
            in: tools.querySelector('[data-role="zoom-in"]')
        };

    },


    attachmentZoom(stage) {

        return Number(stage.dataset.zoom) || 1;

    },


    setAttachmentZoom(stage, scale) {

        const clamped = Math.min(ATTACHMENT_ZOOM_MAX, Math.max(ATTACHMENT_ZOOM_MIN, scale));

        stage.dataset.zoom = String(clamped);

        if (stage.dataset.kind === 'pdf') {

            this.sizeAttachmentFrame(stage, clamped);

        } else {

            this.sizeAttachmentImage(stage, clamped);

        }

        this.syncAttachmentZoom(stage);

    },


    zoomAttachment(stage, delta) {

        this.setAttachmentZoom(stage, Math.round((this.attachmentZoom(stage) + delta) * 100) / 100);

    },


    syncAttachmentZoom(stage) {

        const parts = this.attachmentZoomParts(stage);

        if (!parts) return;

        const scale = this.attachmentZoom(stage);

        if (parts.label) parts.label.textContent = Math.round(scale * 100) + '%';

        if (parts.out) parts.out.disabled = scale <= ATTACHMENT_ZOOM_MIN;

        if (parts.in) parts.in.disabled = scale >= ATTACHMENT_ZOOM_MAX;

        if (parts.reset) parts.reset.disabled = scale === 1;

    },


    sizeAttachmentImage(stage, scale) {

        const image = stage.querySelector('.tt-doc-image');

        if (!image || !image.naturalWidth) return;

        image.style.width = Math.round(image.naturalWidth * scale) + 'px';

    },


    // The viewer inside an iframe cannot be scripted, but every mainstream
    // browser fits the page to the frame width, so widening the frame is what
    // actually zooms a PDF. The width is measured from the client box because a
    // permanent scrollbar makes `width: 100%` overflow by the bar's own width.
    sizeAttachmentFrame(stage, scale) {

        const frame = stage.querySelector('.tt-doc-frame');

        if (!frame) return;

        const available = stage.clientWidth || 1;

        frame.style.width = Math.round(available * scale) + 'px';

    },


    scrollAttachmentStage(stage, horizontal, vertical) {

        const x = Math.round(stage.clientWidth * ATTACHMENT_SCROLL_STEP) * horizontal;

        const y = Math.round(stage.clientHeight * ATTACHMENT_SCROLL_STEP) * vertical;

        if (!x && !y) return;

        stage.scrollBy({ left: x, top: y, behavior: 'smooth' });

    },


    attachmentLoadingStage(stage, label) {

        stage.innerHTML = '';

        const status = document.createElement('div');

        status.className = 'tt-doc-status';

        status.innerHTML = '<i class="fas fa-spinner fa-spin"></i> <span>Loading ' + label + '…</span>';

        stage.appendChild(status);

    },


    attachmentErrorStage(stage, label, retry) {

        stage.innerHTML = '';

        const status = document.createElement('div');

        status.className = 'tt-doc-status is-error';

        const icon = document.createElement('i');

        icon.className = 'fas fa-triangle-exclamation';

        const text = document.createElement('span');

        text.textContent = 'Could not load this ' + label + '.';

        const button = document.createElement('button');

        button.type = 'button';

        button.className = 'btn btn-secondary';

        button.innerHTML = '<i class="fas fa-rotate-right"></i> <span>Retry</span>';

        button.addEventListener('click', retry);

        status.appendChild(icon);

        status.appendChild(text);

        status.appendChild(button);

        stage.appendChild(status);

    },


    loadAttachmentImage(attachment, requestId, stage) {

        this.attachmentLoadingStage(stage, 'image');

        Api.get(this.attachmentFileUrl(attachment, 'image'), this.attachmentFileParams(), 'blob').then(blob => {

            if (requestId !== this.state.attachmentRequestId) return;

            stage.innerHTML = '';

            const image = document.createElement('img');

            image.className = 'tt-doc-image';

            image.alt = attachment.source_filename || 'Timetable source document';

            image.src = this.trackAttachmentUrl(URL.createObjectURL(blob));

            image.addEventListener('load', () => this.sizeAttachmentImage(stage, this.attachmentZoom(stage)));

            stage.appendChild(image);

            this.sizeAttachmentImage(stage, this.attachmentZoom(stage));

        }).catch(() => {

            if (requestId !== this.state.attachmentRequestId) return;

            this.attachmentErrorStage(stage, 'image', () => this.loadAttachmentImage(attachment, requestId, stage));

        });

    },


    loadAttachmentPdf(attachment, requestId, stage) {

        this.attachmentLoadingStage(stage, 'PDF');

        Api.get(this.attachmentFileUrl(attachment, 'pdf'), this.attachmentFileParams(), 'blob').then(blob => {

            if (requestId !== this.state.attachmentRequestId) return;

            stage.innerHTML = '';

            const frame = document.createElement('iframe');

            frame.className = 'tt-doc-frame';

            frame.title = attachment.source_filename || 'Timetable source document';

            frame.src = this.trackAttachmentUrl(URL.createObjectURL(blob));

            stage.appendChild(frame);

            this.sizeAttachmentFrame(stage, this.attachmentZoom(stage));

        }).catch(() => {

            if (requestId !== this.state.attachmentRequestId) return;

            this.attachmentErrorStage(stage, 'PDF', () => this.loadAttachmentPdf(attachment, requestId, stage));

        });

    },


    // A blob plus an a[download] anchor is not dependable: the browser can
    // ignore the attribute and navigate to the object URL, which breaks as soon
    // as the URL is revoked. Navigating at the endpoint lets the browser save
    // the file itself, the same way the import template does.
    downloadAttachment(attachment, kind) {

        const params = { ...this.attachmentFileParams(), download: '1' };

        window.location.href = Api.downloadUrl(this.attachmentFileUrl(attachment, kind), params);

    },


    formatDate(value) {

        if (!value) return '';

        const date = new Date(value);

        if (isNaN(date.getTime())) return '';

        return date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });

    },


    async fetchFacultyTimetable() {

        const facultyId = document.getElementById('faculty').value;

        const academicYearId = document.getElementById('facultyAcademicYear').value;



        if (!facultyId || !academicYearId) {

            Utils.showToast('Please select academic year and faculty', 'warning');

            return;

        }



        const tbody = document.getElementById('grid-body');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Loading timetable...</td></tr>';



        try {

        const params = {

            faculty_id: facultyId,

            academic_year_id: academicYearId

        };

        const sectionId = document.getElementById('facultySection').value;
        if (sectionId) params.section_id = sectionId;

        console.log('Fetching faculty timetable with params:', params);

        this.state.facultyContext = {

            academic_year: academicYearId,

            faculty: facultyId

        };


            const response = await Api.get('/timetable/timetable/by-faculty/', params);

            this.state.timetableSectionId = String(sectionId || '');

            this.state.timetableData = response;

            this.renderGrid();

            this.renderAttachments();

        } catch (error) {

            Utils.showError('grid-body', 'Failed to load timetable. ' + (error.data?.detail || 'Please try again.'), () => this.fetchFacultyTimetable());

        }

    },



    renderGrid() {

        const tbody = document.getElementById('grid-body');



        // Until a timetable is fetched, keep the default header and show the placeholder
        if (!this.state.timetableData) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Select filters and click "Fetch Timetable" to view</td></tr>';

            return;

        }



        if (!this.state.timeSlots || this.state.timeSlots.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No time slots configured</td></tr>';

            return;

        }



        // Columns (days) come from the DB and are managed from the grid (Add / delete column)

        const columns = this.state.columns || [];

        if (columns.length === 0) {

            tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">No columns configured. Use "Add Column" to create day columns.</td></tr>';

            return;

        }



        // Header: Time Slot + one column per DB column

        const thead = document.getElementById('ttHead');

        if (thead) {

            thead.innerHTML = '<tr><th style="width: 150px;">Time Slot</th>' + columns.map(col => {

                const delBtn = this.state.canManageColumns

                    ? `<button type="button" class="tt-col-del" title="Delete column" onclick="TimetableView.deleteColumn(${col.id})"><i class="fas fa-xmark"></i></button>`

                    : '';

                return `<th>${Utils.escapeHtml(col.name)}${delBtn}</th>`;

            }).join('') + '</tr>';

        }



        // Build rows for each time slot

        let html = '';



        this.state.timeSlots.forEach(slot => {

            const slotLabel = `${this.formatTime(slot.start_time)} - ${this.formatTime(slot.end_time)}`;

            // Break slots (short break / lunch / tea) cannot hold entries
            const isBreakSlot = slot.break_type && slot.break_type !== 'none';
            const breakHasEntries = isBreakSlot && this.countSlotEntries(slot) > 0;



            html += '<tr>';

            // Time-slot cell: privileged roles can click it to add a new time slot
            if (this.state.canManageTimeSlots) {

                // Row tools: insert a row below / delete this time slot
                const tools = `
                        <div class="tt-row-tools">
                            <button type="button" class="tt-icon-btn" title="Add row below" onclick="TimetableView.showAddTimeSlotModal(${slot.id})"><i class="fas fa-plus"></i></button>
                            <button type="button" class="tt-icon-btn tt-danger" title="Delete this time slot row" onclick="TimetableView.deleteTimeSlot(${slot.id})"><i class="fas fa-trash-can"></i></button>
                        </div>
                `;

                html += `<td class="tt-slot-cell" role="button" tabindex="0" title="Add time slot" onclick="TimetableView.showAddTimeSlotModal()" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();TimetableView.showAddTimeSlotModal()}"><i class="fas fa-plus tt-slot-add-icon"></i>${slotLabel}${tools}</td>`;

            } else {

                html += `<td>${slotLabel}</td>`;

            }



            if (isBreakSlot && !breakHasEntries) {

                // Break row: one merged cell, no entries can be added
                html += `<td colspan="${columns.length}" class="tt-break-cell"><i class="fas fa-mug-hot"></i> ${this.breakLabel(slot.break_type)}</td>`;

            } else {

            columns.forEach(col => {

                const entries = this.getEntriesForDayAndSlot(col.day_code, slot.start_time, slot.end_time);



                if (entries.length > 0) {
                    html += '<td>';
                    entries.forEach(entry => {
                        const classes = ['tt-entry'];
                        // Backend returns 'room' as either classroom room_number or laboratory lab_code
                        // We can detect lab by checking if the entry has 'section' field (faculty view) vs 'faculty' field (section view)
                        // Or check if room contains lab code pattern
                        const isLab = this.state.viewType === 'faculty' &&
                                     entry.section && entry.room && entry.room.match(/^LAB-/i);
                        if (isLab) classes.push('lab');

                        // Privileged roles (same gating as the "+" on empty cells) can click
                        // an assigned slot to edit it
                        if (this.state.canAddEntry && entry.id) {
                            classes.push('tt-entry-editable');
                            html += `<div class="${classes.join(' ')}" role="button" tabindex="0" title="Edit timetable entry" onclick="TimetableView.editEntry(${entry.id})" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();TimetableView.editEntry(${entry.id})}">`;
                        } else {
                            html += `<div class="${classes.join(' ')}">`;
                        }
                        html += `<span class="tt-subject">${Utils.escapeHtml(entry.subject_code || '')}</span>`;
                        // For section view, show faculty; for faculty view, show section
                        if (this.state.viewType === 'section') {
                            html += `<span class="tt-faculty">${Utils.escapeHtml(entry.faculty || '')}</span>`;
                        } else {
                            html += `<span class="tt-faculty">${Utils.escapeHtml(entry.section || '')}</span>`;
                        }
                        html += `<span class="tt-room">${Utils.escapeHtml(entry.room || '-')}</span>`;
                        html += `</div>`;
                    });
                    html += '</td>';
                } else {
                    if (this.state.canAddEntry && !isBreakSlot) {
                        html += `<td class="tt-empty-cell"><a class="tt-empty tt-add" role="button" tabindex="0" title="Add timetable entry in this slot" onclick="TimetableView.openAddEntryModal('${col.day_code}', ${slot.id})" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();TimetableView.openAddEntryModal('${col.day_code}', ${slot.id})}"><i class="fas fa-plus"></i></a></td>`;
                    } else {
                        html += '<td><span class="tt-empty">-</span></td>';
                    }
                }

            });

            }



            html += '</tr>';

        });



        tbody.innerHTML = html;

    },



    getEntriesForDayAndSlot(day, startTime, endTime) {
        if (!this.state.timetableData) return [];

        const dayEntries = this.state.timetableData[day] || [];
        const startTimeStr = this.formatTime(startTime);
        const endTimeStr = this.formatTime(endTime);

        console.log(`Checking ${day} for slot ${startTimeStr}-${endTimeStr}:`, dayEntries.length, 'entries found');

        return dayEntries.filter(entry => {
            // Backend returns 'slot' as "HH:MM-HH:MM", need to split and compare
            const entrySlot = entry.slot || '';
            const entryStart = entrySlot.split('-')[0];
            const entryEnd = entrySlot.split('-')[1] || '';

            const match = entryStart === startTimeStr && entryEnd === endTimeStr;
            if (match) {
                console.log('Matched entry:', entry);
            }
            return match;
        });
    },



    formatTime(timeStr) {

        if (!timeStr) return '';

        // Format "HH:MM:SS" to "HH:MM"

        if (timeStr.includes(':')) {

            const parts = timeStr.split(':');

            return `${parts[0]}:${parts[1]}`;

        }

        return timeStr;

    },



    buildCreateUrl(day, slot) {

        const ctx = this.state.viewType === 'section' ? this.state.sectionContext : this.state.facultyContext;

        const params = new URLSearchParams();

        if (ctx) {
            if (ctx.academic_year) params.set('academic_year', ctx.academic_year);
            if (ctx.program) params.set('program', ctx.program);
            if (ctx.course_year) params.set('course_year', ctx.course_year);
            if (ctx.section) params.set('section', ctx.section);
        }

        params.set('day', day);

        if (slot && slot.id) params.set('time_slot', slot.id);

        return `/timetable/create/?${params.toString()}`;

    },



    // editEntry(entryId) is defined with the Add/Edit Entry modal below -
    // clicking a filled cell opens the edit popup (no page redirect)



    clearGrid() {

        // Restore the default header + placeholder
        const thead = document.getElementById('ttHead');

        if (thead) {

            thead.innerHTML = '<tr><th>Time Slot</th><th>Monday</th><th>Tuesday</th><th>Wednesday</th><th>Thursday</th><th>Friday</th><th>Saturday</th></tr>';

        }

        const tbody = document.getElementById('grid-body');

        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-secondary">Select filters and click "Fetch Timetable" to view</td></tr>';

        // The documents belong to the timetable that just went away, so they go
        // with it. Leaving them up would show one view's source documents under
        // another view's grid, and their object URLs would never be released.
        const attachments = document.getElementById('ttAttachments');

        if (attachments) attachments.innerHTML = '';

        const attachmentsCard = document.getElementById('ttAttachmentsCard');

        if (attachmentsCard) attachmentsCard.style.display = 'none';

        this.releaseAttachmentUrls();

        this.state.timetableSectionId = '';

    },



    checkPermissions() {
        // Super Admin / Platform Admin / HOD can add entries by clicking empty slots
        this.state.canAddEntry = Auth.hasRole('super_admin') || Auth.hasRole('platform_admin') || Auth.hasRole('hod');
        // Roles allowed by the API to create time slots (POST /timetable/time-slots/)
        this.state.canManageTimeSlots = Auth.hasAnyRole('super_admin', 'hod', 'principal');
        // Column (day) management uses the same role set as time slots
        this.state.canManageColumns = Auth.hasAnyRole('super_admin', 'hod', 'principal');

        // Show the builder toolbar buttons per role
        const ttAddColBtn = document.getElementById('ttAddColBtn');
        if (ttAddColBtn) {
            ttAddColBtn.style.display = this.state.canManageColumns ? '' : 'none';
        }
        const ttAddSlotBtn = document.getElementById('ttAddSlotBtn');
        if (ttAddSlotBtn) {
            ttAddSlotBtn.style.display = this.state.canManageTimeSlots ? '' : 'none';
        }
    },



    showAddTimeSlotModal(afterSlotId = null) {
        const modal = document.getElementById('timeSlotModal');
        if (modal) {
            modal.classList.add('active');
            const form = document.getElementById('timeSlotForm');
            if (form) {
                form.reset();
            }

            // "Add row below": prefill from the slot the action was clicked on
            if (afterSlotId) {
                const slot = (this.state.timeSlots || []).find(s => s.id === afterSlotId);
                if (slot) {
                    document.getElementById('slotNumber').value = (slot.slot_number || 0) + 1;
                    if (slot.end_time) {
                        document.getElementById('startTime').value = this.formatTime(slot.end_time);
                        document.getElementById('endTime').value = this.addMinutes(slot.end_time, 60);
                    }
                }
            }
        }
    },

    hideTimeSlotModal() {
        const modal = document.getElementById('timeSlotModal');
        if (modal) {
            modal.classList.remove('active');
        }
    },



    async saveTimeSlot() {
        const slotNumber = document.getElementById('slotNumber').value;
        const startTime = document.getElementById('startTime').value;
        const endTime = document.getElementById('endTime').value;
        const breakType = document.getElementById('breakType').value;
        const isActive = document.getElementById('isActive').checked;

        if (!slotNumber || !startTime || !endTime) {
            Utils.showToast('Please fill in all required fields', 'warning');
            return;
        }

        try {
            const data = {
                slot_number: parseInt(slotNumber),
                start_time: startTime,
                end_time: endTime,
                break_type: breakType,
                is_active: isActive
            };

            await Api.post('/timetable/time-slots/', data);
            Utils.showToast('Time slot created successfully', 'success');
            this.hideTimeSlotModal();
            await this.loadTimeSlots(); // Reload time slots
            this.renderGrid(); // Re-render grid so the new slot row appears
        } catch (error) {
            Utils.showToast('Failed to create time slot: ' + (error.data?.detail || error.message), 'error');
        }
    },



    // ---- Builder mode: delete a time slot row ----

    async deleteTimeSlot(slotId) {
        const slot = (this.state.timeSlots || []).find(s => s.id === slotId);
        if (!slot) return;
        // The backend blocks deleting a slot that has entries (PROTECT) -
        // check the fetched data first for a friendlier message
        const entries = this.countSlotEntries(slot);
        if (entries > 0) {
            Utils.showToast(`Cannot delete: ${entries} timetable entr${entries === 1 ? 'y' : 'ies'} use this time slot. Delete them first.`, 'warning');
            return;
        }
        const label = `${this.formatTime(slot.start_time)} - ${this.formatTime(slot.end_time)}`;
        if (!confirm(`Delete time slot ${label}?`)) return;
        try {
            await Api.delete(`/timetable/time-slots/${slotId}/`);
            Utils.showToast('Time slot deleted', 'success');
            await this.loadTimeSlots();
            this.renderGrid();
        } catch (error) {
            Utils.showToast('Failed to delete time slot: ' + (error.data?.detail || error.message || ''), 'danger');
        }
    },

    // Count fetched entries that fall in this time slot (all columns)
    countSlotEntries(slot) {
        if (!this.state.timetableData) return 0;
        const startStr = this.formatTime(slot.start_time);
        const endStr = this.formatTime(slot.end_time);
        let count = 0;
        (this.state.columns || []).forEach(col => {
            (this.state.timetableData[col.day_code] || []).forEach(entry => {
                const parts = (entry.slot || '').split('-');
                if (parts[0] === startStr && parts[1] === endStr) count++;
            });
        });
        return count;
    },



    // ---- Builder mode: add / delete columns (days), stored in the DB ----

    showAddColumnModal() {
        const modal = document.getElementById('ttColumnModal');
        if (modal) {
            modal.classList.add('active');
            const input = document.getElementById('ttColumnName');
            input.value = '';
            setTimeout(() => input.focus(), 50);
        }
    },

    hideColumnModal() {
        const modal = document.getElementById('ttColumnModal');
        if (modal) {
            modal.classList.remove('active');
        }
    },

    async saveColumn() {
        const name = document.getElementById('ttColumnName').value.trim();
        if (!name) {
            Utils.showToast('Please enter a column name', 'warning');
            return;
        }

        const saveBtn = document.getElementById('ttSaveColumn');
        saveBtn.disabled = true;
        saveBtn.textContent = 'Saving...';

        try {
            await Api.post('/timetable/columns/', { name: name });
            Utils.showToast('Column added successfully', 'success');
            this.hideColumnModal();
            await this.loadColumns();
            // Re-render only if a timetable is fetched (header shows the columns)
            if (this.state.timetableData) {
                this.renderGrid();
            }
        } catch (error) {
            Utils.showToast('Failed to add column: ' + (error.data?.detail || error.data?.error || error.message || ''), 'danger');
        } finally {
            saveBtn.disabled = false;
            saveBtn.textContent = 'Save Column';
        }
    },

    async deleteColumn(colId) {
        const col = (this.state.columns || []).find(c => c.id === colId);
        if (!col) return;
        // The backend blocks deleting a column that has entries - check the
        // fetched data first for a friendlier message
        const entries = this.countColumnEntries(col.day_code);
        if (entries > 0) {
            Utils.showToast(`Cannot delete: ${entries} timetable entr${entries === 1 ? 'y' : 'ies'} use "${col.name}". Delete them first.`, 'warning');
            return;
        }
        if (!confirm(`Delete column "${col.name}"?`)) return;
        try {
            await Api.delete(`/timetable/columns/${colId}/`);
            Utils.showToast('Column deleted', 'success');
            await this.loadColumns();
            if (this.state.timetableData) {
                this.renderGrid();
            }
        } catch (error) {
            Utils.showToast('Failed to delete column: ' + (error.data?.detail || error.data?.error || error.message || ''), 'danger');
        }
    },

    // Count fetched entries in one column (all time slots)
    countColumnEntries(dayCode) {
        if (!this.state.timetableData) return 0;
        return (this.state.timetableData[dayCode] || []).length;
    },

    // Display label for a break-type time slot
    breakLabel(breakType) {
        const labels = {
            short_break: 'Short Break',
            lunch: 'Lunch Break',
            tea: 'Tea Break'
        };
        return labels[breakType] || 'Break';
    },

    // "HH:MM" + minutes, used to suggest the next slot's times
    addMinutes(hhmm, mins) {
        if (!hhmm || !hhmm.includes(':')) return '';
        const [h, m] = hhmm.split(':').map(Number);
        const total = h * 60 + m + mins;
        const hh = String(Math.floor(total / 60) % 24).padStart(2, '0');
        const mm = String(total % 60).padStart(2, '0');
        return `${hh}:${mm}`;
    },

    // ---- Add/Edit Timetable Entry modal (+ icon / clicking an entry) ----

    async openAddEntryModal(day, slotId) {
        const slot = (this.state.timeSlots || []).find(s => s.id === slotId);
        if (!slot) {
            Utils.showToast('Time slot not found', 'warning');
            return;
        }
        // Break slots cannot hold entries
        if (slot.break_type && slot.break_type !== 'none') {
            Utils.showToast(`Entries are not allowed in a ${this.breakLabel(slot.break_type)} slot`, 'warning');
            return;
        }

        const ctx = this.state.viewType === 'section' ? this.state.sectionContext : this.state.facultyContext;
        if (!ctx) {
            Utils.showToast('Please fetch a timetable first', 'warning');
            return;
        }

        this.state.entryModal = {
            mode: 'add',
            entryId: null,
            day,
            slotId,
            slotLabel: `${this.formatTime(slot.start_time)} - ${this.formatTime(slot.end_time)}`,
            allocations: [],
            classrooms: [],
            laboratories: [],
            // Fixed context for section-view saves (edit mode fills its own)
            academicYear: this.state.viewType === 'section' ? ctx.academic_year : undefined,
            courseYear: this.state.viewType === 'section' ? ctx.course_year : undefined,
            section: this.state.viewType === 'section' ? ctx.section : undefined
        };

        const dayLabel = day.charAt(0).toUpperCase() + day.slice(1);
        let contextHtml = `<strong>${dayLabel}</strong> &middot; ${this.state.entryModal.slotLabel}`;
        if (this.state.viewType === 'section') {
            const sectionSelect = document.getElementById('section');
            const sectionText = sectionSelect && sectionSelect.selectedIndex >= 0
                ? sectionSelect.options[sectionSelect.selectedIndex].textContent
                : (ctx.section || '');
            contextHtml += ` &middot; Section: <strong>${Utils.escapeHtml(sectionText)}</strong>`;
        } else {
            contextHtml += ` &middot; Faculty view`;
        }
        document.getElementById('ttEntryContext').innerHTML = contextHtml;

        document.getElementById('ttEntryModalTitle').textContent = 'Add Timetable Entry';
        document.getElementById('ttEntryPublished').checked = true;

        // Delete applies to existing entries only (Builder mode)
        const addDelBtn = document.getElementById('ttEntryDelete');
        if (addDelBtn) addDelBtn.style.display = 'none';

        // Load allocations + rooms in parallel, then populate the modal
        const modal = document.getElementById('ttEntryModal');
        modal.classList.add('active');

        try {
            const allocOpts = this.state.viewType === 'section'
                ? { courseYear: ctx.course_year, section: ctx.section }
                : { faculty: ctx.faculty, academicYear: ctx.academic_year };
            await Promise.all([
                this.loadEntryAllocations(allocOpts),
                this.loadEntryRooms()
            ]);
            this.populateEntryFaculty();
            this.onEntryFacultyChange();
            document.getElementById('ttEntryRoomType').value = 'classroom';
            this.onEntryRoomTypeChange();
        } catch (error) {
            console.error('Failed to prepare entry modal:', error);
            Utils.showToast('Failed to load options. ' + (error.data?.detail || error.message || ''), 'danger');
        }
    },

    async editEntry(entryId) {
        let entry;
        try {
            entry = await Api.get(`/timetable/timetable-entries/${entryId}/`);
        } catch (error) {
            Utils.showToast('Failed to load entry. ' + (error.data?.detail || error.message || ''), 'danger');
            return;
        }

        const slotInfo = entry.time_slot_info || {};
        this.state.entryModal = {
            mode: 'edit',
            entryId: entry.id,
            day: entry.day,
            slotId: entry.time_slot,
            slotLabel: (slotInfo.start_time && slotInfo.end_time)
                ? `${this.formatTime(slotInfo.start_time)} - ${this.formatTime(slotInfo.end_time)}`
                : '',
            allocations: [],
            classrooms: [],
            laboratories: [],
            academicYear: entry.academic_year,
            courseYear: entry.course_year,
            section: entry.section
        };

        const dayLabel = entry.day ? (entry.day.charAt(0).toUpperCase() + entry.day.slice(1)) : '';
        document.getElementById('ttEntryContext').innerHTML =
            `<strong>${dayLabel}</strong> &middot; ${this.state.entryModal.slotLabel}` +
            ` &middot; Section: <strong>${Utils.escapeHtml(entry.section_name || entry.section || '')}</strong>`;

        document.getElementById('ttEntryModalTitle').textContent = 'Edit Timetable Entry';

        // Existing entries can be deleted from the edit modal
        const editDelBtn = document.getElementById('ttEntryDelete');
        if (editDelBtn) editDelBtn.style.display = '';

        const modal = document.getElementById('ttEntryModal');
        modal.classList.add('active');

        try {
            await Promise.all([
                this.loadEntryAllocations({ courseYear: entry.course_year, section: entry.section }),
                this.loadEntryRooms()
            ]);
            this.populateEntryFaculty(entry.faculty);
            this.onEntryFacultyChange(entry.faculty_subject_allocation);

            const roomType = entry.is_lab ? 'laboratory' : 'classroom';
            document.getElementById('ttEntryRoomType').value = roomType;
            this.onEntryRoomTypeChange();
            const roomId = roomType === 'laboratory' ? entry.laboratory : entry.classroom;
            document.getElementById('ttEntryRoom').value = roomId || '';

            document.getElementById('ttEntryPublished').checked = !!entry.is_published;
        } catch (error) {
            console.error('Failed to prepare edit modal:', error);
            Utils.showToast('Failed to load options. ' + (error.data?.detail || error.message || ''), 'danger');
        }
    },

    hideEntryModal() {
        const modal = document.getElementById('ttEntryModal');
        if (modal) modal.classList.remove('active');
    },

    // Options: { courseYear, section } scopes to one section's allocations;
    // { faculty, academicYear } scopes to one faculty's allocations
    async loadEntryAllocations({ courseYear, section, faculty, academicYear } = {}) {
        let url;
        if (courseYear) {
            // Section scope (add in section view / any edit)
            url = `/academic/faculty-subject-allocations/?course_year=${courseYear}&is_active=true`;
            if (section) url += `&section=${section}`;
        } else if (faculty) {
            // Faculty scope (add in faculty view)
            url = `/academic/faculty-subject-allocations/?faculty=${faculty}&is_active=true`;
        } else {
            url = `/academic/faculty-subject-allocations/?is_active=true`;
        }
        const response = await Api.get(url);
        let allocations = response.results || response || [];

        // Client-side scoping for the faculty view (AY not a server filter)
        if (!courseYear && academicYear) {
            allocations = allocations.filter(a => String(a.academic_year) === String(academicYear));
        }

        this.state.entryModal.allocations = allocations;
    },

    async loadEntryRooms() {
        const em = this.state.entryModal;
        const [classroomRes, labRes] = await Promise.all([
            Api.get('/timetable/classrooms/', { is_active: true }),
            Api.get('/timetable/laboratories/', { is_active: true })
        ]);
        const classrooms = classroomRes.results || classroomRes || [];
        const laboratories = labRes.results || labRes || [];

        // Determine which rooms are already taken in this cell (same day +
        // time slot + academic year) so the dropdown can disable them.
        const ctx = this.state.viewType === 'section' ? this.state.sectionContext : this.state.facultyContext;
        const queryAy = em.academicYear || (ctx ? ctx.academic_year : null);

        try {
            const params = { day: em.day };
            if (em.slotId) params.time_slot = em.slotId;
            if (queryAy) params.academic_year = queryAy;
            const entriesRes = await Api.get('/timetable/timetable-entries/', params);
            const cellEntries = entriesRes.results || entriesRes || [];

            const occupiedClassrooms = new Set();
            const occupiedLabs = new Set();
            cellEntries.forEach(entry => {
                // The entry being edited keeps its own room selectable
                if (em.mode === 'edit' && em.entryId && String(entry.id) === String(em.entryId)) return;
                if (entry.classroom) occupiedClassrooms.add(String(entry.classroom));
                if (entry.laboratory) occupiedLabs.add(String(entry.laboratory));
            });

            classrooms.forEach(r => { r._occupied = occupiedClassrooms.has(String(r.id)); });
            laboratories.forEach(r => { r._occupied = occupiedLabs.has(String(r.id)); });
        } catch (error) {
            // Occupancy is a UX nicety - if it fails, show all rooms and let
            // the backend conflict validation catch bad picks
            console.warn('Could not load room occupancy:', error);
            classrooms.forEach(r => { r._occupied = false; });
            laboratories.forEach(r => { r._occupied = false; });
        }

        this.state.entryModal.classrooms = classrooms;
        this.state.entryModal.laboratories = laboratories;
    },

    populateEntryFaculty(selectedFacultyId = null) {
        const em = this.state.entryModal;
        const facultySelect = document.getElementById('ttEntryFaculty');
        const subjectSelect = document.getElementById('ttEntrySubject');

        const ctx = this.state.viewType === 'section' ? this.state.sectionContext : this.state.facultyContext;

        // Distinct faculties from the scoped allocations
        const seen = new Set();
        const faculties = [];
        em.allocations.forEach(a => {
            if (a.faculty && !seen.has(a.faculty)) {
                seen.add(a.faculty);
                faculties.push({ id: a.faculty, name: a.faculty_name || `Faculty #${a.faculty}` });
            }
        });

        facultySelect.innerHTML = '<option value="">-- Select Faculty --</option>';
        faculties.forEach(f => {
            const option = document.createElement('option');
            option.value = f.id;
            option.textContent = Utils.escapeHtml(f.name);
            facultySelect.appendChild(option);
        });

        if (selectedFacultyId) {
            facultySelect.value = selectedFacultyId;
        }

        // Faculty view ADD: the faculty is fixed by the filter - lock it.
        // Edit mode keeps it selectable (options are scoped to the entry's
        // section, so any listed faculty is valid).
        if (em.mode !== 'edit' && this.state.viewType === 'faculty' && ctx.faculty) {
            facultySelect.value = ctx.faculty;
            facultySelect.disabled = true;
        } else {
            facultySelect.disabled = faculties.length === 0;
        }

        subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';
        subjectSelect.disabled = true;

        if (em.allocations.length === 0) {
            facultySelect.innerHTML = '<option value="">No faculty allocations for this context</option>';
            Utils.showToast('No active faculty-subject allocations found for the selected filters', 'warning');
        }
    },

    onEntryFacultyChange(selectedAllocationId = null) {
        const em = this.state.entryModal;
        if (!em) return;
        const facultyId = document.getElementById('ttEntryFaculty').value;
        const subjectSelect = document.getElementById('ttEntrySubject');

        const options = em.allocations.filter(a => String(a.faculty) === String(facultyId));
        subjectSelect.innerHTML = '<option value="">-- Select Subject --</option>';
        options.forEach(a => {
            const option = document.createElement('option');
            option.value = a.id; // allocation id - the API resolves faculty+subject from it
            const label = this.state.viewType === 'section'
                ? `${a.course_subject_code || ''} - ${a.course_subject_name || ''}`
                : `${a.course_subject_code || ''} - ${a.course_subject_name || ''} (${a.section_name || 'Section ' + a.section})`;
            option.textContent = Utils.escapeHtml(label);
            subjectSelect.appendChild(option);
        });
        if (selectedAllocationId) {
            subjectSelect.value = selectedAllocationId;
        }
        subjectSelect.disabled = options.length === 0;
    },

    onEntryRoomTypeChange() {
        const em = this.state.entryModal;
        if (!em) return;
        const roomType = document.getElementById('ttEntryRoomType').value;
        const roomSelect = document.getElementById('ttEntryRoom');
        const rooms = roomType === 'laboratory' ? em.laboratories : em.classrooms;

        roomSelect.innerHTML = rooms.length
            ? '<option value="">-- Select Room --</option>'
            : `<option value="">No ${roomType === 'laboratory' ? 'laboratories' : 'classrooms'} available</option>`;
        let freeCount = 0;
        rooms.forEach(r => {
            const option = document.createElement('option');
            option.value = r.id;
            const label = r.room_number || r.lab_code || r.name || `#${r.id}`;
            if (r._occupied) {
                // Already used in this day/slot - visible but not pickable
                option.textContent = `${label} (Occupied)`;
                option.disabled = true;
            } else {
                option.textContent = Utils.escapeHtml(label);
                freeCount++;
            }
            roomSelect.appendChild(option);
        });
        roomSelect.disabled = rooms.length === 0 || freeCount === 0;
    },

    async saveEntryModal() {
        const em = this.state.entryModal;
        if (!em) return;

        const allocationId = document.getElementById('ttEntrySubject').value;
        const roomType = document.getElementById('ttEntryRoomType').value;
        const roomId = document.getElementById('ttEntryRoom').value;
        const isPublished = document.getElementById('ttEntryPublished').checked;

        if (!allocationId || !roomId) {
            Utils.showToast('Please select faculty, subject and room', 'warning');
            return;
        }

        const isEdit = em.mode === 'edit' && em.entryId;
        const payload = {
            faculty_subject_allocation: parseInt(allocationId),
            day: em.day,
            time_slot: em.slotId,
            is_published: isPublished
        };
        if (roomType === 'laboratory') {
            payload.laboratory = parseInt(roomId);
            // Clear the other room type (model forbids both being set)
            payload.classroom = null;
        } else {
            payload.classroom = parseInt(roomId);
            payload.laboratory = null;
        }
        if (em.courseYear && em.section) {
            // Fixed context: section view / edit mode
            payload.academic_year = em.academicYear;
            payload.course_year = em.courseYear;
            payload.section = em.section;
        } else {
            // Faculty view add: the allocation carries section/course year/AY
            const alloc = em.allocations.find(a => String(a.id) === String(allocationId));
            if (alloc) {
                payload.academic_year = alloc.academic_year;
                payload.course_year = alloc.course_year;
                payload.section = alloc.section;
            }
        }

        const saveBtn = document.getElementById('saveTtEntry');
        saveBtn.disabled = true;
        saveBtn.textContent = 'Saving...';

        try {
            if (isEdit) {
                await Api.patch(`/timetable/timetable-entries/${em.entryId}/`, payload);
                Utils.showToast('Timetable entry updated successfully', 'success');
            } else {
                await Api.post('/timetable/timetable-entries/', payload);
                Utils.showToast('Timetable entry added successfully', 'success');
            }
            this.hideEntryModal();
            // Refresh the grid for the active view
            if (this.state.viewType === 'faculty') {
                await this.fetchFacultyTimetable();
            } else {
                await this.fetchSectionTimetable();
            }
        } catch (error) {
            const detail = error.data?.detail || error.data?.error || error.message || (isEdit ? 'Failed to update entry' : 'Failed to add entry');
            // DRF validation errors may come as an object of field -> [msgs]
            if (error.data && typeof error.data === 'object' && !error.data.detail && !error.data.error) {
                const firstKey = Object.keys(error.data)[0];
                if (firstKey) {
                    const val = error.data[firstKey];
                    Utils.showToast(Array.isArray(val) ? val[0] : `${firstKey}: ${val}`, 'danger');
                    return;
                }
            }
            Utils.showToast(String(detail), 'danger');
        } finally {
            saveBtn.disabled = false;
            saveBtn.textContent = 'Save Entry';
        }
    },

    // ---- Builder mode: delete the entry being edited in the modal ----

    async deleteEntryFromModal() {
        const em = this.state.entryModal;
        if (!em || em.mode !== 'edit' || !em.entryId) return;

        if (!confirm('Delete this timetable entry?')) return;

        const delBtn = document.getElementById('ttEntryDelete');
        delBtn.disabled = true;

        try {
            await Api.delete(`/timetable/timetable-entries/${em.entryId}/`);
            Utils.showToast('Timetable entry deleted', 'success');
            this.hideEntryModal();
            // Refresh the grid for the active view
            if (this.state.viewType === 'faculty') {
                await this.fetchFacultyTimetable();
            } else {
                await this.fetchSectionTimetable();
            }
        } catch (error) {
            const detail = error.data?.detail || error.data?.error || error.message || 'Failed to delete entry';
            Utils.showToast(String(detail), 'danger');
        } finally {
            delBtn.disabled = false;
        }
    }

};

