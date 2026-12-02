# WhatsApp Notification Scope — Button-Driven Only

**No WhatsApp is auto-sent anywhere in the system.** Every WhatsApp message is
sent only when a user explicitly clicks a button. All other notifications
deliver in-app + push + email only — **no WhatsApp**.

## Button-Driven WhatsApp Endpoints

| # | Message | Endpoint | Body | Triggered by | Guard |
|---|---------|----------|------|--------------|-------|
| 1 | **Welcome — student created** | `POST /students/send-bulk-welcome-whatsapp/` | `{student_ids: [...]}` | Students page — checkbox per row + bulk "Send Welcome WhatsApp" button | Multiple selected |
| 2 | **Welcome — admission conversion** | `POST /notifications/<pk>/send-whatsapp/` | `{force: true}` | Admission enrollment page "Send WhatsApp" button | `force=True` |
| 3 | **Welcome — enrollment** | `POST /notifications/<pk>/send-whatsapp/` | `{force: true}` | Enrollment page "Send WhatsApp" button | `force=True` |
| 4 | **Timetable published** | `POST /notifications/<pk>/send-whatsapp/` | `{force: true}` | Timetable publish page "Send WhatsApp" button | `force=True` |
| 5 | **Exam schedule announce** | `POST /api/examinations/schedules/<pk>/notify/` | `{}` | Exam schedule details "Send on WhatsApp" button | `force=True` |
| 6 | **Marks verified** | `POST /notifications/<pk>/send-whatsapp/` | `{force: true}` | Marks published page "Send WhatsApp" button | `force=True` |
| 7 | **Monthly attendance report** | `POST /api/attendance/monthly-report/notify/` | `{student_id: [...], force: true}` | Monthly report page "Notify on WhatsApp" button | Idempotent per month unless `force` |
| 8 | **Fee due reminder** | `POST /api/fees/fee-payments/remind/` or `/remind-bulk/` | `{student_id: ...}` or `{limit: ...}` | Fee summary page "Send WhatsApp" button | 7-day cooldown unless `force` |
| 9 | **Absent alert** | `POST /api/attendance/<session>/notify-absent/` | `{user_ids: [...]}` | Mark attendance page "Notify Absentees on WhatsApp" | `force=True` |
| 10 | **Defaulter alert** | `POST /api/attendance/defaulter-notify/` | `{student_ids: [...]}` | Defaulter list page "Notify on WhatsApp" | Exactly-once guarded |

## Fee Payment Receipt PDF

The receipt notification created after a successful payment attaches a
**one-page "Student Copy" PDF** (`generate_fee_receipt_pdf(..., student_only=True)`).
That same file is used by the in-app notification, the email attachment and the
button-driven WhatsApp send, so the student's **Office Copy is never delivered
to the student**. The manual **View Receipt / print** flow keeps the original
two-page PDF (Student Copy + Office Copy) for office records. Existing
notification attachments can be converted with:

    python manage.py backfill_receipt_attachments --force

## How It Works

Every notification can be re-sent over WhatsApp via the generic resend endpoint:

**`POST /notifications/<pk>/send-whatsapp/`** — Creates/fan-outs a WhatsApp send for an existing notification with `force=True`. This is the single re-send button used across all flows. If the flow that created the notification registered an approved Meta template (persisted in `Notification.whatsapp_template_name` / `whatsapp_template_params`), the re-send reuses that template — so welcome, marks-verified and other template flows keep working outside the 24-hour free-form window. Timetable notifications keep their dedicated image-header flow.

Button-driven endpoints that create a new notification + WhatsApp send:

- **Monthly attendance** — `POST /api/attendance/monthly-report/notify/` creates personalized per-student notifications and sends WhatsApp with `force=True`
- **Absent alert** — `POST /api/attendance/<session>/notify-absent/` creates notifications for selected absent students and sends WhatsApp with `force=True`
- **Defaulter alert** — `POST /api/attendance/defaulter-notify/` creates personalized per-student defaulter notifications and sends WhatsApp (exactly-once guarded)
- **Fee reminders** — `POST /api/fees/fee-payments/remind/` (single) and `/remind-bulk/` (bulk), plus the cron command `python manage.py send_fee_reminders`, create notifications and send the approved `fee_due_reminder` Meta template to each student

