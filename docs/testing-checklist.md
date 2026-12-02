# Simple Testing Checklist

Use this file when testing the ERP **one module at a time**.

## How to use

1. Pick **one** module from the list below.
2. Log in with the correct role (demo accounts are in `docs/manuals/00_common_guide.md`).
3. Do the 12 checks below for that module.
4. Mark each check: ✅ pass / ❌ fail / N/A not applicable.
5. For every ❌, write the steps, expected result, actual result and screenshot name in your worklog (`docs/worklog-template.md`).

## Modules — test one at a time

- [ ] 1. Login & Users (login, logout, users, roles, passwords)
- [ ] 2. Institutions (each college keeps its own data)
- [ ] 3. Admissions (online application form and review)
- [ ] 4. Academic setup (years, departments, courses, sections, subjects, subject allocation)
- [ ] 5. Students (records, documents, leaves)
- [ ] 6. Enrollment (students selecting subjects)
- [ ] 7. Timetable (class schedule, rooms, labs, time slots)
- [ ] 8. Attendance (daily attendance, summaries, absentees)
- [ ] 9. Assignments (create, submit, grade)
- [ ] 10. Exams (dates, hall tickets, seating, marks entry)
- [ ] 11. Results (grade cards, analysis, promotions)
- [ ] 12. Fees (fee setup, collection, receipts, refunds)
- [ ] 13. HR (employees, leave, salary, payroll, payslips)
- [ ] 14. Notifications & Events (messages, alerts, events)
- [ ] 15. Reports & Dashboard (charts and counts)
- [ ] 16. Audit logs (who changed what)
- [ ] 17. Alumni (old students, jobs, events)
- [ ] 18. Enquiry — currently switched off, skip unless re-enabled

## The 12 checks (do these for every module)

- [ ] **1. Normal flow works.** Do the main task the right way. Example: mark attendance → Save → data is saved and shown.
- [ ] **2. Wrong input shows an error.** Leave a required field empty or enter a bad value → Save → an error message appears.
- [ ] **3. Right person only.** Log in as the wrong role (for example, a student) → the page should not open.
- [ ] **4. Data is not mixed between colleges.** Log in to College A → you should not see College B's records.
- [ ] **5. Full journey works.** Follow the module from start to finish. Example: apply online → student created → class → attendance → exams → results.
- [ ] **6. Approval steps work.** Example: apply leave → approve; enter marks → verify → approve; generate salary → pay.
- [ ] **7. Files work.** Upload an Excel file; download a PDF receipt or payslip. Open the file and check it.
- [ ] **8. Other things updated.** After saving, check the notification bell count and the audit log.
- [ ] **9. Click twice.** Double-click Save → only one record is created, not two.
- [ ] **10. Mobile and print.** Open on a small screen; check the print preview of timetable / grade card / hall ticket.
- [ ] **11. Other browsers.** Run the same test in Chrome, Firefox and Edge.
- [ ] **12. Page looks the same.** Take a screenshot and compare it with the previous version.

## Copy this block for each module

```text
Module: ____________________
Date: ______________________
Role / login used: __________

1.  Normal flow            ✅ / ❌ / N/A
2.  Wrong input            ✅ / ❌ / N/A
3.  Right person only      ✅ / ❌ / N/A
4.  Colleges separated     ✅ / ❌ / N/A
5.  Full journey           ✅ / ❌ / N/A
6.  Approval steps         ✅ / ❌ / N/A
7.  Files (upload/download)✅ / ❌ / N/A
8.  Side effects           ✅ / ❌ / N/A
9.  Click twice            ✅ / ❌ / N/A
10. Mobile and print       ✅ / ❌ / N/A
11. Other browsers         ✅ / ❌ / N/A
12. Page looks the same    ✅ / ❌ / N/A

Passed: ____  Failed: ____  N/A: ____
Bugs found (write details in the worklog):
________________________________________
```
