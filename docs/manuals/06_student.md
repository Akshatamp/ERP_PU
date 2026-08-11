# Student User Manual

> **Role:** Student — enrolled student
> **Demo login:** `stu01@impulse.edu` (… `stu36@impulse.edu`) / `Password@123`
> **Example student:** Aarav Sharma, Roll No `PCM270001`, Year 1, Section SECTION A
> **URL:** https://campusos.haegl.in/

Students view their timetable, attendance, assignments, results, hall tickets, fee status, documents,
and apply for leave.

---

## 1. Login

Open **https://campusos.haegl.in/** → **/login/** → enter `stu01@impulse.edu` and `Password@123`,
then click **Login**.

---

## 2. Dashboard

![Student dashboard](images/student/dashboard.png)

- **OVERALL ATTENDANCE** — 100.0%
- **CURRENT YEAR** — 1
- **FEE DUE** — ₹90,000.00
- **PENDING ASSIGNMENTS** / **PENDING LEAVES** — 0
- Panels: **Subject-wise Attendance**, **Fee Status**, **Upcoming Exams**, **Assignment Deadlines**,
  **Recent Leave Applications**
- **Apply Leave** shortcut button

---

## 3. Full Menu Reference

| Sidebar group | Menu item | URL |
|---|---|---|
| Main | Dashboard | `/dashboard/` |
| Academic | My Timetable | `/timetable/view/` |
| Academic | My Attendance | `/attendance/summary/` |
| Academic | Daily Attendance Summary | `/attendance/daily-summary/` |
| Academic | Assignments | `/assignments/` |
| Academic | Study Materials | `/study-materials/view/` |
| Academic | My Documents | `/documents/` |
| Examinations | Exam Schedule | `/exams/` |
| Examinations | My Results | `/results/` |
| Examinations | Hall Tickets | `/exams/hall-tickets/` |
| Finance | Fee Status | `/fees/summary/` |
| HR | Apply Leave | `/leaves/` |
| Other | Notifications | `/notifications/` |

---

## 4. My Timetable

> **Sidebar → Academic → My Timetable** (URL: `/timetable/view/`)

![My timetable](images/student/my_timetable.png)

- View by **Section** or **Faculty**.
- Select Academic Year → Program → Year → Section, click **Fetch Timetable**.
- The grid shows your classes across the week (Lecture / Lab / Draft legend).

---

## 5. My Attendance

> **Sidebar → Academic → My Attendance** (URL: `/attendance/summary/`)

![My attendance](images/student/my_attendance.png)

- **Overall Attendance** percentage (e.g. 100.0%).
- Subject-wise table: Subject Code, Name, Total Classes, Present, Absent, Leave, Percentage, **Status**
  (e.g. `PHYSICS · 18 classes · 18 present · 100.0% · Safe`).

> **Daily Attendance Summary** (`/attendance/daily-summary/`) shows the day-wise attendance log.

---

## 6. Assignments

> **Sidebar → Academic → Assignments** (URL: `/assignments/`)

![Assignments](images/student/assignments.png)

- Lists assignments with Title, Subject, Type, Due Date, Status and Marks.
- Status examples: **Evaluated** (15.00/20), **Not Submitted**, **Not Submitted (Late)**.
- **View** opens the assignment; **Submit** lets you upload your answer and submit.

---

## 7. My Results

> **Sidebar → Examinations → My Results** (URL: `/results/`)

![My results](images/student/my_results.png)

- Shows **Current Percentage** and **Overall Grade**.
- The **Statement of Grades** includes your details (Name, Roll No, Student ID, Program, Year,
  Academic Year) and the subject table with Max Marks, Internal, External, Total, **Grade** and **Result**
  per subject, plus overall percentage and **RESULT: PASS**.
- **Print Grade Card** exports a printable copy.

---

## 8. Hall Tickets

> **Sidebar → Examinations → Hall Tickets** (URL: `/exams/hall-tickets/`)

![Hall tickets](images/student/hall_tickets.png)

- Displays your hall ticket (e.g. `HT-2026-8-PCM270001`).
- Shows Student Name, Roll Number, Exam Type (e.g. Term Examination), Subject, Date, Time,
  Hall Ticket Number, **Seat Number** (e.g. 101), **Room/Hall** (e.g. 202), Section, and a signature line.

---

## 9. Fee Status

> **Sidebar → Finance → Fee Status** (URL: `/fees/summary/`)

![Fee status](images/student/fee_status.png)

- **TOTAL ASSIGNED (THIS YEAR)**, **TOTAL PAID**, **TOTAL DUE (PREV YEAR PENDING)**,
  **TOTAL BALANCE DUE**, **TOTAL REFUNDED**.
- **Carried Forward Fee Breakdown** (previous-year pending, current-year assigned, balance).
- **Year-wise Details** and the **Fee Components** list (Tuition Fee1, Laboratory Fee, Sports & Cultural,
  Caution Deposit, Admission Fee) with due dates, totals and paid amounts.

---

## 10. Apply Leave

> **Sidebar → HR → Apply Leave** (URL: `/leaves/`)

![Apply leave](images/student/apply_leave.png)

- Summary cards: Total Leaves, Approved, Pending, **Balance** (e.g. 20).
- **Apply Leave** form: Leave Type (Sick Leave, Personal Leave, Emergency Leave, Medical Leave, Other),
  From Date, To Date, Reason, optional **Supporting Document** (PDF/JPG/PNG, max 5MB), Contact Number,
  Address During Leave → **Submit Leave Application**.
- **Leave History** shows past applications with status.

---

## 11. Study Materials & Documents

| Page | URL | Purpose |
|---|---|---|
| Study Materials | `/study-materials/view/` | Download notes/materials shared by faculty |
| My Documents | `/documents/` | Your uploaded documents |
| Exam Schedule | `/exams/` | Upcoming exam dates |
| Notifications | `/notifications/` | Messages from the college |

---

## 12. Common Tasks — Quick Steps

**Check your attendance**
1. **Academic → My Attendance** (`/attendance/summary/`).

**Submit an assignment**
1. **Academic → Assignments** (`/assignments/`).
2. Click **Submit** on the assignment → upload file → submit.

**View your grade card**
1. **Examinations → My Results** (`/results/`) → **Print Grade Card** to print.

**Download your hall ticket**
1. **Examinations → Hall Tickets** (`/exams/hall-tickets/`) → print / save.

**Apply for leave**
1. **HR → Apply Leave** (`/leaves/`).
2. Choose type, dates, reason → **Submit Leave Application**.
