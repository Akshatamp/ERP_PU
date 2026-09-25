# Student Lifecycle Guide — From Application to Graduation

> **Product:** Haegl CampusOS — The Operating System for Modern Education
> **Institution (demo data):** Impulse College (short name **IMPULSE**) — PUC College of Science & Commerce
> **Production URL:** https://campusos.haegl.in/
> **Audience:** Everyone involved in a student's journey — applicants, parents, college staff and students

This guide follows one student through the complete lifecycle in Haegl CampusOS — from filling the
online admission application, through review, enrolment, fees, daily academics, examinations, results
and year-end promotions, up to **graduation**. At every stage it tells you **who does what**, which menu
to open, and what the system does automatically.

Navigation throughout the manuals is written as **Sidebar → Menu Item** with the exact URL in parentheses,
for example **Admissions → Admission Applications** (`/admissions/applications/`).

---

## 1. The Student Lifecycle at a Glance

A student travels through the system in ten stages. The table below maps each stage to the role that
performs it and the page used.

| Stage | What happens | Performed by | Main page |
|---|---|---|---|
| 1. Application | Parents/students fill the public admission form | Applicant (no login) | `/apply-now/` |
| 2. Review & shortlist | Applications are reviewed and shortlisted | Admin Staff / Super Admin | `/admissions/applications/` |
| 3. Enrolment | Offer accepted; student record and login auto-created | Admin Staff / Super Admin | `/admissions/applications/` |
| 4. Fees | Fee structure, assignment and collection | Accountant | `/fees/collect/` |
| 5. Academic setup | Years, programs, sections and faculty prepared | Admin Staff / Super Admin | `/subjects/`, `/faculty-allocations/` |
| 6. Daily academics | Timetable, attendance, assignments, study materials | Faculty + Student | `/attendance/`, `/assignments/` |
| 7. Examinations | Exams, hall tickets, seating, marks entry & verification | Faculty → HOD → Principal | `/exams/` |
| 8. Results | Grade cards published and analysed | Super Admin / HOD / Principal | `/results/` |
| 9. Year promotion | Students move to the next year after fees clear | Super Admin / HOD | `/results/promotions/` |
| 10. Graduation | Final-year students complete the course | Super Admin / HOD | `/results/promotions/` |

### 1.1 Status pipeline

An admission application moves forward through a state machine. Statuses can only move **forward**;
`Rejected` and `Cancelled` are final and can never be changed back:

**Applied → Enrolled**

Terminal (cannot change): **Rejected · Cancelled**

After enrolment the student progresses through the course, one academic year at a time:

**Enrolled → (promoted) Year 1 → Year 2 → … → Passed (Graduated)**

### 1.2 Demo accounts (password `Password@123`)

| Role | Email |
|---|---|
| Super Admin | `admin@impulse.edu` |
| Principal | `principal1@gmail.com` |
| HOD | `hod@gmail.com` |
| Faculty | `preeti1@gmail.com`, `facultyscience@gmail.com` |
| Admin Staff | `adminstaff1@gmail.com` |
| Accountant | `accountant@impulseerp.com` |
| HR Manager | `hr@gmail.com` |
| Students | `stu01@impulse.edu` … `stu36@impulse.edu` |

> A student created from an online application logs in initially with their **email address** and an
> initial password equal to their **date of birth in DDMMYYYY** format (set automatically at enrolment).
> Demo students use `Password@123`.

---

## 2. Stage 1 — Application Filling (Student / Parent)

**Who:** members of the public applying for admission — no login needed.

