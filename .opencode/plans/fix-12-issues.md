# Plan: Fix 12 ERP Software Issues

## Issue 1: Remove Credits from Add Subject Page

### Files to modify:
- `templates/academic/subjects.html`
- `static/js/pages/subjects.js`

### Changes:

**templates/academic/subjects.html:**
1. Remove the Credits column header from the table `<thead>` (line 48: `<th>Credits</th>`)
2. Remove the Credits form-group from the modal (lines 87-96):
   ```html
   <div class="form-group">
       <label for="credit">Credits *</label>
       <input type="number" id="credit" name="credit" required min="1" placeholder="e.g., 3">
       <span class="error-text" id="credit-error"></span>
   </div>
   ```

**static/js/pages/subjects.js:**
1. Remove credit from `renderTable` data row (line 202): remove `<td>${item.credit || '-'}</td>`
2. Remove credit from edit modal population (line 305): remove `document.getElementById('credit').value = data.credit || data.credits || '';`
3. Remove credit from `handleSubmit` formData (line 423): remove `credit: parseInt(document.getElementById('credit').value) || null,`
4. Remove credit validation (lines 457-463): remove the entire credit validation block

---

## Issue 2: Fix Designation Department Not Showing

### Root cause:
`designations.js` `renderTable()` accesses `d.department.name` but the API serializer returns `department` as an integer ID. The serializer has a separate `department_name` field.

### File to modify:
- `static/js/pages/designations.js`

### Change:
Line 117: Change `d.department.name` to `d.department_name`:
```javascript
// Before:
<td>${d.department ? Utils.escapeHtml(d.department.name) : '<span class="text-secondary">General</span>'}</td>

// After:
<td>${d.department_name ? Utils.escapeHtml(d.department_name) : '<span class="text-secondary">General</span>'}</td>
```

---

## Issue 3: Fix User Account Dropdown Showing Only 10 Users

### Root cause:
`employees.js` sends `limit: 100` but the pagination class uses `page_size_query_param = 'page_size'`. The `limit` param is ignored, so default page_size=10 applies.

### File to modify:
- `static/js/pages/employees.js`

### Change:
Lines 64-69: Change `limit: 100` to `page_size: 500`:
```javascript
const userResponse = await Api.get('/auth/users/', {
    role__in: 'faculty,hod,admin_staff,accountant,hr_manager,principal',
    page_size: 500
});
```

Apply the same fix to the other 2 occurrences (lines ~292 and ~1047).

---

## Issue 4: Fix Student ID Generation from 1

### Root cause:
`generate_student_id()` uses raw SQL with `LIKE` without institution filter. It finds student_ids from ALL institutions with the same prefix.

### Files to modify:
- `student/views.py` (lines 146-150)
- `student/services.py` (lines 185-189)

### Changes:

**student/views.py** - Add institution filter:
```python
cursor.execute('''
    SELECT student_id
    FROM student_student
    WHERE student_id LIKE %s
    AND institution_id = %s
''', [f'{prefix}%', institution.id])
```

**student/services.py** - Same fix:
```python
cursor.execute('''
    SELECT student_id
    FROM student_student
    WHERE student_id LIKE %s
    AND institution_id = %s
''', [f'{prefix}%', institution.id])
```

Note: Need to obtain the institution object first using `get_current_institution()`.

---

## Issue 5: Fix Timetable Print Missing Break Labels

### Root cause:
Print CSS overrides break cell styling (font-size to 9px, no background color), and the `--text-secondary` color may be too light for printing.

### File to modify:
- `templates/timetable/timetable_view.html`

### Change:
Add print-specific styles for break cells inside the `@media print` block:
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

---

## Issue 6: Remove Approve Results Button from Grade Card Page

### Files to modify:
- `templates/result/grade_cards.html`
- `static/js/pages/grade_cards.js`

### Changes:

**templates/result/grade_cards.html:**
Remove or hide the approveResultsBtn (lines 80-83):
```html
<button class="btn btn-primary" id="approveResultsBtn" style="display: none;">
    <i class="fas fa-thumbs-up"></i>
    <span>Approve Results</span>
</button>
```
Change to: `style="display: none !important;"` or remove entirely.

**static/js/pages/grade_cards.js:**
- Remove/hide the approve button event binding (lines 152-153)
- Remove approve button display logic (lines 714-719, 818-819)
- Remove the `approveResults` method (lines 839-879)

---

## Issue 7: Fix Assignment Publish Immediately Checkbox

### Root cause:
The student assignment queries filter by `is_published=True` but the `perform_create` doesn't set `status` based on `is_published`. When FormData sends `is_published=true`, the status remains 'draft'.

### File to modify:
- `assignment/views.py`

