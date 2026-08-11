# Faculty User Manual

> **Role:** Faculty — teaching staff
> **Demo login:** `preeti1@gmail.com` or `facultyscience@gmail.com` / `Password@123`
> **URL:** https://campusos.haegl.in/

Faculty mark daily attendance, publish and evaluate assignments, see their timetable, apply for leave,
approve student leave, and download their payslips.

---

## 1. Login

Open **https://campusos.haegl.in/** → **/login/** → enter `preeti1@gmail.com` (or `facultyscience@gmail.com`)
and `Password@123`, then click **Login**.

---

## 2. Dashboard

![Faculty dashboard](images/faculty/dashboard.png)

- **TODAY'S ATTENDANCE** — Not Marked (until you mark it)
- **ALLOCATED SUBJECTS** — 5 · **DEPARTMENT** — Science
- **PENDING ATTENDANCE** — 5 · **PENDING ASSIGNMENTS CHECK** — 1 · **PENDING MARKS ENTRY** — 1 · **PENDING LEAVES** — 1
- **Faculty Information** card: Name, Department, Faculty ID
- **Pending Tasks Summary**: Attendance marking, assignment reviews, marks entry, leave approvals

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Academic | Timetable | `/timetable/view/` |
| Academic | My Subjects | `/faculty-allocations/` |
| Academic | Study Materials | `/study-materials/` |
| Attendance | My Daily Attendance | `/attendance/faculty/daily/` |
| Attendance | Mark Attendance | `/attendance/` |
| Attendance | Daily Attendance Summary | `/attendance/daily-summary/` |
| Attendance | Attendance Summary | `/attendance/summary/` |
| Attendance | My Attendance Summary | `/attendance/faculty/summary/` |
| Assignments | Assignments | `/assignments/` |
| Assignments | Create Assignment | `/assignments/create/` |
| Examinations | Exam Schedule | `/exams/` |
| HR | My Leaves | `/my-leaves/` |
| HR | Student Leave Approvals | `/leaves/` |
| HR | My Payslips | `/hr/payslips/` |
| Other | Notifications | `/notifications/` |

---

## 4. Timetable

> **Sidebar → Academic → Timetable** (URL: `/timetable/view/`)

![Timetable](images/faculty/timetable.png)

- View by **Section** or **Faculty**.
- Choose **Academic Year → Program → Year → Section** (or Faculty), then click **Fetch Timetable**.
- The grid shows time slots across Monday–Saturday with the legend (Lecture / Lab / Draft).
- **List View** toggles to a list layout.

---

## 5. Mark Attendance

> **Sidebar → Attendance → Mark Attendance** (URL: `/attendance/`)

![Mark attendance](images/faculty/mark_attendance.png)

1. Select **Academic Year**, **Section** (e.g. `PCMB - Year 1 - Section SECTION A`) and the **Date**.
2. Click **Load Students**.
3. Mark each student **P** (Present), **A** (Absent), **L** (Late), **LV** (Leave) or **ML** (Medical Leave).
4. Save the day's attendance.

Tabs **Summary** and **Month View** let you review what you have recorded.

---

## 6. My Daily Attendance

> **Sidebar → Attendance → My Daily Attendance** (URL: `/attendance/faculty/daily/`)

![My daily attendance](images/faculty/my_daily_attendance.png)

Mark and view your own daily faculty attendance (punch-in style record for faculty).

---

## 7. Assignments

### 7.1 Assignments list

> **Sidebar → Assignments → Assignments** (URL: `/assignments/`)

![Assignments](images/faculty/assignments.png)

- Lists assignments with **Title**, **Subject**, **Type**, **Due Date**, **Status** (e.g. PAST DUE),
  **Marks** and **Actions**.
- **Submissions** opens the student submission list for evaluation.

### 7.2 Create Assignment

> **Sidebar → Assignments → Create Assignment** (URL: `/assignments/create/`)

![Create assignment](images/faculty/create_assignment.png)

Fill in title, subject, section, type (Homework/Project), due date/time, maximum marks, instructions,
then publish.

---

## 8. My Leaves

> **Sidebar → HR → My Leaves** (URL: `/my-leaves/`)

![My leaves](images/faculty/my_leaves.png)

- **Leave Balance**: Casual Leave **10 / 12**, Sick Leave **11 / 12**, Earned Leave **19 / 20** (days remaining).
- **Apply Leave** opens the application form (leave type, from/to date, reason).
- **My Leaves** shows your application history and status.

---

## 9. Student Leave Approvals

> **Sidebar → HR → Student Leave Approvals** (URL: `/leaves/`)

![Student leave approvals](images/faculty/student_leave_approvals.png)

Faculty approve or reject leave applications submitted by students. Open each pending request and choose
**Approve** or **Reject**.

---

## 10. My Payslips

> **Sidebar → HR → My Payslips** (URL: `/hr/payslips/`)

![My payslips](images/faculty/my_payslips.png)

- Filter by **Month** and **Year**, then **Search**.
- Example: `July 2026 · Preeti P · EMP20266970 · Assistant Professor · Basic ₹35,000.00 ·
  Earnings ₹52,500.00 · Deductions ₹4,700.00 · Net ₹47,800.00 · Paid`.
- **View** opens the printable payslip.

---

## 11. Exam Schedule

> **Sidebar → Examinations → Exam Schedule** (URL: `/exams/`)

View the examination timetable to plan tests and invigilation.

---

## 12. Common Tasks — Quick Steps

**Mark today's attendance**
1. **Attendance → Mark Attendance** (`/attendance/`).
2. Select section + date → **Load Students** → mark P/A/L/LV/ML → save.

**Create an assignment**
1. **Assignments → Create Assignment** (`/assignments/create/`).
2. Fill details → publish.

**Evaluate submissions**
1. **Assignments → Assignments** (`/assignments/`).
2. Click **Submissions** on the assignment → grade each student → save.

**Apply for leave**
1. **HR → My Leaves** (`/my-leaves/`) → **Apply Leave** → choose type and dates → submit.