1. Open the browser and go to **https://campusos.haegl.in/** (the public landing page).
2. Click **Apply Now** (or go directly to **/apply-now/**). The page title is
   *"Apply for Admission - PUC College of Science & Commerce"*.
3. Fill in the form. Fields marked `*` are mandatory:
   - **Student details** — name, date of birth, gender, contact details.
   - **Guardian / parent details** — parent/guardian name, phone, address.
   - **Qualification details** — previous school, marks / percentage, board.
   - **Program preference** — the stream being applied for (e.g. **Science — PCMB**).
   - **Category** — General, OBC, SC, ST or EWS.
   - **Elective language** (if offered) — choose the second language for the course year.
   - **Documents** — scanned copies of photograph, marks card, transfer certificate, caste certificate,
     etc., in the accepted formats and size limits shown on the form.
4. Click **Submit**. The system records the application (status **Applied**), sends the applicant a
   notification, and returns an **application number**.

> The application number looks like **`APP-INST2-2027-0005`**. Applicants must note it down — it is the
> reference for all follow-ups with the admission office.

**What the applicant does next:** waits for the college to review the application and contact them for
document verification / counselling as needed.

---

## 3. Stage 2 — Application Review 
**Who:** Admin Staff and Super Admin.

1. Open **Admissions → Admission Applications** (`/admissions/applications/`).
2. Filter by **Cycle** (e.g. "I PUC Science Admissions(PCMB) 2026–2027"), **Status** and **Category**.
3. Review each row: **Application No.**, **Applicant Name**, **Cycle**, **Program Preference**,
   **Category**, **Status**, **Documents**.
4. To move applications forward:
   1. Tick the checkbox of the application(s).
   2. Choose **Change Status To…** (Shortlisted, Waitlisted, Offered, Accepted, Enrolled, Rejected,
      Cancelled).
   3. Click **Apply**.

The system validates every transition — statuses may only move forward and terminal statuses
(Rejected/Cancelled) cannot be changed. A rejected or cancelled application cannot be enrolled later.

**Related pages**

- **Admission Cycles** (`/admissions/cycles/`) — manage the admission cycle (e.g. I PUC Science
  Admissions 2026–2027).
- **Admission Statistics** (`/admissions/statistics/`) — charts of applications by status and category.

---

## 4. Stage 3 — Offer, Acceptance & Enrolment

**Who:** Admin Staff / Super Admin accept and enrol; the system does the heavy lifting.

1. Continue the same flow: move accepted applications to **Enrolled** (or use the **Enroll** action on a
   single application).
2. **Automatic enrolment** — when the status becomes **Enrolled**, the system:
   - **Creates the student login account** — username derived from the email, role **Student**, initial
     password equal to the **date of birth (DDMMYYYY)**.
   - **Generates the Student ID** — program short name + last two digits of the academic year + sequence.
     Example: `PCM270001`.
   - Assigns the **program**, the **Year-1 course year** and the **section** for the intake.
   - Creates the **academic record** and registers the student for the **core subjects** plus the
     **elective language** chosen in the application.
   - Sets the **admission date** and marks the student status **Enrolled**.
   - Sends an **enrolment notification** to the applicant with their login details.
3. Track intake numbers on **Admissions → Enrollment Status** (`/enrollment/status/`):
   - **Enrollment by Program** — Program, Total, Admitted, Enrolled, Active.
   - **Enrollment by Year** — Program, Year, Total Students, Active Students.

If a student joins without an online application, Admin Staff can register them manually via
**Student Management → Create Student** (`/students/create/`) — personal details, program/year/section
and documents. A linked login account is created with the same DOB-as-password convention.

> Keep students notified of their new credentials. From here on the student can log in and use the
> **Student** dashboard, fee status and all self-service features.

---

## 5. Stage 4 — Fees & Finance

**Who:** Accountant handles fees; students track their own fee status.

The fee lifecycle has five parts.

**5.1 Fee Structure** — **Fee Management → Fee Structure** (`/fees/structure/`)

- **Fee Components** are the building blocks (Code, Name, Type **mandatory / refundable**). Demo
  components: `TUITION1` Tuition Fee1, `LAB1` Laboratory Fee, `SPORTS1` Sports & Cultural,
  `CAUTION` Caution Deposit, `ADM1` Admission Fee.
- **Add Component** creates a new component (code, name, type, amount, description).

**5.2 Fee Assignment** — **Fee Management → Fee Assignment** (`/fees/assign/`)

1. Select **Academic Year**, **Department**, **Program**, **Year**.
2. Click **Load Students**.
3. Assign the applicable fee structure to each student (or the whole batch) and save.

**5.3 Fee Collection** — **Fee Management → Fee Collection** (`/fees/collect/`)

1. **Search** for the student (name / student ID / receipt number).
2. Open the fee record to see the amounts due per component.
3. Collect the payment, choose the **payment mode**, and save — the system generates a **receipt**
   (e.g. `REC-20260006`) and updates the balance.

**5.4 Fee Summary** — **Fee Management → Fee Summary** (`/fees/summary/`)

Search any student to see total assigned (this year), total paid, previous-year pending,
**total balance due**, and total refunded — with a carried-forward breakdown and year-wise details.


**Students** view their own position on **Finance → Fee Status** (`/fees/summary/`).

> **Why fees matter in the lifecycle:** a student **cannot be promoted or graduate until all outstanding
> fees are cleared**. Pending balances are carried forward automatically — see Stage 9.

---

## 6. Stage 5 — Academic Setup & Student Onboarding

**Who:** Admin Staff and Super Admin prepare the structure; students receive accounts.

The academic structure is prepared before or while students arrive:

| Page | URL | Purpose |
|---|---|---|
| Academic Years | `/academic-years/` | Years with Start Date, End Date, Status (Active/Upcoming/Completed) and **IS CURRENT** flag |
| Departments | `/departments/` | Departments list (also used for **HOD Allocation**) |
| Programs | `/programs/` | Add/edit programs (e.g. Science PCMB, PCMCS) |
| Years | `/semesters/` | Define course years (Year I, Year II) |
| Sections | `/sections/` | Sections under each program & year (e.g. SECTION A, B) |
| Subject Master | `/subjects/` | Master list of subjects |
| Course Subjects | `/course-subjects/` | Map subjects to programs/years |
| Faculty Allocation | `/faculty-allocations/` | Allocate faculty to subject–section |

- Before a new session, create the next **Academic Year** (e.g. 2027–2028) so year-end promotions have a
  target to move students into.
- A new student is added either **automatically** (from an enrolled application — Stage 3) or manually
  via **Student Management → Create Student** (`/students/create/`).
- Manage records under **Student Management → Students** (`/students/`): Student ID, Name, Department,
  Program, Year, Section, Status — with filters and View/Edit actions.
- Student documents are managed on **Student Management → Documents** (`/documents/`).

**Student onboarding:** the student logs in at `/login/` with their email + initial password, lands on
their **Dashboard** (`/dashboard/`), and from then on uses the self-service screens described in
Stage 6–8 and the summary in Section 13.

---

## 7. Stage 6 — Day-to-Day Academics

**Who:** Faculty run the day; students consume and interact.

**Timetable**

- Staff: **Timetable → Timetable** (`/timetable/`) — choose Academic Year → Program → Year → Section and
  **Fetch Timetable**; manage **Time Slots**, **Classrooms** and **Laboratories**.
- Students: **Academic → My Timetable** (`/timetable/view/`).

**Attendance**

1. Faculty open **Attendance → Mark Attendance** (`/attendance/`).
2. Select **Academic Year**, **Section** (e.g. `PCMB - Year 1 - Section SECTION A`) and the **Date**.
3. Click **Load Students** and mark each student **P** (Present), **A** (Absent), **L** (Late),
   **LV** (Leave) or **ML** (Medical Leave), then save.

Monitoring pages: **Daily Attendance Summary** (`/attendance/daily-summary/`), **Attendance Summary**
(`/attendance/summary/`), **Faculty Attendance Summary** (`/attendance/faculty/summary/`) and
**Defaulters** (`/attendance/defaulters/`). Students see their own percentage subject-wise on
**Academic → My Attendance** (`/attendance/summary/`).

**Assignments**

- Faculty **Create Assignment** (`/assignments/create/`): title, subject, section, type
  (Homework/Project), due date/time, maximum marks and instructions — then publish.
- Students see assignments on **Academic → Assignments** (`/assignments/`) and **Submit** their answers.
- Faculty grade submissions from the assignment's **Submissions** list.

**Study materials & documents**

- Faculty share notes on **Academic → Study Materials** (`/study-materials/`); students download them at
  **Academic → Study Materials** (`/study-materials/view/`).
- Students manage their uploaded documents at **Academic → My Documents** (`/documents/`).

**Leave**

- Students apply on **HR → Apply Leave** (`/leaves/`) — type, from/to dates, reason, optional supporting
  document (PDF/JPG/PNG, max 5 MB), contact number and address during leave.
- Faculty approve/reject these on **HR → Student Leave Approvals** (`/leaves/`).

---

## 8. Stage 7 — Examinations & Marks

**Who:** Faculty enter marks, HOD verifies, Principal approves, students download hall tickets.

1. **Exam setup** — Super Admin defines **Exam Types** (`/exams/types/`) (e.g. IA1, IA2, TERM, PREP,
   ENDSEM1) and the **Exam Schedule** (`/exams/`) with dates.
2. **Hall tickets & seating** — Super Admin generates **Hall Tickets** (`/exams/hall-tickets/`) and
   manages **Seating** (`/exams/seating/`). A hall ticket looks like `HT-2026-8-PCM270001` with Student
   Name, Roll Number, Exam Type, Subject, Date, Time, Seat Number and Room/Hall.
3. **Marks entry** — Faculty enter marks for each subject/exam.
4. **Marks verification** — the HOD opens **Examinations → Marks Verification**
   (`/exams/marks-verification/`), filters by Exam Type / Subject / Status
   (Pending Verification / Verified / Approved / Rejected), and verifies each entry.
5. **Final approval** — the **Principal** reviews on the same page (`/exams/marks-verification/`) and
   **Approves** (or **Rejects**) the marks.
6. **Student access** — students print their **Hall Tickets** (`/exams/hall-tickets/`) and see the
   **Exam Schedule** (`/exams/`).

---

## 9. Stage 8 — Results & Grade Cards

**Who:** Super Admin / HOD / Principal review; students view and print.

1. **Grade Cards** — **Results → Grade Cards** (`/results/`).

   Choose **Academic Year → Department → Program → Year**, click **Load Students**, then open any
   student's **Statement of Grades**: per-subject Max Marks, Internal, External, Total, **Grade** and
   **Result**, plus overall percentage and an overall **RESULT: PASS/FAIL**.

2. **Publishing** — grade cards must be published (`is_published`) before students can see them. Students
   then view on **Examinations → My Results** (`/results/`) and **Print Grade Card**.

3. **Result Analysis** — **Results → Result Analysis** (`/results/analysis/`) shows pass percentage,
   distinctions and subject-wise performance.

A student's overall result status (pass / fail / compartment / pending) and percentage feed directly into
the year-end promotion logic (Stage 9).

---

## 10. Stage 9 — Year-End Promotions

**Who:** Super Admin / HOD (also Admin Staff); Principal has oversight.

Open **Results → Promotions** (`/results/promotions/`). The page has three tabs.

**Tab 1 — Process Promotions**

1. Filter by **Academic Year**, **Department**, **Program**, **From Year**, **To Year** and optionally
   **Language** (elective).
2. Click **Load Students** to see the eligible list with **Current Percentage**, **Fee Status**,
   **Proposed Status** and **Remarks**.
3. Tick the students to promote (or **Select All**).
4. Choose the **Proposed Status** for each: **Promoted**, **ATKT** (promoted with backlogs — stored as
   *passed*), or **Detained**.
5. Click **Submit Promotions**. The records are created as **pending approval**.

**Rules built into the system**

- Promotions can only be processed **after the current academic year has ended** (today on/after the
  academic year's end date).
- Students are promoted into the **upcoming academic year** — create it first on **Academic Years**
  (`/academic-years/`) (exception: graduation, see Stage 10).
- A student with **pending fees** cannot be submitted for promotion. Fees *pre-assigned* for the target
  year do not block promotion.
- A student can have only one active promotion record per from-year.

**Tab 2 — Approval Queue**

- Pending promotions appear here with Roll No, Student Name, From/To Year, Proposed Status and Date.
- Tick the rows and click **Approve Selected**. At approval the system **re-checks fees**, and a student
  who has since acquired dues is skipped and stays pending.

**What approval actually does (Year 1 → Year 2)**

1. Moves the student to the target **course year** and **academic year**, clears the old section and
   re-assigns a same-named section in the new year.
2. Creates the new-year **academic record**.
3. **Carries subject registrations** into the new academic year.
4. **Carries forward failed subjects** automatically so the student can retake them.
5. **Carries forward pending fee balances** to the equivalent fee structures of the next year.

**Tab 3 — History**

Lists past promotions (Roll No, Student Name, From/To Year, Status, Approved By, Date) and can be
filtered by department, status (Promoted / ATKT / Detained) and date range.

---

## 11. Stage 10 — Graduation (Passed / Completed)

**Who:** Super Admin / HOD process and approve; the system finalises the record.

**When is it graduation?** When the **From Year** selected is the program's **final year** there is no
next year to move into — the students **graduate** instead. The system detects this automatically.

1. On **Results → Promotions** (`/results/promotions/`), load the students of the **final year** and
   submit them for promotion.
2. Because it is the final year, the **To Year must equal the From Year** (the record keeps pointing at
   the final year completed). The proposed status is set to **Passed** automatically.
3. Approve the records in the **Approval Queue**.

**What approval does at graduation**

- Sets the student status to **Passed** and keeps the record active.
- Marks the final-year **academic record** as **Completed**.
- **Does not** move the student, reassign a section, or carry subjects/fees — the course is complete.
- Graduation does **not** require an upcoming academic year to exist.

**Fee rule (hard block)**

- At graduation **all outstanding dues must be cleared across all years** — there is no future year to
  carry pending fees into. Students with pending fees are blocked from graduating.
- If dues appear after processing, the approval re-check skips the student and they remain pending.

**Pending-fee alerts**

- The student receives an **urgent** notification — *"clear your dues before graduation to avoid any
  issues with your degree certificate"* (also sent by WhatsApp).
- Super Admins get a **high-priority** notification listing the graduating student with pending dues.

**After graduation**

- Graduated students' records become **read-only** and cannot be deleted or withdrawn, preserving the
  graduation history.
- Print/export any final reports (grade cards, fee clearance) before releasing the degree certificate.

---

## 12. Student Self-Service Summary

Once enrolled, the student uses these screens for day-to-day life:

| Menu | URL | Purpose |
|---|---|---|
| Dashboard | `/dashboard/` | Overall attendance, year, fee due, pending assignments/leaves |
| My Timetable | `/timetable/view/` | Weekly class grid |
| My Attendance | `/attendance/summary/` | Subject-wise attendance % and status |
| Assignments | `/assignments/` | View, submit and check evaluated assignments |
| Study Materials | `/study-materials/view/` | Download notes/materials |
| My Documents | `/documents/` | Uploaded documents |
| Exam Schedule | `/exams/` | Upcoming exam dates |
| My Results | `/results/` | Statement of grades + **Print Grade Card** |
| Hall Tickets | `/exams/hall-tickets/` | Print hall ticket with seat/room |
| Fee Status | `/fees/summary/` | Assigned, paid, due and refunded amounts |
| Apply Leave | `/leaves/` | Apply for leave and track history |
| Notifications | `/notifications/` | Messages from the college |

> On most pages the **Print** button (top-right) exports the current view as a print-friendly PDF.

---

## 13. URL Quick Reference by Stage

| Stage | Task | URL |
|---|---|---|
| 1 | Public admission form | `/apply-now/` |
| 2 | Admission applications | `/admissions/applications/` |
| 2 | Admission statistics | `/admissions/statistics/` |
| 3 | Enrollment status | `/enrollment/status/` |
| 3 | Create student (manual) | `/students/create/` |
| 4 | Fee structure | `/fees/structure/` |
| 4 | Fee assignment | `/fees/assign/` |
| 4 | Fee collection | `/fees/collect/` |
| 4 | Fee summary | `/fees/summary/` |
| 4 | Refunds | `/fees/refunds/` |
| 5 | Academic years | `/academic-years/` |
| 5 | Departments / HOD allocation | `/departments/` |
| 5 | Programs | `/programs/` |
| 5 | Years | `/semesters/` |
| 5 | Sections | `/sections/` |
| 5 | Subject master | `/subjects/` |
| 5 | Course subjects | `/course-subjects/` |
| 5 | Faculty allocation | `/faculty-allocations/` |
| 5 | Students | `/students/` |
| 6 | Timetable | `/timetable/` |
| 6 | Mark attendance | `/attendance/` |
| 6 | Attendance summary | `/attendance/summary/` |
| 6 | Assignments / create | `/assignments/` `/assignments/create/` |
| 6 | Apply leave (student) | `/leaves/` |
| 7 | Exam types | `/exams/types/` |
| 7 | Exam schedule | `/exams/` |
| 7 | Hall tickets | `/exams/hall-tickets/` |
| 7 | Seating | `/exams/seating/` |
| 7 | Marks verification | `/exams/marks-verification/` |
| 8 | Grade cards | `/results/` |
| 8 | Result analysis | `/results/analysis/` |
| 9 | Promotions | `/results/promotions/` |
| — | Login | `/login/` |
| — | Dashboard | `/dashboard/` |
| — | Notifications | `/notifications/` |
| — | Profile / change password | `/profile/` |

---

## 14. Frequently Asked Questions

**How do applicants find out their application number?**
The system displays it immediately after submitting the form and also sends a notification
(e.g. `APP-INST2-2027-0005`). It is the reference for every follow-up.

**What is the initial password for a new student?**
The student's **date of birth in DDMMYYYY** format (set automatically when the application is converted
to a student, or when staff create the student manually). Demo accounts use `Password@123`.

**Can an application be moved backwards in the pipeline?**
No. Statuses move forward only; **Rejected** and **Cancelled** are final and can never be changed.

**Can I promote a student who still owes fees?**
No. Full fee clearance is required for promotion, and for graduation there is a hard block with alerts.

**When can I process promotions?**
Only after the current academic year has ended. Promotions always target the **upcoming** academic year
(which must first be created) — except graduation, which needs no upcoming year.

**What does "ATKT / passed" mean in promotions?**
ATKT (allowed to keep terms) means the student is promoted while carrying backlogs; the system stores it
as **passed** and automatically carries the failed subjects forward for retake.

**What happens if a student fails?**
Failed/withdrawn subjects are automatically carried forward into the next academic year so the student
can retake them. A failing student may be marked **Detained** (repeat the year).

**Who can graduate?**
Students completing the program's **final year** with all fees cleared. On approval their status becomes
**Passed**, the final-year academic record is marked **Completed**, and pending-fee alerts are raised if
any dues remain.

---

## 15. Where to Go Next

For the role-by-role details behind this journey, continue to **Part II of this guide — Role Manuals**,
which contains the common guide and the manuals for the Public Applicant, Super Admin, Principal, HOD,
Faculty, Student, Admin Staff, Accountant and HR Manager.