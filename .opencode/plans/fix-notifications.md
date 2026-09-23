# Notification Fix Plan (approved)

Fix four reported issues on hosted ERP (branch `Nikhita`):

1. 4x duplicate WhatsApp for assignment publish / exam schedule / document verified.
2. No WhatsApp notification after student enrollment.
3. Fee receipt PDF not attached to WhatsApp & email notifications.
4. No email notification on leave request.

## Root cause analysis (established)

- Every feature view creates **one** `Notification` and calls `_send_whatsapp_for_notification` once
  (`assignment/views.py:94`, `examination/views.py:300`, `student/views.py:946`).
  `send_notification_via_whatsapp` sends exactly one text per recipient and
  `resolve_notification_users()` returns distinct users. There is no 4x fan-out path in the
  current branch. Duplication therefore comes from the notification being re-sent through
  multiple routes: publish-again (`AssignmentPublishView.post`), the notification API
  (`NotificationListCreateView.perform_create` auto-send at `notification/views.py:157`),
  `NotificationSendView` (`notification/views.py:301`), and the button endpoint
  `NotificationWhatsAppSendView` (`notification/views.py:321`). Fix = exactly-once delivery.
- `notification/signals.py` only pushes FCM (guarded by `push_sent_at`); never WhatsApp.
- Enrollment WhatsApp is **deliberately** skipped (`enrollment/views.py:35` comment,
  `admissions/views.py:119` comment) = why nothing arrives for enrollment.
- Fee receipt WhatsApp is **button-driven** only (`fees/signals.py:208` comment + the
  `_PAYMENT_NOTIFICATION_IDS` map consumed by `fee_collection.js`); email is sent but if the
  PDF attachment fails to be read/uploaded both email and WhatsApp silently drop it.
- Leave-request email only targets approvers (`hr/views.py:677` target_roles =
  hod/hr_manager; `student/views.py:1061` targets class teacher). Applicant never gets email.

## Implementation steps

### 1. Exactly-once WhatsApp + email delivery
- `notification/models.py`: add `whatsapp_sent_at` and `email_sent_at`
  (DateTimeField null/blank) next to `push_sent_at`. Create migration
  `notification/migrations/0009_*`.
- `utils/whatsapp.py` `send_notification_via_whatsapp(notification, force=False)`:
  - fetch the notification with `select_for_update()` at start;
  - if not `force` and `whatsapp_sent_at` is set, return `{"success": True, "skipped": True}`;
  - before sending to each recipient, skip users who already have a successful
    `WhatsAppMessage` row (status in sent/delivered/read) for this notification
    (dedupe against repeated/overlapping target resolution);
  - after fan-out, set `whatsapp_sent_at = timezone.now()` (single UPDATE).
  - Log loudly when `_load_attachment` or `_upload_media` fails (keep going text-only but
    record `error_detail` on the WhatsAppMessage rows / warning log).
- `utils/email.py` `send_email_notification(notification, force=False)`:
  - same guard with `email_sent_at` + dedupe via `EmailMessage` rows
    (status `sent`/`delivered`);
  - set `email_sent_at` after fan-out.
- Add a single shared module `utils/notify.py` with:
  - `auto_send_whatsapp(notification)` → guarded (force=False)
  - `auto_send_email(notification)` → guarded (force=False)
  - `resend_whatsapp(notification)` → force=True (used by manual buttons)
  Each catches exceptions and logs (never raises).
- Replace the 8 duplicated `_send_whatsapp_for_notification` / `_send_email_for_notification`
  helpers with imports of the shared helpers, in:
  - `assignment/views.py` (lines 24-49)
  - `examination/views.py` (lines 29-54)
  - `student/views.py` (lines ~20-45)
  - `hr/views.py` (lines 57-75)
  - `fees/signals.py` (lines 42-67)
  - `attendance/views.py` (lines ~55-90)
  - `admissions/views.py` (lines 39-66)
  - `result/views.py` (lines ~15-40)
  (Keep local names so call sites do not change.)

### 2. Auto-send enrollment WhatsApp
- `enrollment/views.py` `_create_welcome_notification` (after email, ~line 73): call
  `auto_send_whatsapp(notification)`.
- `admissions/views.py` `notify_enrollment` (after `_send_email_for_notification`, ~line 172):
  call `auto_send_whatsapp(notification)`.
- Frontend enrollment "Send WhatsApp" bar stays; it uses `/send-whatsapp/` (force).

### 3. Auto-attach fee receipt PDF to WhatsApp + email
- `fees/signals.py` `update_fee_assignment_status_on_payment` (~line 210): after
  `notification.attachment.save(...)`, call BOTH `auto_send_email(notification)` AND
  `auto_send_whatsapp(notification)` (currently email only + button-driven WhatsApp).
  Keep `_PAYMENT_NOTIFICATION_IDS` mapping + `fee_collection.js` button (force re-send).
- If PDF generation or attachment save fails, log exception (already wrapped) and record the
  error on the notification so both channels still get the text but admin sees the failure.

### 4. Leave-request email to applicant + approvers
- `hr/views.py` staff leave (`LeaveApplicationListCreateView.perform_create` ~lines 662-681):
  add the applicant as a recipient — set `target_users=[employee.user_id]` merged with the
  existing `target_roles=['hod','hr_manager']` (or create a second notification/email send to
  the applicant). Keep WhatsApp/email to approvers; ensure applicant gets email via
  `auto_send_email` (the shared resolve handles target_users).
- `student/views.py` student leave (`StudentLeaveListCreateView.perform_create` ~lines
  1040-1067): also email/notify the applicant student (`leave.student.user_id`) alongside the
  class teacher.

### 5. Button re-send endpoints use force
- `notification/views.py`:
  - `NotificationListCreateView.perform_create` auto-send → guarded (force=False).
  - `NotificationSendView.post` → guarded (force=False).
  - `NotificationWhatsAppSendView.post` → force=True (manual re-send button).

## Verification
- `python manage.py makemigrations notification` and `python manage.py migrate` on hosted env.
- Run relevant tests:
  - `attendance/tests.py` (existing WhatsApp mock assertions at lines 401/490/539/561/583/620).
  - `examination/tests.py` notification tests (lines ~341-378).
  - `fees/tests.py` payment receipt tests (140 changed lines in 91c8667).
  - `enrollment/tests.py` welcome notification test.
- Manual / API-level checks:
  - publish assignment twice → exactly one `WhatsAppMessage` per student.
  - enroll student → WhatsAppMessage row created automatically.
  - create fee payment → WhatsAppMessage of type `document` with attachment present + email
    with attachment.
  - apply staff/student leave → `EmailMessage` rows for applicant + approver.

## Notes
- Django model fields added ⇒ new migration; keep `push_sent_at` logic untouched.
- Do not change FCM signal (`notification/signals.py`).
- Do not break the `WHATSAPP_AUTO_SEND` / `EMAIL_AUTO_SEND` master switches.