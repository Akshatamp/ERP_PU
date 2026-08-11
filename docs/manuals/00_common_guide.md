# Haegl CampusOS — Common Guide for All Users

> **Product:** Haegl CampusOS — The Operating System for Modern Education
> **Institution (demo data):** Impulse College (short name **IMPULSE**) — PUC College of Science & Commerce
> **Production URL:** https://campusos.haegl.in/
> **Active Academic Year:** 2026–2027

This guide is common to every role. Role-specific manuals are listed at the end of this document.

---

## 1. What is Haegl CampusOS?

Haegl CampusOS is a cloud-based college / PU-college management system. A single login gives every user a
role-specific dashboard and menu, so each person sees only the screens relevant to their job.

The system is organised into the following functional areas:

| Module | What it covers |
|---|---|
| Admissions | Online application form, admission cycles, application review, statistics |
| Academic Setup | Academic years, departments, programs, years, sections, subject master, course subjects, faculty allocation |
| Student Management | Student records, documents, promotions |
| Timetable | Classrooms, laboratories, time slots, timetable grid |
| Attendance | Daily marking, summaries, defaulters, faculty attendance |
| Assignments | Create, publish, submit and evaluate assignments |
| Examinations | Exam types, exam schedule, hall tickets, seating, marks entry & verification |
| Results | Grade cards, result analysis, promotions |
| Finance | Fee structure, fee assignment, fee collection, fee summary, refunds, fee reports |
| Human Resources | Leave types, designations, employees, recruitments, leave management, salary structure, payroll, payslips |
| Communication | Notifications |
| System | Users, roles, permissions, audit logs, reports |

---

## 2. Roles in the System

Each role has a different menu and level of access:

| Role | Typical user | Access summary |
|---|---|---|
| **Platform Admin** | Super administrator of the platform | All institutions, users, roles, permissions, audit logs |
| **Super Admin** | College administrator | Full access to the college: admissions, academic setup, students, attendance, exams, results, finance, HR, users, roles, permissions, audit logs |
| **Principal** | College principal | Academic oversight, students, attendance, marks verification, results, fee summaries, reports |
| **HOD** | Head of Department | Department students, faculty allocation, marks verification, results, promotions, attendance |
| **Faculty** | Teaching staff | Timetable, mark attendance, assignments, exam schedule, my leaves, student leave approvals, payslips |
| **Student** | Enrolled student | My timetable, my attendance, assignments, results, hall tickets, fee status, apply leave, documents |
| **Admin Staff** | Office / administrative staff | Academic setup, admissions, students (create/edit), timetable, sections |
| **Accountant** | Finance / accounts staff | Fee structure, fee assignment, fee collection, fee summary, refunds, fee reports |
| **HR Manager** | HR / payroll staff | Employees, leave types, leave management, recruitments, salary structure, payroll, payslips, HR reports |

> A role's menu is drawn automatically from the logged-in user's role. You will never see menu items
> that belong to other roles.

---

## 3. Logging In

### Step-by-step

1. Open the browser and go to **https://campusos.haegl.in/** (the landing page).
2. Go to **/login/** (the login screen appears when you try to open any protected page while logged out).
3. Enter your **email address** and **password**.
4. Click **Login**.
5. You are redirected to your **Dashboard** at **/dashboard/**.

### Demo accounts (password for all: `Password@123`)

| Role | Email address |
|---|---|
| Super Admin | `admin@impulse.edu` |
| Principal | `principal1@gmail.com` |
| HOD | `hod@gmail.com` |
| Faculty | `preeti1@gmail.com` |
| Faculty | `facultyscience@gmail.com` |
| Admin Staff | `adminstaff1@gmail.com` |
| Accountant | `accountant@impulseerp.com` |
| HR Manager | `hr@gmail.com` |
| Students | `stu01@impulse.edu` … `stu36@impulse.edu` |

> Use the `Password@123` password for all of the above demo accounts.

---

## 4. The Application Screen (after login)

Once logged in, every page follows the same layout:

![Application layout](images/common/landing.png)

### 4.1 Sidebar (left)

- The **sidebar** lists the menu groups and items for your role.
- Menu groups (e.g. "Academic Setup", "Finance", "Human Resources") are **collapsible** — click a group
  header to expand / collapse it.
- The menu item for the current page is highlighted automatically and its group is expanded.
- On a phone / narrow window the sidebar is hidden; use the **hamburger** button (☰) in the header to open it.

### 4.2 Header bar (top)

- **Hamburger button (☰):** toggles the sidebar on small screens.
- **Breadcrumb:** shows where you are (e.g. "Dashboard").
- **Notification bell:** shows your unread notifications with a red badge count. Click to open **/notifications/**.
- **User menu (right):** shows your name and role. Click it to open:
  - **Profile** → opens **/profile/** (also has the Change Password tab at `/profile/#password-tab`)
  - **Change Password** → same profile page, password tab
  - **Logout** → logs you out and returns to the landing page

### 4.3 Content area (middle)

- The main content of the current page.
- **Print** button (top-right on most pages) prints / exports the page content.
- **Filters** at the top of list pages let you narrow down the records shown.

---

## 5. Navigation Conventions Used in These Manuals

Throughout the manuals, navigation is written like this:

> **Sidebar → Finance → Fee Summary** (URL: `/fees/summary/`)

- The part before the arrow is the sidebar group, the part after is the menu item.
- The URL in parentheses is the exact page address.

---

## 6. Common Actions on List Pages

Almost every list page in CampusOS works the same way:

- **Search** — type into the search box to filter the visible rows.
- **Filters** — use the dropdowns at the top (status, department, year, etc.) and press the filter / load button.
- **Print** — exports the current view (PDF/print friendly).
- **Actions column** — each row ends with buttons such as **View**, **Edit**, **Delete**, **Process**, etc.

---

## 7. Demo Data Available

The demo database contains realistic sample data for Impulse College (IMPULSE):

- **36 students** across sections (IDs such as `PCM270001` … `PCM270036`)
- **8 employees** (IDs `EMP20260001` … `EMP20260008`)
- **40 attendance sessions** with records
- Exam types (IA1, IA2, TERM, PREP, ENDSEM1), exam schedules, hall tickets, marks entries, results and grade cards
- **Fee payments** with receipts (`REC-2026…`), scholarship and a requested refund
- Leave types (CL, SL, EL), leave balances and leave applications
- Salary components, salary structures, **July 2026 (Paid)** and **August 2026 (Draft)** payrolls, and payslips (`PAY-202607-…`)
- Assignments with submissions and notifications

---

## 8. Manuals by Role

| Manual | File |
|---|---|
| Public Applicant (admission form) | `01_public_applicant.md` |
| Super Admin | `02_super_admin.md` |
| Principal | `03_principal.md` |
| HOD | `04_hod.md` |
| Faculty | `05_faculty.md` |
| Student | `06_student.md` |
| Admin Staff | `07_admin_staff.md` |
| Accountant | `08_accountant.md` |
| HR Manager | `09_hr_manager.md` |
