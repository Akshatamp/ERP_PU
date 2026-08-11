# Admin Staff User Manual

> **Role:** Admin Staff — office / administrative staff
> **Demo login:** `adminstaff1@gmail.com` / `Password@123`
> **URL:** https://campusos.haegl.in/

Admin staff run the day-to-day office work: academic setup, admission applications and statistics,
student creation, sections, and enrollment status.

---

## 1. Login

Open **https://campusos.haegl.in/** → **/login/** → enter `adminstaff1@gmail.com` and `Password@123`,
then click **Login**.

---

## 2. Dashboard

![Admin staff dashboard](images/admin_staff/dashboard.png)

- **NEW ADMISSIONS (MONTH)** — 35
- **TOTAL STUDENTS** — 36
- **PENDING VERIFICATIONS** — 0
- **TOTAL PROGRAMS** — 2
- Charts: **Enrollment by Program**, **Admissions Trend**, **Academic Setup Status**
  (Academic Years, Departments, Programs, Years, Sections, Subjects)
- **Recent Admissions** panel

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Academic Setup | Academic Years | `/academic-years/` |
| Academic Setup | Departments | `/departments/` |
| Academic Setup | Programs | `/programs/` |
| Academic Setup | Years | `/semesters/` |
| Academic Setup | Sections | `/sections/` |
| Academic Setup | Subjects | `/subjects/` |
| Admissions | Admission Applications | `/admissions/applications/` |
| Admissions | Admission Cycles | `/admissions/cycles/` |
| Admissions | Admission Statistics | `/admissions/statistics/` |
| Admissions | Enrollment Status | `/enrollment/status/` |
| Student Management | Students | `/students/` |
| Student Management | Create Student | `/students/create/` |
| Student Management | Documents | `/documents/` |
| Student Management | Promotions | `/promotions/` |
| Timetable | Timetable | `/timetable/` |
| Timetable | Time Slots | `/timetable/time-slots/` |
| Timetable | Classrooms | `/timetable/classrooms/` |
| Timetable | Laboratories | `/timetable/laboratories/` |
| Communication | Notifications | `/notifications/` |
| HR | Designations | `/hr/designations/` |
| HR | My Leaves | `/my-leaves/` |

---

## 4. Admission Applications

> **Sidebar → Admissions → Admission Applications** (URL: `/admissions/applications/`)

![Admission applications](images/admin_staff/admission_applications.png)

- Filter by **Cycle**, **Status** (Applied / Shortlisted / Waitlisted / Offered / Accepted / Enrolled /
  Rejected / Cancelled) and **Category**.
- Each row: Application No. (e.g. `APP-INST2-2027-0005`), Applicant Name, Cycle, Program Preference,
  Category, Status, Documents, Actions.
- Move applications through the pipeline: tick the row(s) → **Change Status To…** → **Apply**.

---

## 5. Admission Statistics

> **Sidebar → Admissions → Admission Statistics** (URL: `/admissions/statistics/`)

![Admission statistics](images/admin_staff/admission_statistics.png)

Charts summarising applications received, by status and category, for the selected cycle.

---

## 6. Enrollment Status

> **Sidebar → Admissions → Enrollment Status** (URL: `/enrollment/status/`)

![Enrollment status](images/admin_staff/enrollment_status.png)

- **Enrollment by Program**: Program, Total, Admitted, Enrolled, Active
  (e.g. `Physics Chemistry Mathematics Biology · 36 · 0 · 1 · 35`).
- **Enrollment by Year**: Program, Year, Total Students, Active Students.

---

## 7. Students

### 7.1 Student list

> **Sidebar → Student Management → Students** (URL: `/students/`)

![Students list](images/admin_staff/students.png)

- Lists students with **Student ID**, **Name**, **Department**, **Program**, **Year**, **Section**,
  **Status**, and View/Edit actions.
- Filter by Department / Program / Year / Status.

### 7.2 Create Student

> **Sidebar → Student Management → Create Student** (URL: `/students/create/`)

![Create student](images/admin_staff/create_student.png)

New student registration form — personal details, program/year/section, and documents. On save the
system creates the student record and (when linked) their login account.

---

## 8. Academic Setup

| Page | URL | Purpose |
|---|---|---|
| Academic Years | `/academic-years/` | Maintain academic years |
| Departments | `/departments/` | Departments list |
| Programs | `/programs/` | Programs list |
| Years | `/semesters/` | Course years |
| Sections | `/sections/` | Sections per program-year |
| Subjects | `/subjects/` | Subject master |

![Sections](images/admin_staff/sections.png)

---

## 9. Other Pages

| Page | URL | Purpose |
|---|---|---|
| Admission Cycles | `/admissions/cycles/` | Admission cycles (e.g. I PUC Science Admissions 2026–2027) |
| Documents | `/documents/` | Student documents |
| Promotions | `/promotions/` | Year promotions |
| Timetable & infrastructure | `/timetable/` `/timetable/time-slots/` `/timetable/classrooms/` `/timetable/laboratories/` | Class scheduling |
| Designations | `/hr/designations/` | Designation list |
| My Leaves | `/my-leaves/` | Apply for own leave |
| Notifications | `/notifications/` | In-app notifications |

---

## 10. Common Tasks — Quick Steps

**Register a new student**
1. **Student Management → Create Student** (`/students/create/`).
2. Fill the form (department, program, year, section) and save.

**Update an admission application status**
1. **Admissions → Admission Applications** (`/admissions/applications/`).
2. Tick row(s) → **Change Status To…** → **Apply**.

**Check how many students enrolled**
1. **Admissions → Enrollment Status** (`/enrollment/status/`).