### Changes:

In `perform_create()`, after saving the assignment, set status based on is_published:
```python
def perform_create(self, serializer):
    user = self.request.user
    faculty = serializer.validated_data.get('faculty')
    
    if user.role.name == 'super_admin':
        assignment = serializer.save(faculty=faculty or user)
    elif user.role.name == 'faculty':
        assignment = serializer.save(faculty=user)
    else:
        assignment = serializer.save(faculty=faculty or user)
    
    # Sync status with is_published
    if assignment.is_published and assignment.status == 'draft':
        assignment.status = 'published'
        assignment.save(update_fields=['status'])
    
    # ... rest of audit log
```

Also add `status__in=['published', 'closed', 'evaluated']` as additional filter in student queries as belt-and-suspenders.

---

## Issue 8: Show/Download Assignment Documents in Student View

### Root cause:
`StudentAssignmentView` response doesn't include the `attachment` field. The student JS table doesn't render download links.

### Files to modify:
- `assignment/views.py` (StudentAssignmentView)
- `assignment/serializers.py` (AssignmentListSerializer)
- `static/js/pages/assignments.js`

### Changes:

**assignment/views.py** - Add attachment to response data:
```python
data.append({
    ...
    "attachment": assignment.attachment.url if assignment.attachment else None,
    ...
})
```

**assignment/serializers.py** - Add `attachment` to AssignmentListSerializer fields:
```python
fields = [
    'id', 'title', 'description', 'subject_code', 'subject_name', 'section_name', 'faculty_name',
    'due_date', 'status', 'max_marks', 'assignment_type', 'total_submissions', 'created_at',
    'attachment'
]
```

**static/js/pages/assignments.js** - Add download link in student table and view modal for both assignment attachment and submission attachment.

---

## Issue 9: Fix Both Section Assignment Showing to All Sections

### Root cause:
`StudentAssignmentView` filters by `course_subject__course_year=student_year` without any section filter.

### File to modify:
- `assignment/views.py`

### Changes:

**In StudentAssignmentView (lines 353-356):**
```python
assignments = Assignment.objects.filter(
    course_subject__course_year=student_year,
    is_published=True,
    section__in=[student.current_section, None]  # Add this
).filter(elective_condition)
```

**In AssignmentListCreateView student query (lines 71-74):**
```python
return queryset.filter(
    course_subject__course_year=student_year,
    is_published=True,
    section__in=[student_profile.current_section, None]  # Add this
)
```

---

## Issue 10: Set Marks Obtained Default to Max Marks

### File to modify:
- `static/js/pages/submission_list.js`

### Change:
In `openEvaluateModal()` (lines 192-196):
```javascript
// Before:
if (submission.marks !== null && submission.marks !== undefined) {
    marksInput.value = submission.marks;
} else {
    marksInput.value = '';
}

// After:
if (submission.marks !== null && submission.marks !== undefined) {
    marksInput.value = submission.marks;
} else {
    marksInput.value = this.state.maxMarks;
}
```

---

## Issue 11: Fix Super Admin Assignment Not Showing in Faculty Dashboard

### Root cause:
When super admin creates an assignment, `perform_create` sets `faculty=faculty or user` (the super admin). The faculty dashboard filters by `faculty=user`.

### File to modify:
- `assignment/views.py`

### Changes:

In `perform_create()`, when super admin creates an assignment without specifying faculty, auto-detect from FacultySubjectAllocation:
```python
if user.role.name == 'super_admin':
    if not faculty:
        # Auto-detect faculty from subject allocation
        from academic.models import FacultySubjectAllocation
        allocation = FacultySubjectAllocation.objects.filter(
            course_subject=serializer.validated_data.get('course_subject'),
            academic_year=serializer.validated_data.get('academic_year'),
            section=serializer.validated_data.get('section'),
            is_active=True
        ).first()
        faculty_user = allocation.faculty if allocation else user
        assignment = serializer.save(faculty=faculty_user)
    else:
        assignment = serializer.save(faculty=faculty)
```

---

## Issue 12: Fix Student Dashboard Fees/Attendance Not Updating

### Root cause:
`StudentDashboardView` calculates `fee_due` from ALL fee assignments regardless of status.

### File to modify:
- `reports/views.py`

### Changes:

In `StudentDashboardView` (lines 833-852), exclude paid/waived/refunded assignments:
```python
# Filter out paid/waived/refunded assignments
fee_assignments = fee_assignments.exclude(status__in=['paid', 'waived', 'refunded'])
```

Also add fallback check for remaining_balance:
```python
# If remaining_balance <= 0 for any assignment, it's effectively paid
fee_due = max(0, total_due - total_paid_from_assignments)
```
