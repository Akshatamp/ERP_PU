# Super Admin User Manual

> **Role:** Super Admin — full access to the college's operations
> **Demo login:** `admin@impulse.edu` / `Password@123`
> **URL:** https://campusos.haegl.in/

The Super Admin manages the whole college: admissions, academic setup, students, attendance, exams,
results, fees, HR, and system-level users, roles, permissions and audit logs.

---

## 1. Login

Open **https://campusos.haegl.in/** → go to **/login/** → enter `admin@impulse.edu` and `Password@123`,
then click **Login**. You land on your dashboard at **/dashboard/**.

---

## 2. Dashboard

![Super Admin dashboard](images/super_admin/dashboard.png)

The Super Admin dashboard shows the overall college health at a glance:

- **TOTAL STUDENTS** — 36
- **TOTAL FACULTY** — 3
- **TOTAL REVENUE** — ₹13,30,000.00
- **DEPARTMENTS** — 3 · **PROGRAMS** — 2
- **ADMISSIONS THIS YEAR** — 36
- **ACTIVE ACADEMIC YEAR** — 2026-2027
- **TOTAL SUBJECTS** — 17 · **TOTAL SECTIONS** — 8
- **TODAY'S ATTENDANCE %** and present / absent counts
- **UPCOMING EXAMS** — 6
- **PENDING LEAVE REQUESTS** — 3
- **PENDING FEE COLLECTIONS** — 123
- **TOTAL NOTIFICATIONS** — 5 · **RUNNING RECRUITMENTS** — 1

The page also lists recent activity such as new students and pending items. The **Print** button exports
the dashboard.

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Admissions | Admission Applications | `/admissions/applications/` |
| Admissions | Admission Cycles | `/admissions/cycles/` |
| Admissions | Admission Statistics | `/admissions/statistics/` |
| Enquiry | Walk-in Enquiry | `/enquiry/` |
| Academic Setup | Academic Years | `/academic-years/` |
| Academic Setup | Departments | `/departments/` |
| Academic Setup | Programs | `/programs/` |
| Academic Setup | Years | `/semesters/` |
| Academic Setup | Sections | `/sections/` |
| Academic Setup | Subject Master | `/subjects/` |
| Academic Setup | Course Subjects | `/course-subjects/` |
| Academic Setup | Faculty Allocation | `/faculty-allocations/` |
| Student Management | Students | `/students/` |
| Student Management | Documents | `/documents/` |
| Student Management | Promotions | `/promotions/` |
| Timetable | Timetable | `/timetable/` |
| Timetable | Time Slots | `/timetable/time-slots/` |
| Timetable | Classrooms | `/timetable/classrooms/` |
| Timetable | Laboratories | `/timetable/laboratories/` |
| Attendance | Mark Attendance | `/attendance/` |
| Attendance | Daily Attendance Summary | `/attendance/daily-summary/` |
| Attendance | Attendance Summary | `/attendance/summary/` |
| Attendance | Faculty Attendance Summary | `/attendance/faculty/summary/` |
| Attendance | Defaulters | `/attendance/defaulters/` |
| Assignments | Assignments | `/assignments/` |
| Examinations | Exam Types | `/exams/types/` |
| Examinations | Exam Schedule | `/exams/` |
| Examinations | Hall Tickets | `/exams/hall-tickets/` |
| Examinations | Seating | `/exams/seating/` |
| Results | Grade Cards | `/results/` |
| Results | Result Analysis | `/results/analysis/` |
| Results | Promotions | `/results/promotions/` |
| Finance | Fee Structure | `/fees/structure/` |
| Finance | Fee Assignment | `/fees/assign/` |
| Finance | Fee Collection | `/fees/collect/` |
| Finance | Fee Summary | `/fees/summary/` |
| Finance | Refunds | `/fees/refunds/` |
| Finance | Fee Reports | `/fees/reports/` |
| Human Resources | HOD Allocation | `/departments/` |
| Human Resources | My Leaves | `/my-leaves/` |
| Human Resources | Leave Types | `/hr/leave-types/` |
| Human Resources | Designations | `/hr/designations/` |
| Human Resources | Employees | `/hr/employees/` |
| Human Resources | Recruitments | `/hr/recruitments/` |
| Human Resources | Leave Management | `/hr/leaves/` |
| Human Resources | Salary Structure | `/hr/salary-structure/` |
| Human Resources | Payroll | `/hr/payroll/` |
| Human Resources | Payslips | `/hr/payslips/` |
| Communication | Notifications | `/notifications/` |
| System | User Management | `/users/` |
| System | Roles | `/roles/` |
| System | Permissions | `/permissions/` |
| System | Audit Logs | `/audit-logs/` |
| System | Reports | `/reports/` |

---

## 4. Admissions Management

### 4.1 Admission Applications

> **Sidebar → Admissions → Admission Applications** (URL: `/admissions/applications/`)

![Admission applications](images/super_admin/admission_applications.png)

This page lists every application submitted through the public form (`/apply-now/`).

- Filter by **Cycle** (e.g. "I PUC Science Admissions(PCMB) 2026–2027"), **Status** and **Category**.
- Each row shows: **Application No.** (e.g. `APP-INST2-2027-0005`), **Applicant Name**, **Cycle**,
  **Program Preference**, **Category**, **Status**, **Documents** and **Actions**.
- To move an application forward in the pipeline:
  1. Tick the checkbox of the application(s).
  2. Choose **Change Status To…** (Applied / Shortlisted / Waitlisted / Offered / Accepted / Enrolled / Rejected / Cancelled).
  3. Click **Apply**.

### 4.2 Admission Statistics

> **Sidebar → Admissions → Admission Statistics** (URL: `/admissions/statistics/`)

![Admission statistics](images/super_admin/admission_statistics.png)

Charts and totals showing the admission funnel for the selected cycle.

---

## 5. Academic Setup

### 5.1 Academic Years

> **Sidebar → Academic Setup → Academic Years** (URL: `/academic-years/`)

![Academic years](images/super_admin/academic_years.png)

- Lists years with **Start Date**, **End Date**, **Status** (Active/Upcoming/Completed) and **IS CURRENT** flag.
- Use **Add Academic Year** to create a new year (e.g. 2027–2028).
- The current year is marked **2026-2027 · Active · Yes**.

### 5.2 Departments

> **Sidebar → Academic Setup → Departments** (URL: `/departments/`)

![Departments](images/super_admin/departments.png)

Departments (Arts, Commerce, Science) are listed here. This page is also used for **HOD Allocation** —
assign a Head of Department to each department.

### Other Academic Setup pages

| Page | URL | Purpose |
|---|---|---|
| Programs | `/programs/` | Add/edit programs (e.g. Science PCMB, PCMCS) |
| Years | `/semesters/` | Define course years (Year I, Year II) |
| Sections | `/sections/` | Sections under each program & year (e.g. SECTION A, B) |
| Subject Master | `/subjects/` | Master list of subjects |
| Course Subjects | `/course-subjects/` | Map subjects to programs/years |
| Faculty Allocation | `/faculty-allocations/` | Allocate faculty to subject–section |

---

## 6. Students

> **Sidebar → Student Management → Students** (URL: `/students/`)

![Students list](images/super_admin/students.png)

- Lists all students with **Student ID** (e.g. `PCM270001`), **Name**, **Department**, **Program**,
  **Year**, **Section** and **Status**.
- Filter by Department / Program / Year / Status.
- **Add Student** opens the create form (`/students/create/`).
- **View** opens the student detail page; **Edit** opens the edit form.

Other student pages: **Documents** (`/documents/`), **Promotions** (`/promotions/`).

---

## 7. Finance

### 7.1 Fee Summary

> **Sidebar → Finance → Fee Summary** (URL: `/fees/summary/`)

![Fee summary](images/super_admin/fee_summary.png)

- **Search** for a student by name/ID to see their full fee picture:
  Total assigned, total paid, previous-year pending, balance due, and refunded amounts.
- Includes a year-wise breakdown and the list of **fee components** with due dates, totals and paid amounts.

### 7.2 Fee Reports

> **Sidebar → Finance → Fee Reports** (URL: `/fees/reports/`)

![Fee reports](images/super_admin/fee_reports.png)

Collection and outstanding reports used for management reporting.

Other finance pages: **Fee Structure** (`/fees/structure/`), **Fee Assignment** (`/fees/assign/`),
**Fee Collection** (`/fees/collect/`), **Refunds** (`/fees/refunds/`).

---

## 8. Human Resources

### 8.1 Employees

> **Sidebar → Human Resources → Employees** (URL: `/hr/employees/`)

![Employees](images/super_admin/employees.png)

- Lists all employees (e.g. `EMP20260008` — HR Manager).
- Columns: Photo, Employee ID, Name, Department, Designation, Type, DOJ, Status.
- Filters: Department, Designation, Type (Permanent/Contract/…), Status.
- **Add New Employee** opens the employee creation form.

### 8.2 Leave Management

> **Sidebar → Human Resources → Leave Management** (URL: `/hr/leaves/`)

![Leave management](images/super_admin/leave_management.png)

- **Leave Administration Dashboard**: Pending Leaves (3), Approved Leaves (1), Rejected Leaves (0),
  On Leave Today (0).
- Filter by date range, **Role** and **Status**.
- **Pending Approvals** table lists employees' leave requests with department and leave type.

### 8.3 Leave Types

> **Sidebar → Human Resources → Leave Types** (URL: `/hr/leave-types/`)

![Leave types](images/super_admin/leave_types.png)

Manage the leave policies: **SL** (Sick Leave), **CL** (Casual Leave), **EL** (Earned Leave) with
days, applicability, carry-forward and paid flags.

### 8.4 Payroll

> **Sidebar → Human Resources → Payroll** (URL: `/hr/payroll/`)

![Payroll](images/super_admin/payroll.png)

- Filter by **Month**, **Year**, **Academic Year** and **Department**.
- Buttons: **Generate Payroll**, **Process Selected**, **Pay Selected**.
- Each row shows Employee ID, Name, Designation, Basic Pay, Earnings, Deductions, Net Salary and Status
  (e.g. `₹32,000.00 / ₹48,000.00 / ₹4,340.00 / ₹43,660.00 / Draft`).

Other HR pages: **Designations** (`/hr/designations/`), **Recruitments** (`/hr/recruitments/`),
**Salary Structure** (`/hr/salary-structure/`), **Payslips** (`/hr/payslips/`),
**My Leaves** (`/my-leaves/`).

---

## 9. System Administration

### 9.1 User Management

> **Sidebar → System → User Management** (URL: `/users/`)

![Users](images/super_admin/users.png)

- Lists every user with **Name**, **Email**, **Role**, **Institution**, **Phone**, **Status**.
- Filters: Role, Institution (e.g. IMPULSE), Status.
- Actions: **Edit**, **Deactivate/Activate**, and **Delete Permanently** (super admin only).
- **Delete Permanently** is irreversible: type the user's email to confirm. The user and
  all linked records (including faculty subject allocations, attendance, assignments,
  invigilation duties and timetable entries) are removed in one transaction.
- **Add User** creates a new user account.

### 9.2 Roles

> **Sidebar → System → Roles** (URL: `/roles/`)

![Roles](images/super_admin/roles.png)

Shows the role matrix: **Platform Admin**, **Super Admin**, **Principal**, **Head of Department**,
**Faculty**, **Admin Staff**, **Accountant**, **HR Manager**, **Student**, **Librarian** — with
display name, code, hierarchy level and description.

### 9.3 Permissions

> **Sidebar → System → Permissions** (URL: `/permissions/`)

![Permissions](images/super_admin/permissions.png)

- Choose a **Role**, then edit its **Permission Matrix**.
- Every module (Academic Years, Departments, Programs, Sections, Subjects, Students, Timetable,
  Attendance, Assignments, Examinations, …) has **Create / View / Update / Delete / Approve / Export**
  checkboxes.
- Click **Save Permissions** to apply.

### 9.4 Audit Logs

> **Sidebar → System → Audit Logs** (URL: `/audit-logs/`)

![Audit logs](images/super_admin/audit_logs.png)

- Filter by **Action** (Login, Logout, Create, Update, Delete, Approve, Reject) and **Module**.
- Each entry shows who did what and when (e.g. `User admin@impulse.edu logged in · Auth · 06 Aug 2026 01:03 pm`).

---

## 10. Other System Pages

| Page | URL | Purpose |
|---|---|---|
| Reports | `/reports/` | Cross-module reports |
| Notifications | `/notifications/` | Bell notifications, see and mark as read |
| Profile | `/profile/` | Your profile and Change Password (`/profile/#password-tab`) |

---

## 11. Common Tasks — Quick Steps

**Create a new user**
1. **System → User Management** (`/users/`).
2. Click **Add User**, fill in name/email, choose **Role** and **Institution**, set a password, save.

**Move an admission application to "Enrolled"**
1. **Admissions → Admission Applications** (`/admissions/applications/`).
2. Tick the application row → **Change Status To… → Enrolled** → **Apply**.

**Approve a leave request**
1. **Human Resources → Leave Management** (`/hr/leaves/`).
2. Open the pending request → approve/reject.

**Generate the monthly payroll**
1. **Human Resources → Payroll** (`/hr/payroll/`).
2. Select **Month** and **Year** → **Generate Payroll** → **Process Selected** → **Pay Selected**.
