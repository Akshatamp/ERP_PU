# Plan: Fix 4 Newly Reported Issues

## Context
All 12 original issues from the prior session were implemented. These are 4 follow-up
bug reports. NOTE: edits to code files are currently blocked by permission rules
(only `.opencode\plans\*.md` is editable) — plan mode is active / write access denied.
Apply these changes once editing is permitted.

---

## Issue 1 — Timetable print: break labels do not show (but do on screen)
**File:** `templates/timetable/timetable_view.html` (the View page is also the
builder grid — `tt-*` toolbar classes live here, so one fix covers both modes).

**Current rule (lines 67-76) inside the `@media print` block:**
```css
.timetable-grid td.tt-break-cell {
    background-color: #e5e7eb !important;
    color: #374151 !important;
    font-weight: 700 !important;
    font-size: 10px !important;
    text-align: center !important;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
}
```

**Replace with (near-black text + explicit bg + icon opacity so it prints even
when the browser/driver drops background colors):**
```css
.timetable-grid td.tt-break-cell {
    background: #e5e7eb !important;
    color: #111 !important;
    font-weight: 700 !important;
    font-size: 10px !important;
    text-align: center !important;
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
}
.timetable-grid td.tt-break-cell i {
    opacity: 1 !important;
    color: #111 !important;
}
```

Reminder to user: hard-refresh (Ctrl+F5) so the cached template is re-fetched.

---

## Issue 2 — Student Dashboard shows wrong Attendance % and Fee Due
**File:** `reports/views.py` → `StudentDashboardView.get()`.

Two scope mismatches vs the authoritative pages:

### 2a. Attendance (lines 794-825)
Current: counts **all** `AttendanceRecord` for the student (all academic years).
The Attendance Summary page (`attendance/views.py` `resolve_student_academic_year_id`
+ lines 1020-1031) scopes to the student's **current academic year**.

Fix — resolve the student's academic year and filter both the overall % and the
subject-wise breakdown:
```python
# Calculate actual attendance from database
from attendance.models import AttendanceRecord
from academic.models import AcademicYear

# Resolve the student's academic year the same way the attendance summary does
section = getattr(student, 'current_section', None)
student_ay_id = None
if section and section.course_year_id and section.course_year.academic_year_id:
    student_ay_id = section.course_year.academic_year_id
else:
    current_ay = AcademicYear.objects.filter(is_current=True).first()
    student_ay_id = current_ay.id if current_ay else None

attendance_records = AttendanceRecord.objects.filter(student=student)
if student_ay_id:
    attendance_records = attendance_records.filter(attendance__academic_year_id=student_ay_id)
total_records = attendance_records.count()
present_records = attendance_records.filter(status='present').count()
attendance_percentage = (present_records / total_records * 100) if total_records > 0 else 0

# subject-wise using the same scoped attendance_records (unchanged grouping code)
```

### 2b. Fee Due (lines 827-857)
Current: scopes to the student's **current academic year only**
(`fee_structure__academic_year=academic_year`) and does NOT carry forward previous-year
unpaid fees. The authoritative Fee Summary page (`fees/views.py`
`StudentFeeSummaryView` lines 493-497, 512-567) reports
`total_balance = carried_forward_total + current_year_unpaid` across **all** years.

Fix — compute over ALL of the student's fee assignments, summing remaining balance,
excluding paid/waived/refunded:
```python
from fees.models import FeeAssignment, FeePayment

# ALL the student's assignments (Fee Summary page scope)
all_assignments = FeeAssignment.objects.filter(student=student)

# Overall paid across all assignments (aligned with fee summary total_paid)
total_paid_from_assignments = sum(a.paid_amount for a in all_assignments) if all_assignments else 0

# Outstanding balance across all years, excluding collectible-by-status
unpaid_assignments = all_assignments.exclude(status__in=['paid', 'waived', 'refunded'])
fee_due = sum(
    max(0, (a.amount - (a.paid_amount or 0))) for a in unpaid_assignments
) if unpaid_assignments else 0

payments = FeePayment.objects.filter(student=student, status='successful').aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
```
(The `payments`, `total_due`, `total_paid_from_assignments`, `fee_due` variables feed
the response keys at lines 916-919 exactly as before; only the computation/scope changes.)

No frontend change needed — `dashboard.js renderStudent()` already reads
`d.fee_due`, `d.fee_paid`, `d.attendance_percentage`.

---

## Issue 3 — Faculty download of student's attachment → `about:blank#blocked`
**Root cause:** DRF `FileField` serializes `attachment` to an **absolute** URL
(request is in the serializer context). `window.location.origin + submission.attachment`
duplicates the host (e.g. `http://localhost:8000http://localhost:8000/media/...`),
making the navigation fail → `about:blank#blocked`.

**Fix:** normalize the media URL. Add a helper and use it for every attachment link.

Helper (e.g. near top of each page script, or in `utils.js`):
```js
mediaUrl: function(url) {
    if (!url) return '';
    return /^https?:\/\//i.test(url) ? url : window.location.origin + url;
}
```
(or add a standalone function `resolveMediaUrl(url)`).

Apply in:
- `static/js/pages/submission_list.js`
  - line ~217 (evaluate modal) — `href="${window.location.origin}${submission.attachment}"`
  - line ~303 (viewSubmission modal) — same
- `static/js/pages/assignments.js`
  - line ~777 (student "view my submission" modal) — `submission.attachment`
  - line ~533 (student table attachment, earlier Issue-8 work) — `assignment.attachment`
    (relative `.url`, so origin-prefix is correct, but use the helper for robustness)

Replace `href="${window.location.origin}${X.attachment}"` with
`href="${resolveMediaUrl(X.attachment)}"`.

---

## Issue 4 — Marks Obtained must not exceed Max Marks
**File:** `static/js/pages/submission_list.js`

Submit-time validation already exists (line 346 `> maxMarks`) and backend
`AssignmentSubmissionEvaluateSerializer.validate_marks` also validates. But a user can
still **type** a value above max (the `max` attribute only blocks native submit).

Fix:
1. Add a live `input` handler on `#marksObtained` that clamps to `[0, maxMarks]`
   (bind in `bindEvents()`, lines 52-64):
   ```js
   const marksEl = document.getElementById('marksObtained');
   marksEl.addEventListener('input', () => {
       let v = parseFloat(marksEl.value);
       if (isNaN(v)) { marksEl.value = ''; return; }
       const max = this.state.maxMarks;
       if (v > max) marksEl.value = max;
       else if (v < 0) marksEl.value = 0;
   });
   ```
2. In `viewSubmission` (line ~277) pre-fill default to `this.state.maxMarks`
   (currently `''`) so it matches `openEvaluateModal` (which was already fixed to
   default to maxMarks).
3. Keep existing submit + backend validation as the final safety net.

---

## Verification after edits
- `python manage.py check`
- `node --check` on each modified JS file
- Manual: print View Timetable (breaks visible), check student dashboard numbers
  vs Attendance Summary + Fee Summary pages, download an attachment as faculty,
  type marks beyond max.
