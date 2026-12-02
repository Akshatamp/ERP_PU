// Menu configuration by role
const MENU_CONFIG = {
    super_admin: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Admissions', items: [
            { label: 'Admission Applications', icon: 'fas fa-user-graduate', url: '/admissions/applications/' },
            { label: 'Admission Cycles', icon: 'fas fa-calendar-alt', url: '/admissions/cycles/' },
            // { label: 'Admission Statistics', icon: 'fas fa-chart-bar', url: '/admissions/statistics/' },
            { label: 'Application Form', icon: 'fas fa-clipboard-check', url: '/apply-now/{institution}/' },
            { label: 'Application Form QR', icon: 'fas fa-qrcode', url: '/admissions/application-qr/' },
        ]},
        { group: 'Academic Setup', items: [
            { label: 'Academic Years', icon: 'fas fa-calendar', url: '/academic-years/' },
            { label: 'Departments', icon: 'fas fa-building', url: '/departments/' },
            { label: 'Programs', icon: 'fas fa-book', url: '/programs/' },
            { label: 'Years', icon: 'fas fa-layer-group', url: '/semesters/' },
            { label: 'Sections', icon: 'fas fa-object-group', url: '/sections/' },
            { label: 'Subject Master', icon: 'fas fa-list-alt', url: '/subjects/' },
            { label: 'Course Subjects', icon: 'fas fa-link', url: '/course-subjects/' },
            { label: 'Faculty Allocation', icon: 'fas fa-user-check', url: '/faculty-allocations/' },
            { label: 'Study Materials', icon: 'fas fa-file-upload', url: '/study-materials/' },
        ]},
        { group: 'Student Management', items: [
            { label: 'Students', icon: 'fas fa-user-graduate', url: '/students/' },
            { label: 'Documents', icon: 'fas fa-file-alt', url: '/documents/' },
            { label: 'Promotions', icon: 'fas fa-arrow-up', url: '/promotions/' },
            // { label: 'Language Approvals', icon: 'fas fa-language', url: '/enrollment/elective-selections/' },
        ]},
        { group: 'Timetable', items: [
            { label: 'Timetable', icon: 'fas fa-clock', url: '/timetable/' },
            { label: 'Time Slots', icon: 'fas fa-hourglass-half', url: '/timetable/time-slots/' },
            { label: 'Classrooms', icon: 'fas fa-door-open', url: '/timetable/classrooms/' },
            { label: 'Laboratories', icon: 'fas fa-flask', url: '/timetable/laboratories/' },
        ]},
        { group: 'Attendance', items: [
            { label: 'Mark Attendance', icon: 'fas fa-clipboard-check', url: '/attendance/' },
            { label: 'Daily Attendance Summary', icon: 'fas fa-calendar-day', url: '/attendance/daily-summary/' },
            { label: 'Attendance Summary', icon: 'fas fa-chart-bar', url: '/attendance/summary/' },
            { label: 'Faculty Attendance Summary', icon: 'fas fa-chalkboard-teacher', url: '/attendance/faculty/summary/' },
            { label: 'Defaulters', icon: 'fas fa-exclamation-triangle', url: '/attendance/defaulters/' },
        ]},
        { group: 'Assignments', items: [
            { label: 'Assignments', icon: 'fas fa-tasks', url: '/assignments/' },
            { label: 'Create Assignment', icon: 'fas fa-plus', url: '/assignments/create/' },
        ]},
        { group: 'Examinations', items: [
            { label: 'Exam Types', icon: 'fas fa-list-ol', url: '/exams/types/' },
            { label: 'Exam Schedule', icon: 'fas fa-calendar-check', url: '/exams/' },
            { label: 'Marks Verification', icon: 'fas fa-clipboard-check', url: '/exams/marks-verification/' },
            // { label: 'Hall Tickets', icon: 'fas fa-ticket-alt', url: '/exams/hall-tickets/' },
            // { label: 'Seating', icon: 'fas fa-chair', url: '/exams/seating/' },
        ]},
        { group: 'Results', items: [
            { label: 'Grade Cards', icon: 'fas fa-certificate', url: '/results/' },
            { label: 'Result Analysis', icon: 'fas fa-chart-pie', url: '/results/analysis/' },
            { label: 'Promotions', icon: 'fas fa-level-up-alt', url: '/results/promotions/' },
        ]},
        { group: 'Finance', items: [
            { label: 'Fee Structure', icon: 'fas fa-money-bill-wave', url: '/fees/structure/' },
            { label: 'Fee Assignment', icon: 'fas fa-file-invoice-dollar', url: '/fees/assign/' },
            { label: 'Fee Collection', icon: 'fas fa-cash-register', url: '/fees/collect/' },
            { label: 'Fee Summary', icon: 'fas fa-receipt', url: '/fees/summary/' },
            // { label: 'Refunds', icon: 'fas fa-undo-alt', url: '/fees/refunds/' },
            { label: 'Fee Reports', icon: 'fas fa-chart-line', url: '/fees/reports/' },
        ]},
        { group: 'Human Resources', items: [
            { label: 'HOD Allocation', icon: 'fas fa-user-tie', url: '/departments/' },
            { label: 'My Leaves', icon: 'fas fa-calendar-minus', url: '/my-leaves/' },
            { label: 'Leave Types', icon: 'fas fa-tags', url: '/hr/leave-types/' },
            { label: 'Designations', icon: 'fas fa-user-tag', url: '/hr/designations/' },
            { label: 'Employees', icon: 'fas fa-id-badge', url: '/hr/employees/' },
            { label: 'Recruitments', icon: 'fas fa-briefcase', url: '/hr/recruitments/' },
            { label: 'Leave Management', icon: 'fas fa-calendar-minus', url: '/hr/leaves/' },
            { label: 'Salary Structure', icon: 'fas fa-file-invoice-dollar', url: '/hr/salary-structure/' },
            { label: 'Payroll', icon: 'fas fa-wallet', url: '/hr/payroll/' },
            { label: 'Payslips', icon: 'fas fa-file-pdf', url: '/hr/payslips/' },
        ]},
        { group: 'Communication', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
        { group: 'Alumni', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/alumni/dashboard/' },
            { label: 'Registration Requests', icon: 'fas fa-user-plus', url: '/alumni/registrations/', badge: 'pending_registrations' },
            { label: 'Approved Alumni', icon: 'fas fa-user-check', url: '/alumni/approved/' },
            { label: 'Pending Alumni', icon: 'fas fa-clock', url: '/alumni/pending/' },
            { label: 'Rejected Alumni', icon: 'fas fa-user-times', url: '/alumni/rejected/' },
            { label: 'Suspended Alumni', icon: 'fas fa-user-slash', url: '/alumni/suspended/' },
            { label: 'Alumni Directory', icon: 'fas fa-address-book', url: '/alumni/directory/' },
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/alumni/events/' },
            { label: 'Jobs', icon: 'fas fa-briefcase', url: '/alumni/jobs/' },
            { label: 'Announcements', icon: 'fas fa-bullhorn', url: '/alumni/announcements/' },
            { label: 'Reports', icon: 'fas fa-chart-bar', url: '/alumni/reports/' },
        ]},
        { group: 'System', items: [
            { label: 'User Management', icon: 'fas fa-users-cog', url: '/users/' },
            { label: 'Roles', icon: 'fas fa-user-shield', url: '/roles/' },
            // { label: 'Permissions', icon: 'fas fa-lock', url: '/permissions/' },
            { label: 'Audit Logs', icon: 'fas fa-history', url: '/audit-logs/' },
            { label: 'Reports', icon: 'fas fa-chart-bar', url: '/reports/' },
        ]},
    ],
    platform_admin: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Institutions', items: [
            { label: 'All Institutions', icon: 'fas fa-university', url: '/institutions/' },
        ]},
        { group: 'Communication', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
        { group: 'Access Control', items: [
            { label: 'User Management', icon: 'fas fa-users-cog', url: '/users/' },
            { label: 'Roles', icon: 'fas fa-user-shield', url: '/roles/' },
            // { label: 'Permissions', icon: 'fas fa-lock', url: '/permissions/' },
        ]},
        { group: 'System', items: [
            { label: 'Audit Logs', icon: 'fas fa-history', url: '/audit-logs/' },
            { label: 'Reports', icon: 'fas fa-chart-bar', url: '/reports/' },
        ]},
    ],
    principal: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Academic', items: [
            { label: 'Academic Years', icon: 'fas fa-calendar', url: '/academic-years/' },
            { label: 'Departments', icon: 'fas fa-building', url: '/departments/' },
            { label: 'Programs', icon: 'fas fa-book', url: '/programs/' },
        ]},
        { group: 'Student Management', items: [
            { label: 'Students', icon: 'fas fa-user-graduate', url: '/students/' },
        ]},
        { group: 'Timetable', items: [
            { label: 'Timetable', icon: 'fas fa-clock', url: '/timetable/' },
            { label: 'Time Slots', icon: 'fas fa-hourglass-half', url: '/timetable/time-slots/' },
            { label: 'Classrooms', icon: 'fas fa-door-open', url: '/timetable/classrooms/' },
            { label: 'Laboratories', icon: 'fas fa-flask', url: '/timetable/laboratories/' },
        ]},
        { group: 'Attendance', items: [
            { label: 'Daily Attendance Summary', icon: 'fas fa-calendar-day', url: '/attendance/daily-summary/' },
            { label: 'Attendance Summary', icon: 'fas fa-chart-bar', url: '/attendance/summary/' },
            { label: 'Faculty Attendance Summary', icon: 'fas fa-chalkboard-teacher', url: '/attendance/faculty/summary/' },
            // { label: 'Faculty Attendance', icon: 'fas fa-chalkboard-teacher', url: '/attendance/faculty/' },
            { label: 'Defaulters', icon: 'fas fa-exclamation-triangle', url: '/attendance/defaulters/' },
        ]},
        { group: 'Assignments', items: [
            { label: 'Assignments', icon: 'fas fa-tasks', url: '/assignments/' },
        ]},
        { group: 'Examinations', items: [
            { label: 'Exam Types', icon: 'fas fa-list-ol', url: '/exams/types/' },
            { label: 'Exam Schedule', icon: 'fas fa-calendar-check', url: '/exams/' },
            { label: 'Marks Verification', icon: 'fas fa-clipboard-check', url: '/exams/marks-verification/' },
            // { label: 'Hall Tickets', icon: 'fas fa-ticket-alt', url: '/exams/hall-tickets/' },
            // { label: 'Seating', icon: 'fas fa-chair', url: '/exams/seating/' },
        ]},
        { group: 'Results', items: [
            { label: 'Grade Cards', icon: 'fas fa-certificate', url: '/results/' },
            { label: 'Result Analysis', icon: 'fas fa-chart-pie', url: '/results/analysis/' },
        ]},
        { group: 'Finance', items: [
            { label: 'Fee Summary', icon: 'fas fa-receipt', url: '/fees/summary/' },
            { label: 'Fee Reports', icon: 'fas fa-chart-line', url: '/fees/reports/' },
        ]},
        { group: 'Human Resources', items: [
            { label: 'HOD Allocation', icon: 'fas fa-user-tie', url: '/departments/' },
            { label: 'My Leaves', icon: 'fas fa-calendar-minus', url: '/my-leaves/' },
        ]},
        { group: 'Communication', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
        { group: 'Reports', items: [
            { label: 'Reports', icon: 'fas fa-chart-bar', url: '/reports/' },
        ]},
    ],
    hod: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Academic', items: [
            { label: 'Programs', icon: 'fas fa-book', url: '/programs/' },
            { label: 'Faculty Allocation', icon: 'fas fa-user-check', url: '/faculty-allocations/' },
            { label: 'Subjects', icon: 'fas fa-book-open', url: '/subjects/' },
            { label: 'Course Subjects', icon: 'fas fa-link', url: '/course-subjects/' },
        ]},
        { group: 'Students', items: [
            { label: 'Students', icon: 'fas fa-user-graduate', url: '/students/' },
            // { label: 'Language Approvals', icon: 'fas fa-language', url: '/enrollment/elective-selections/' },
        ]},
        { group: 'Timetable', items: [
            { label: 'Timetable', icon: 'fas fa-clock', url: '/timetable/' },
            { label: 'Time Slots', icon: 'fas fa-hourglass-half', url: '/timetable/time-slots/' },
            { label: 'Classrooms', icon: 'fas fa-door-open', url: '/timetable/classrooms/' },
            { label: 'Laboratories', icon: 'fas fa-flask', url: '/timetable/laboratories/' },
        ]},
        { group: 'Attendance', items: [
            { label: 'Daily Attendance Summary', icon: 'fas fa-calendar-day', url: '/attendance/daily-summary/' },
            { label: 'Attendance Summary', icon: 'fas fa-chart-bar', url: '/attendance/summary/' },
            { label: 'Faculty Attendance Summary', icon: 'fas fa-chalkboard-teacher', url: '/attendance/faculty/summary/' },
            { label: 'Defaulters', icon: 'fas fa-exclamation-triangle', url: '/attendance/defaulters/' },
        ]},
        { group: 'Assignments', items: [
            { label: 'Assignments', icon: 'fas fa-tasks', url: '/assignments/' },
        ]},
        { group: 'Examinations', items: [
            { label: 'Exam Schedule', icon: 'fas fa-calendar-check', url: '/exams/' },
            { label: 'Marks Verification', icon: 'fas fa-clipboard-check', url: '/exams/marks-verification/' },
            // { label: 'Hall Tickets', icon: 'fas fa-ticket-alt', url: '/exams/hall-tickets/' },
            // { label: 'Seating', icon: 'fas fa-chair', url: '/exams/seating/' },
        ]},
        { group: 'Results', items: [
            { label: 'Grade Cards', icon: 'fas fa-certificate', url: '/results/' },
            { label: 'Result Analysis', icon: 'fas fa-chart-pie', url: '/results/analysis/' },
            { label: 'Promotions', icon: 'fas fa-level-up-alt', url: '/results/promotions/' },
        ]},
        { group: 'HR & Approvals', items: [
            { label: 'My Leaves', icon: 'fas fa-calendar-minus', url: '/my-leaves/' },
        ]},
        { group: 'Communication', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
    ],
    faculty: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Academic', items: [
            { label: 'Timetable', icon: 'fas fa-clock', url: '/timetable/view/' },
            { label: 'My Subjects', icon: 'fas fa-book', url: '/faculty-allocations/' },
            { label: 'Study Materials', icon: 'fas fa-file-upload', url: '/study-materials/' },
        ]},
        { group: 'Attendance', items: [
            { label: 'My Daily Attendance', icon: 'fas fa-user-clock', url: '/attendance/faculty/daily/' },
            { label: 'Mark Attendance', icon: 'fas fa-clipboard-check', url: '/attendance/' },
            { label: 'Daily Attendance Summary', icon: 'fas fa-calendar-day', url: '/attendance/daily-summary/' },
            { label: 'Attendance Summary', icon: 'fas fa-chart-bar', url: '/attendance/summary/' },
            { label: 'My Attendance Summary', icon: 'fas fa-chalkboard-teacher', url: '/attendance/faculty/summary/' },
        ]},
        { group: 'Assignments', items: [
            { label: 'Assignments', icon: 'fas fa-tasks', url: '/assignments/' },
            { label: 'Create Assignment', icon: 'fas fa-plus', url: '/assignments/create/' },
        ]},
        { group: 'Examinations', items: [
            { label: 'Exam Schedule', icon: 'fas fa-calendar-check', url: '/exams/' },
            { label: 'Edit Marks', icon: 'fas fa-pen-to-square', url: '/exams/edit-marks/' },
            { label: 'View Marks', icon: 'fas fa-table-list', url: '/exams/view-marks/' },
        ]},
        { group: 'HR', items: [
            { label: 'My Leaves', icon: 'fas fa-calendar-minus', url: '/my-leaves/' },
            { label: 'Student Leave Approvals', icon: 'fas fa-user-check', url: '/leaves/' },
            { label: 'My Payslips', icon: 'fas fa-file-pdf', url: '/hr/payslips/' },
        ]},
        { group: 'Other', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
    ],
    alumni: [
        { group: 'Main', items: [
            { label: 'Alumni Home', icon: 'fas fa-home', url: '/alumni/home/' },
        ]},
        { group: 'Alumni Community', items: [
            { label: 'Alumni Directory', icon: 'fas fa-address-book', url: '/alumni/directory/' },
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/alumni/events/' },
            { label: 'Jobs', icon: 'fas fa-briefcase', url: '/alumni/jobs/' },
            { label: 'Announcements', icon: 'fas fa-bullhorn', url: '/alumni/announcements/' },
        ]},
        { group: 'Other', items: [
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
    ],
    student: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Academic', items: [
            { label: 'My Timetable', icon: 'fas fa-clock', url: '/timetable/view/' },
            { label: 'My Subjects', icon: 'fas fa-book', url: '/my-subjects/' },
            { label: 'My Attendance', icon: 'fas fa-clipboard-check', url: '/attendance/summary/' },
            { label: 'Daily Attendance Summary', icon: 'fas fa-calendar-day', url: '/attendance/daily-summary/' },
            { label: 'Assignments', icon: 'fas fa-tasks', url: '/assignments/' },
            { label: 'Study Materials', icon: 'fas fa-file-download', url: '/study-materials/view/' },
            { label: 'My Documents', icon: 'fas fa-file-alt', url: '/documents/' },
        ]},
        { group: 'Examinations', items: [
              { label: 'Exam Schedule', icon: 'fas fa-calendar-check', url: '/exams/' },
              { label: 'My Marks', icon: 'fas fa-percent', url: '/my-marks/' },
              { label: 'My Results', icon: 'fas fa-certificate', url: '/results/' },
            //   { label: 'Hall Tickets', icon: 'fas fa-ticket-alt', url: '/exams/hall-tickets/' },
          ]},
        { group: 'Finance', items: [
            { label: 'Fee Status', icon: 'fas fa-receipt', url: '/fees/summary/' },
        ]},
        { group: 'HR', items: [
            { label: 'Apply Leave', icon: 'fas fa-calendar-minus', url: '/leaves/' },
        ]},
        { group: 'Other', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
    ],
    admin_staff: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Academic Setup', items: [
            { label: 'Academic Years', icon: 'fas fa-calendar', url: '/academic-years/' },
            { label: 'Departments', icon: 'fas fa-building', url: '/departments/' },
            { label: 'Programs', icon: 'fas fa-book', url: '/programs/' },
            { label: 'Years', icon: 'fas fa-layer-group', url: '/semesters/' },
            { label: 'Sections', icon: 'fas fa-users', url: '/sections/' },
            { label: 'Subjects', icon: 'fas fa-book-open', url: '/subjects/' },
        ]},
        { group: 'Admissions', items: [
            { label: 'Admission Applications', icon: 'fas fa-user-graduate', url: '/admissions/applications/' },
            { label: 'Admission Cycles', icon: 'fas fa-calendar-alt', url: '/admissions/cycles/' },
            { label: 'Admission Statistics', icon: 'fas fa-chart-bar', url: '/admissions/statistics/' },
            { label: 'Application Form', icon: 'fas fa-clipboard-check', url: '/apply-now/{institution}/' },
            { label: 'Application Form QR', icon: 'fas fa-qrcode', url: '/admissions/application-qr/' },
            { label: 'Enrollment Status', icon: 'fas fa-clipboard-list', url: '/enrollment/status/' },
        ]},
        { group: 'Student Management', items: [
            { label: 'Students', icon: 'fas fa-user-graduate', url: '/students/' },
            { label: 'Create Student', icon: 'fas fa-user-plus', url: '/students/create/' },
            { label: 'Documents', icon: 'fas fa-file-alt', url: '/documents/' },
            { label: 'Promotions', icon: 'fas fa-arrow-up', url: '/promotions/' },
            // { label: 'Language Approvals', icon: 'fas fa-language', url: '/enrollment/elective-selections/' },
        ]},
        { group: 'Timetable', items: [
            { label: 'Timetable', icon: 'fas fa-clock', url: '/timetable/' },
            { label: 'Time Slots', icon: 'fas fa-hourglass-half', url: '/timetable/time-slots/' },
            { label: 'Classrooms', icon: 'fas fa-door-open', url: '/timetable/classrooms/' },
            { label: 'Laboratories', icon: 'fas fa-flask', url: '/timetable/laboratories/' },
        ]},
        { group: 'Examinations', items: [
            { label: 'Exam Schedule', icon: 'fas fa-calendar-check', url: '/exams/' },
            { label: 'Marks Verification', icon: 'fas fa-clipboard-check', url: '/exams/marks-verification/' },
        ]},
        { group: 'Communication', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
        { group: 'HR', items: [
            { label: 'Designations', icon: 'fas fa-user-tag', url: '/hr/designations/' },
            { label: 'My Leaves', icon: 'fas fa-calendar-minus', url: '/my-leaves/' },
        ]},
    ],
    accountant: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Fee Management', items: [
            { label: 'Fee Structure', icon: 'fas fa-money-bill-wave', url: '/fees/structure/' },
            { label: 'Fee Assignment', icon: 'fas fa-file-invoice-dollar', url: '/fees/assign/' },
            { label: 'Fee Collection', icon: 'fas fa-cash-register', url: '/fees/collect/' },
            { label: 'Fee Summary', icon: 'fas fa-receipt', url: '/fees/summary/' },
            // { label: 'Refunds', icon: 'fas fa-undo-alt', url: '/fees/refunds/' },
            { label: 'Fee Reports', icon: 'fas fa-chart-line', url: '/fees/reports/' },
        ]},
        { group: 'Communication', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
        { group: 'HR', items: [
            { label: 'My Leaves', icon: 'fas fa-calendar-minus', url: '/my-leaves/' },
        ]},
    ],
    hr_manager: [
        { group: 'Main', items: [
            { label: 'Dashboard', icon: 'fas fa-tachometer-alt', url: '/dashboard/' },
        ]},
        { group: 'Human Resources', items: [
            { label: 'My Leaves', icon: 'fas fa-calendar-minus', url: '/my-leaves/' },
            { label: 'Leave Types', icon: 'fas fa-tags', url: '/hr/leave-types/' },
            { label: 'Designations', icon: 'fas fa-user-tag', url: '/hr/designations/' },
            { label: 'Employees', icon: 'fas fa-id-badge', url: '/hr/employees/' },
            { label: 'Recruitments', icon: 'fas fa-briefcase', url: '/hr/recruitments/' },
            { label: 'Employee Documents', icon: 'fas fa-folder-open', url: '/hr/documents/' },
        ]},
        { group: 'Payroll', items: [
            { label: 'Salary Structure', icon: 'fas fa-file-invoice-dollar', url: '/hr/salary-structure/' },
            { label: 'Payroll', icon: 'fas fa-wallet', url: '/hr/payroll/' },
            { label: 'Payslips', icon: 'fas fa-file-pdf', url: '/hr/payslips/' },
        ]},
        { group: 'Reports', items: [
            { label: 'HR Reports', icon: 'fas fa-chart-bar', url: '/hr/reports/' },
        ]},
        { group: 'Communication', items: [
            { label: 'Events', icon: 'fas fa-calendar-day', url: '/events/' },
            { label: 'Notifications', icon: 'fas fa-bell', url: '/notifications/', badge: 'unread_count' },
        ]},
    ],
};