## Approved Meta Templates

All outbound WhatsApp messages use Meta-approved templates (never free-form
text — free-form sends fail outside the 24-hour customer-service window and
are blocked entirely in test mode). Template names, body layouts and parameter
order live in **`utils/whatsapp_templates.py`** — the single source of truth:

| Meta template | Used for | Params |
|---|---|---|
| `welcome_student` | Welcome (all 3 sources) | institution, name, program |
| `timetable_published` | Timetable published | section label, effective from + **image header** |
| `attendance_alert` | Absent alert | guardian, ward name, status, subject, date |
| `attendance_monthly_report` | Monthly report | name, month, year, percentage |
| `attendance_defaulter` | Defaulter alert | name, %, as-of date, required % |
| `exam_schedule` | Exam schedule | type, subject, date, time, venue |
| `exam_marks_verified` | Marks verified/updated | name, subject, exam type, marks, status |
| `fee_due_reminder` | Fee due reminder | name, amount, due date |

`timetable_published` is approved with an **IMAGE header**, so the template
can only be sent when the section's imported source file is an image — the
publish flow uploads it to Meta and passes the returned media id as the
header. When the source is a PDF (or missing), the send falls back to
free-form: the PDF rides along as a document, and the day-wise timetable text
carries the body.

Nine more templates (`result_published`, `admission_application_submitted`,
`document_status`, `assignment_posted`, `assignment_evaluated`,
`event_announcement`, `fee_assigned`, `fee_payment_receipt`, `fee_settled`)
are registered there for future use but **no flow sends them** today.

## Removed Auto-Send WhatsApp Flows

The following previously auto-sent WhatsApp; they now deliver in-app + email only. WhatsApp is available only via the notification resend button:

- Welcome messages on student creation, admission conversion, enrollment (button-driven; sends the `welcome_student` template)
- Timetable published (button-driven; sends the `timetable_published` template with the section image as its header)
- Exam schedule announce (button-driven; sends the `exam_schedule` template)
- Marks verified (button-driven; sends the `exam_marks_verified` template)
- Manual notifications, admission application submits, fee assignments/receipts/settled
- Result publishes, assignment publishes/evaluates
- Event publishes, HR leave applied/forwarded/decided

## Helper Removal

`utils.whatsapp.get_whatsapp_template()` was removed — it was only referenced
by `timetable/views_backup.py` (a dormant backup file). All active WhatsApp
sends use `send_notification_via_whatsapp()` via `send_whatsapp_auto()` with
`force=True`, or inline template calls in button-driven endpoints.

## Diagnosing Delivery Failures

A send that is "sent but never arrives" means Meta accepted the API call but
delivery failed later. The verdict comes back through the webhook
(`process_whatsapp_payload()`), so failures are visible only when the webhook
is subscribed. On the server itself, run:

    # Config + token check (sends nothing):
    python manage.py whatsapp_test +919876543210

    # Real template send with the error explained:
    python manage.py whatsapp_test +919876543210 --template fee_due_reminder \
        --param "Name" --param "Rs 5000" --param "2026-11-10"

The command masks the configured token, pings the Graph API to validate it,
sends the test, decodes Meta's error codes (190 = expired token, 132005 =
template/language mismatch, 131026 = number off WhatsApp or not in the test
allow-list, 131047 = outside the 24h window) and prints the raw response.

Config notes:

- `WHATSAPP_API_VERSION` defaults to `v21.0` (`config/settings.py`). Versions
  v15–v20 are sunset by Meta: messages sent on them are ACCEPTED but dropped
  before delivery — exactly the "says sent, never arrives" symptom.
- The API call returning a `wamid...` id only means *accepted*; the DB row
  then updates (`delivered`/`failed` + `error_detail`) when the webhook
  status callback arrives. If rows stay `sent` forever, the webhook is not
  subscribed (Meta App > WhatsApp > Configuration, callback URL
  `/api/notifications/webhook/whatsapp/` + verify token + `messages` field).
- Tokens pasted from the Meta dashboard are temporary; use a permanent
  System User token (Business Settings > System Users) with the
  `whatsapp_business_messaging` scope.
