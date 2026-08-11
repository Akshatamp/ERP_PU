# Principal User Manual

> **Role:** Principal — administrative oversight of the college
> **Demo login:** `principal1@gmail.com` / `Password@123`
> **URL:** https://campusos.haegl.in/

The Principal monitors academics, verifies marks, reviews results, tracks attendance and fees, and
approves leaves.

---

## 1. Login

Open **https://campusos.haegl.in/** → **/login/** → enter `principal1@gmail.com` and `Password@123`,
then click **Login**.

---

## 2. Dashboard

![Principal dashboard](images/principal/dashboard.png)

The Principal dashboard summarises the institution:

- **TOTAL STUDENTS** — 36
- **TOTAL FACULTY** — 12
- **PASS PERCENTAGE** — 83.3%
- **DISTINCTIONS** — 8
- **RECENT APPROVALS** — 8
- Charts: **Students by Department**, **Result Analysis**, **Top Faculty Performance**,
  **Department Approvals**.

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Academic | Academic Years | `/academic-years/` |
| Academic | Departments | `/departments/` |
| Academic | Programs | `/programs/` |
| Student Management | Students | `/students/` |
| Timetable | Timetable | `/timetable/` |
| Timetable | Time Slots | `/timetable/time-slots/` |
| Timetable | Classrooms | `/timetable/classrooms/` |
| Timetable | Laboratories | `/timetable/laboratories/` |
| Attendance | Daily Attendance Summary | `/attendance/daily-summary/` |
| Attendance | Attendance Summary | `/attendance/summary/` |
| Attendance | Faculty Attendance Summary | `/attendance/faculty/summary/` |
| Attendance | Defaulters | `/attendance/defaulters/` |
| Assignments | Assignments | `/assignments/` |
| Examinations | Exam Types | `/exams/types/` |
| Examinations | Exam Schedule | `/exams/` |
| Examinations | Marks Verification | `/exams/marks-verification/` |
| Examinations | Hall Tickets | `/exams/hall-tickets/` |
| Examinations | Seating | `/exams/seating/` |
| Results | Grade Cards | `/results/` |
| Results | Result Analysis | `/results/analysis/` |
| Finance | Fee Summary | `/fees/summary/` |
| Finance | Fee Reports | `/fees/reports/` |
| Human Resources | HOD Allocation | `/departments/` |
| Human Resources | My Leaves | `/my-leaves/` |
| Communication | Notifications | `/notifications/` |
| Reports | Reports | `/reports/` |

---

## 4. Students

> **Sidebar → Student Management → Students** (URL: `/students/`)

![Students](images/principal/students.png)

Read-only oversight of all students: **Student ID**, **Name**, **Department**, **Program**, **Year**,
**Section**, **Status**. Filter by Department / Program / Year / Status. Use **View** to open a student's
full record.

---

## 5. Marks Verification

> **Sidebar → Examinations → Marks Verification** (URL: `/exams/marks-verification/`)

![Marks verification](images/principal/marks_verification.png)

The principal reviews internal marks entered by faculty:

- Header shows pending count (e.g. **2 Pending Verification**).
- Filter by **Exam Type** (Final Exam1, Internal Assessment - 1/2, Term Examination, Preparatory
  Examination), **Subject**, and **Status** (Pending Verification / Verified / Approved / Rejected).
- Each card shows the subject, exam type, section, date and marks, with actions to verify / approve / reject.

---

## 6. Results

### 6.1 Grade Cards

> **Sidebar → Results → Grade Cards** (URL: `/results/`)

![Grade cards](images/principal/grade_cards.png)

- Choose **Academic Year**, **Department**, **Program**, **Year**, then click **Load Students**.
- Select a student to view their grade card / statement of grades.

### 6.2 Result Analysis

> **Sidebar → Results → Result Analysis** (URL: `/results/analysis/`)

![Result analysis](images/principal/result_analysis.png)

Pass percentage, distinctions and subject-wise performance analysis.

---

## 7. Attendance

> **Sidebar → Attendance → Attendance Summary** (URL: `/attendance/summary/`)

![Attendance summary](images/principal/attendance_summary.png)

- View attendance percentages by subject, with a **Month View** toggle.
- Filter by **Academic Year**.
- Lists each student's ID, name, section, program and year with a **View** action for details.

Related pages: **Daily Attendance Summary** (`/attendance/daily-summary/`),
**Faculty Attendance Summary** (`/attendance/faculty/summary/`), **Defaulters** (`/attendance/defaulters/`).

---

## 8. Finance (summary view)

> **Sidebar → Finance → Fee Summary** (URL: `/fees/summary/`)

![Fee summary](images/principal/fee_summary.png)

Search a student to see assigned, paid, pending and refunded amounts.

> **Sidebar → Finance → Fee Reports** (URL: `/fees/reports/`) — collection and outstanding reports.

---

## 9. My Leaves

> **Sidebar → Human Resources → My Leaves** (URL: `/my-leaves/`)

![My leaves](images/principal/my_leaves.png)

Apply for your own leave and view your leave balance (Casual / Sick / Earned) and leave history.

---

## 10. Other Pages

| Page | URL | Purpose |
|---|---|---|
| Academic Years / Departments / Programs | `/academic-years/` `/departments/` `/programs/` | View academic structure |
| Assignments | `/assignments/` | Overview of published assignments |
| Exam Schedule / Hall Tickets / Seating | `/exams/` `/exams/hall-tickets/` `/exams/seating/` | Examination planning |
| Notifications | `/notifications/` | In-app notifications |
| Reports | `/reports/` | Management reports |

---

## 11. Common Tasks — Quick Steps

**Approve final marks for a subject**
1. **Examinations → Marks Verification** (`/exams/marks-verification/`).
2. Filter by subject / status **Pending Verification**.
3. Open the card and **Approve** (or **Reject**) the marks.

**Check a student's grade card**
1. **Results → Grade Cards** (`/results/`).
2. Select Academic Year / Department / Program / Year → **Load Students** → open the student.

**Check defaulters**
1. **Attendance → Defaulters** (`/attendance/defaulters/`).