const Sidebar = {
    init(roleName = null) {
        // Use provided role or get from Auth
        const role = roleName || Auth.getRole() || 'student';
        const menuConfig = MENU_CONFIG[role] || MENU_CONFIG['student'];
        this.renderMenu(menuConfig);
        this.highlightActive();
        this.setupCollapsibleGroups();

        // Student menu (incl. unknown-role fallback) uses the top navbar layout
        if (menuConfig === MENU_CONFIG['student']) {
            document.body.classList.add('topnav-layout');
            this.renderNavbar(menuConfig);
        }
    },

    renderNavbar(menuConfig) {
        const nav = document.getElementById('appNavbarNav');
        if (!nav) return;

        const institutionShortName = (Api.getUser() && Api.getUser().institution_name) || '';

        const resolveUrl = (item) => item.url.includes('{institution}')
            ? (institutionShortName
                ? item.url.replace('{institution}', encodeURIComponent(institutionShortName))
                : '/apply-now/')
            : item.url;

        let html = '';
        menuConfig.forEach(group => {
            if (group.group === 'Main') {
                // Top-level direct links (e.g. Dashboard)
                group.items.forEach(item => {
                    const badgeHtml = item.badge ? `<span class="menu-badge" id="${item.badge}-badge"></span>` : '';
                    html += `
                        <a href="${resolveUrl(item)}" class="nav-link">
                            <i class="${item.icon}"></i>
                            <span>${item.label}</span>
                            ${badgeHtml}
                        </a>
                    `;
                });
            } else {
                // Grouped dropdown
                const itemsHtml = group.items.map(item => {
                    const badgeHtml = item.badge ? `<span class="menu-badge" id="${item.badge}-badge"></span>` : '';
                    return `
                        <a href="${resolveUrl(item)}" class="menu-item">
                            <i class="${item.icon}"></i>
                            <span>${item.label}</span>
                            ${badgeHtml}
                        </a>
                    `;
                }).join('');
                html += `
                    <div class="nav-dropdown">
                        <button type="button" class="nav-drop-btn">
                            <i class="${group.items[0]?.icon || 'fas fa-folder'}"></i>
                            <span>${group.group}</span>
                            <i class="fas fa-chevron-down drop-arrow"></i>
                        </button>
                        <div class="nav-drop-menu">
                            ${itemsHtml}
                        </div>
                    </div>
                `;
            }
        });

        nav.innerHTML = html;
        this.setupNavbarDropdowns(nav);
    },

    setupNavbarDropdowns(nav) {
        const dropdowns = nav.querySelectorAll('.nav-dropdown');
        dropdowns.forEach(dropdown => {
            const btn = dropdown.querySelector('.nav-drop-btn');
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                const isOpen = dropdown.classList.contains('open');
                dropdowns.forEach(d => d.classList.remove('open'));
                if (!isOpen) dropdown.classList.add('open');
            });
        });
        document.addEventListener('click', function () {
            dropdowns.forEach(d => d.classList.remove('open'));
        });
    },

    renderMenu(menuConfig) {
        const nav = document.getElementById('sidebarNav');
        if (!nav) return;

        console.log('[Sidebar] Rendering menu for role:', Auth.getRole());
        console.log('[Sidebar] Menu config:', menuConfig);

        let html = '';
        menuConfig.forEach(group => {
            const groupClass = `menu-group-${group.group.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`;
            html += `
                <div class="menu-group ${groupClass}">
                    <div class="menu-group-header" onclick="Sidebar.toggleGroup(this)">
                        <span>${group.group}</span>
                        <i class="fas fa-chevron-down group-arrow"></i>
                    </div>
                    <div class="menu-group-items">
            `;
            group.items.forEach(item => {
                const badgeHtml = item.badge ? `<span class="menu-badge" id="${item.badge}-badge"></span>` : '';
                const institutionShortName = (Api.getUser() && Api.getUser().institution_name) || '';
                const resolvedUrl = item.url.includes('{institution}')
                    ? (institutionShortName
                        ? item.url.replace('{institution}', encodeURIComponent(institutionShortName))
                        : '/apply-now/')
                    : item.url;
                html += `
                    <a href="${resolvedUrl}" class="menu-item">
                        <i class="${item.icon}"></i>
                        <span>${item.label}</span>
                        ${badgeHtml}
                    </a>
                `;
                console.log('[Sidebar] Adding menu item:', item.label, '->', resolvedUrl);
            });
            html += `
                    </div>
                </div>
            `;
        });

        nav.innerHTML = html;
        console.log('[Sidebar] Menu rendered successfully');
    },

    highlightActive() {
        const currentPath = window.location.pathname;
        const menuItems = document.querySelectorAll('.menu-item, .nav-link');

        // Remove all active classes first
        menuItems.forEach(item => {
            item.classList.remove('active');
        });
        document.querySelectorAll('.nav-drop-btn').forEach(btn => btn.classList.remove('active'));

        // Find the best matching item
        let bestMatch = null;
        let bestMatchLength = 0;

        menuItems.forEach(item => {
            const href = item.getAttribute('href');
            if (href === currentPath) {
                // Exact match - this is the best
                bestMatch = item;
                bestMatchLength = href.length;
            } else if (href !== '/' && currentPath.startsWith(href) && href.length > bestMatchLength) {
                // Prefix match - use the longest match
                bestMatch = item;
                bestMatchLength = href.length;
            }
        });

        // Apply active class to the best match
        if (bestMatch) {
            bestMatch.classList.add('active');
            const drop = bestMatch.closest('.nav-dropdown');
            if (drop) {
                const dropBtn = drop.querySelector('.nav-drop-btn');
                if (dropBtn) dropBtn.classList.add('active');
            } else {
                // Expand sidebar parent group (non-student roles)
                const group = bestMatch.closest('.menu-group');
                if (group) group.classList.add('expanded');
            }
        }
    },


    setupCollapsibleGroups() {
        const groups = document.querySelectorAll('.menu-group');
        groups.forEach(group => {
            const itemsContainer = group.querySelector('.menu-group-items');
            const hasActiveItem = itemsContainer.querySelector('.menu-item.active');

            if (hasActiveItem) {
                group.classList.add('expanded');
            } else {
                group.classList.remove('expanded');
            }
        });
    },

    toggleGroup(header) {
        const group = header.parentElement;
        const items = group.querySelector('.menu-group-items');
        const arrow = header.querySelector('.group-arrow');

        group.classList.toggle('expanded');

        if (group.classList.contains('expanded')) {
            items.style.display = 'block';
            arrow.classList.remove('fa-chevron-down');
            arrow.classList.add('fa-chevron-up');
        } else {
            items.style.display = 'none';
            arrow.classList.remove('fa-chevron-up');
            arrow.classList.add('fa-chevron-down');
        }
    },

    updateBadge(badgeId, count) {
        const badges = document.querySelectorAll('[id="' + badgeId + '-badge"]');
        badges.forEach(badge => {
            if (count > 0) {
                badge.textContent = count > 99 ? '99+' : count;
                badge.style.display = 'inline-block';
            } else {
                badge.style.display = 'none';
            }
        });
    }
};
