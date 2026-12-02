# Plan: Promoted student does not see scheduled exams

## Problem
After a student is promoted (Year 1 → Year 2), scheduling an exam for the new year does not surface that exam to the promoted student (student exam-schedule list / marks-entry eligibility).

## Root cause (confirmed in code)

Promotion approval in `result/views.py:755-773` does:
1. `student.current_section = None` (cleared, because the old section belongs to the previous year)
2. `student.current_year = to_year`
3. `assign_section_for_year(student, to_year, preferred_name=previous_section_name)` — reassigns the same-named section in the target year

`assign_section_for_year` (`student/services.py:575`) can leave `current_section = NULL` when:
- no same-named section exists in the target year and section mirroring yields nothing, OR
- no preferred name and every target-year section is at capacity.

Exam scheduling then filters students **strictly by section**, so a promoted student with a `NULL` or mismatched `current_section` is excluded:

- `ExamScheduleListCreateView.get_queryset` student branch (`examination/views.py:262-266`):
  ```python
  if student_profile.current_section:
      base_queryset = queryset.filter(section=student_profile.current_section)
  elif student_profile.current_year:
      base_queryset = queryset.filter(course_year=student_profile.current_year)
  ```
  When `current_section` is set (even to a different Year-2 section), the `course_year` fallback never runs, so section-less or cross-section Year-2 exams are hidden.

- `ExamScheduleStudentsView.get` (`examination/views.py:540-549`) and `_exam_schedule_target_user_ids` (`examination/views.py:42-43`) filter `current_section=schedule.section` / `schedule.section.students` with no `current_year` fallback. A promoted student whose `current_section` is NULL never matches → absent from marks-entry / seating / hall-ticket eligibility.

## Changes

### 1. `examination/views.py` — `ExamScheduleListCreateView.get_queryset` student branch (lines 262-268)
When `current_section` is set, match the student's own section **plus** section-less exams for their current year. Keep the existing NULL-section → `course_year` fallback.

New logic:
```python
if student_profile.current_section:
    base_queryset = queryset.filter(
        Q(section=student_profile.current_section) |
        Q(section__isnull=True, course_year=student_profile.current_year)
    )
elif student_profile.current_year:
    base_queryset = queryset.filter(course_year=student_profile.current_year)
else:
    base_queryset = ExamSchedule.objects.none()
```
Add `from django.db.models import Q` at top of file if not already imported.

### 2. `examination/views.py` — `ExamScheduleStudentsView.get` (lines 540-549)
When `schedule.section` is set, include students whose `current_section` matches **or** whose `current_section` is NULL and `current_year` equals the schedule's `course_year`.

New logic:
```python
if schedule.section:
    students = Student.objects.filter(
        Q(current_section=schedule.section) |
        Q(current_section__isnull=True, current_year=schedule.course_year),
        is_active=True,
    )
else:
    students = Student.objects.filter(
        current_year=schedule.course_year,
        is_active=True,
    )
```
Add `from django.db.models import Q` if not already imported.

### 3. (Optional, same root cause) `_exam_schedule_target_user_ids` (lines 40-54)
For notification targeting, align with the same section-or-year fallback so promoted students are not omitted from exam-schedule notifications:
```python
if schedule.section:
    students_qs = schedule.section.students.filter(
        user__role__name='student', is_active=True
    )
    # include promoted students whose section was cleared
    students_qs = students_qs | Student.objects.filter(
        current_section__isnull=True, current_year=schedule.course_year,
        user__role__name='student', is_active=True
    )
elif schedule.course_year:
    ...
```

## Diagnostics (run before/after fix)
- Confirm post-promotion state: `Student.objects.get(id=<promoted_id>).current_section_id` and `.current_year_id`.
- Confirm the exam schedule's `section_id` and `course_year_id`.
- Reproduce: promote a student where `assign_section_for_year` returns NULL (e.g., target year has no sections / all full), schedule a Year-2 exam, then call `GET /api/examination/exam-schedules/` as that student and `GET /api/examination/exam-schedules/<pk>/students/`.

## Validation
- Add/extend tests in `examination/tests.py`:
  - promoted student with `current_section=NULL` sees a `course_year=Year 2` exam (section NULL or matching year).
  - promoted student appears in `ExamScheduleStudentsView` for a Year-2 schedule when `current_section` is NULL but `current_year` matches.
- Run existing suite: `python manage.py test examination student result` (confirm no regressions).
- Confirm no schema/data migration needed (view logic only).

## Rollback
Revert the two `examination/views.py` edits; no data or schema changes were made.

## Open question (confirm before implementing)
- You observe the missing exam on: (a) the student's exam-schedule list page, (b) the marks-entry eligible-students list, or (c) both? The plan fixes (a) and (b); (c) means apply both fixes 1 and 2.