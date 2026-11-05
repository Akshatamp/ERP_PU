# Plan: Send WhatsApp on Verified Exam Marks

## Goal
After marks are verified (`Result.status='verified'`), notify each student via WhatsApp using the existing `exam_marks_message` builder, with a Meta-approved template fallback.

## Current state
- `ResultVerifyView.post` only updates status; no notification is sent.
- `utils/messages.py::exam_marks_message` already builds the per-student text.
- `utils/notify.py::create_student_notification` creates a Notification and auto-sends WhatsApp.
- `utils/whatsapp.py::send_whatsapp_template_or_text` supports template-or-text fallback.

## Changes
1. In `result/views.py::ResultVerifyView.post`, after `results.update(...)`, fetch the verified Result rows (with `student`, `course_subject`, `exam_schedule`) and for each student call `create_student_notification(student=..., title="Marks Verified", message=exam_marks_message(...), notification_type="exam_result", whatsapp=True, email=False)`.
2. Ensure idempotency: skip students already notified (use `notification_recipient_ids`).
3. Add a WhatsApp template (Meta-approved) named `exam_marks_verified` with body params: student name, subject, exam type, marks/max, status. Configure an institution-level `WhatsAppTemplate` row if the model exists; otherwise fall back to free-form text via `send_whatsapp_template_or_text`.
4. Keep sending on the caller thread (no threading inside atomic block).

## Files
- `result/views.py`
- `utils/messages.py` (reuse)
- `utils/notify.py` (reuse)
- `utils/whatsapp.py` (reuse)

## Validation
- Verify a result set; confirm one Notification per student and WhatsApp send attempt logged.
- Re-run verification; confirm no duplicate sends (idempotency guard).
- Test with WhatsApp unconfigured: should not raise; notification still created.

## Open questions
- Should notification fire on verify or on publish/approve? (User requested verify.)
- Template language code and exact param order to match Meta-approved template.