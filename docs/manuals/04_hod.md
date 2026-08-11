# HOD (Head of Department) User Manual

> **Role:** HOD — department-level academic administration
> **Demo login:** `hod@gmail.com` / `Password@123`
> **URL:** https://campusos.haegl.in/

The HOD manages the department: faculty allocation, marks verification, results and promotions,
attendance, and department students.

---

## 1. Login

Open **https://campusos.haegl.in/** → **/login/** → enter `hod@gmail.com` and `Password@123`,
then click **Login**.

---

## 2. Dashboard

![HOD dashboard](images/hod/dashboard.png)

The HOD dashboard focuses on the department:

- **DEPARTMENT STUDENTS** — 36 · **DEPARTMENT FACULTY** — 3
- **SECTIONS** — 8 (SCI) · **SUBJECTS** — 17 (SCI)
- **AVG ATTENDANCE** — 90.1% · **AVERAGE PERCENTAGE** — 0.00 · **DEFAULTERS** — 0
- **Faculty Workload (Hours/Week)** chart
- **Attendance Overview** chart
- **Pending Tasks**: Pending Attendances (8), Pending Marks Entry (1), Pending Leaves (1)
- **Today's Classes**: subject, time slot, section, room and status (Scheduled)

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Academic | Programs | `/programs/` |
| Academic | Faculty Allocation | `/faculty-allocations/` |
| Academic | Subjects | `/subjects/` |
| Students | Students | `/students/` |
| Timetable | Timetable | `/timetable/` |
| Timetable | Time Slots | `/timetable/time-slots/` |
| Timetable | Classrooms | `/timetable/classrooms/` |
| Timetable | Laboratories | `/timetable/laboratories/` |
| Attendance | Daily Attendance Summary | `/attendance/daily-summary/` |
| Attendance | Attendance Summary | `/attendance/summary/` |
| Attendance | Faculty Attendance Summary | `/attendance/faculty/summary/` |
| Attendance | Defaulters | `/attendance/defaulters/` |
| Assignments | Assignments | `/assignments/` |
| Examinations | Exam Schedule | `/exams/` |
| Examinations | Marks Verification | `/exams/marks-verification/` |
| Examinations | Hall Tickets | `/exams/hall-tickets/` |
| Examinations | Seating | `/exams/seating/` |
| Results | Grade Cards | `/results/` |
| Results | Result Analysis | `/results/analysis/` |
| Results | Promotions | `/results/promotions/` |
| HR & Approvals | My Leaves | `/my-leaves/` |
| Communication | Notifications | `/notifications/` |

---

## 4. Faculty Allocation

> **Sidebar → Academic → Faculty Allocation** (URL: `/faculty-allocations/`)

![Faculty allocations](images/hod/faculty_allocations.png)

- **Add Allocation** assigns a faculty member to a subject–section for an academic year.
- Filters: **Academic Year**, **Faculty**.
- Each row shows **Faculty**, **Program**, **Subject**, **Section**, **Year**, **Academic Year**, **Status**,
  and actions (e.g. Faculty Science → BIOLOGY LAB → Section SECTION B → Year 1 → 2026-2027 → Active).

---

## 5. Marks Verification

> **Sidebar → Examinations → Marks Verification** (URL: `/exams/marks-verification/`)

![Marks verification](images/hod/marks_verification.png)

The HOD verifies internal marks before they reach the principal:

- Pending count shown in the header (e.g. **1 Pending Verification**).
- Filter by **Exam Type**, **Subject**, **Status** (Pending Verification / Verified / Approved / Rejected).
- Each subject card lists the exam, section, date and marks with **Verify / Approve / Reject** actions.

---

## 6. Results & Promotions

### 6.1 Grade Cards

> **Sidebar → Results → Grade Cards** (URL: `/results/`)

![Grade cards](images/hod/grade_cards.png)

Select Academic Year / Department / Program / Year → **Load Students** → view any student's grade card.

### 6.2 Promotions

> **Sidebar → Results → Promotions** (URL: `/results/promotions/`)

![Promotions](images/hod/promotions.png)

Promote students from the current year to the next. Load the eligible list, review the pass/fail summary,
and process promotions for the new academic year.

### 6.3 Result Analysis

> **Sidebar → Results → Result Analysis** (URL: `/results/analysis/`)

Subject-wise and overall performance analysis for the department.

---

## 7. Attendance

> **Sidebar → Attendance → Attendance Summary** (URL: `/attendance/summary/`)

![Attendance summary](images/hod/attendance_summary.png)

View attendance percentages by subject with a **Month View** toggle; each student row has a **View** action
for details. Also available: **Daily Attendance Summary**, **Faculty Attendance Summary**, **Defaulters**.

---

## 8. My Leaves

> **Sidebar → HR & Approvals → My Leaves** (URL: `/my-leaves/`)

![My leaves](images/hod/my_leaves.png)

- See your **Leave Balance** (Casual / Sick / Earned).
- **Apply Leave**, review **My Leaves** history, and (as HOD) handle pending approvals from your department.

---

## 9. Other Pages

| Page | URL | Purpose |
|---|---|---|
| Programs / Subjects | `/programs/` `/subjects/` | View department programs and subjects |
| Students | `/students/` | Department student list |
| Timetable & time slots | `/timetable/` `/timetable/time-slots/` | Class scheduling |
| Exam Schedule / Hall Tickets / Seating | `/exams/` `/exams/hall-tickets/` `/exams/seating/` | Examination management |
| Assignments | `/assignments/` | Assignment overview |
| Notifications | `/notifications/` | In-app notifications |

---

## 10. Common Tasks — Quick Steps

**Allocate a faculty member**
1. **Academic → Faculty Allocation** (`/faculty-allocations/`).
2. **Add Allocation** → choose Faculty, Program, Subject, Section, Year, Academic Year → Save.

**Verify a subject's marks**
1. **Examinations → Marks Verification** (`/exams/marks-verification/`).
2. Open the pending subject card → **Verify**, then **Approve**.

**Promote students to the next year**
1. **Results → Promotions** (`/results/promotions/`).
2. Load eligible students for the year → review → process promotion.
