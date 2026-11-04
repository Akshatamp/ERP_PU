"""Meta WhatsApp Cloud API template registry.

Single source of truth for every Meta-approved template used by this ERP.
Each entry maps to a template approved in Meta Business Manager; the body
layout is documented so call sites keep the parameter order in sync
(``{{1}}``..``{{N}}`` are body parameters in order).

Only the eight flows below marked ENABLED are actually sent by the system
(see docs/whatsapp_notification_scope.md). The remaining templates stay
registered so they can be wired without inventing new names, but no flow
invokes them today:

    result_published, admission_application_submitted, document_status,
    assignment_posted, assignment_evaluated, event_announcement,
    fee_assigned, fee_payment_receipt, fee_settled
"""

# ---- ENABLED (the 8 approved message occasions) ----------------------------

WELCOME_STUDENT = "welcome_student"
# Body: "Welcome to {{1}}, {{2}}! Your admission to {{3}} is confirmed."
# Params: [institution/app, student name, program]

TIMETABLE_PUBLISHED = "timetable_published"
# Body: "New timetable for {{1}} has been published. Effective from {{2}}.
#        Check the portal for details."
# Params: [section label, effective-from date]

ATTENDANCE_ALERT = "attendance_alert"
# Body: "Dear {{1}}, your ward {{2}} was marked {{3}} for {{4}} on {{5}}.
#        If this is incorrect, please contact the class faculty."
# Params: [guardian name, ward/student name, status, subject, date]

ATTENDANCE_MONTHLY_REPORT = "attendance_monthly_report"
# Body: "Monthly attendance for {{1}} ({{2}} {{3}}): {{4}}% attendance.
#        View full report in the portal."
# Params: [student name, month name, year, percentage (number only)]

ATTENDANCE_DEFAULTER = "attendance_defaulter"
# Body: "Dear {{1}}, your attendance is {{2}} as of {{3}}, which is below the
#        minimum requirement of {{4}}. You may be barred from examinations."
# Params: [student name, percentage (with %), as-of date, threshold (with %)]

EXAM_SCHEDULE = "exam_schedule"
# Body: "Hello, {{1}} exam for {{2}} is scheduled on {{3}} at {{4}}.
#        Venue: {{5}}. Carry your hall ticket and ID card."
# Params: [exam type, subject, date, time, venue]

EXAM_MARKS_VERIFIED = "exam_marks_verified"
# Body: "Hello {{1}}, your marks for {{2}} ({{3}}) have been published.
#        Marks: {{4}}. Status: {{5}}."
# Params: [student name, subject, exam type, marks, status]

FEE_DUE_REMINDER = "fee_due_reminder"
# Body: "Dear {{1}}, a reminder that your {{2}} fee of {{3}} is due on {{4}}.
#        Kindly pay before the due date to avoid late charges."
# Params: [student name, fee label, amount, due date]

# ---- Registered but NOT enabled -------------------------------------------

RESULT_PUBLISHED = "result_published"
# Body: "Dear {{1}}, results for {{2}} have been published. Total marks: {{3}}.
#        Grade: {{4}}. Download your grade card from the student portal."
# Params: [student name, subject/exam, total marks, grade]
# Not sent today: the marks-verified flow uses the closer-fitting
# ``exam_marks_verified`` template instead.

ADMISSION_APPLICATION_SUBMITTED = "admission_application_submitted"
# Body: "Hello {{1}}, your admission application has been submitted.
#        Application No: {{2}}. Program: {{3}}. Track status on the
#        admissions portal."

DOCUMENT_STATUS = "document_status"
# Body: "Hello, Your document \"{{1}}\" has been {{2}}. {{3}} Thank You."

ASSIGNMENT_POSTED = "assignment_posted"
# Body: "New assignment \"{{1}}\" has been posted for {{2}}. Due date: {{3}}."

ASSIGNMENT_EVALUATED = "assignment_evaluated"
# Body: "Your submission for \"{{1}}\" ({{2}}) has been evaluated.
#        Marks: {{3}}/{{4}}."

EVENT_ANNOUNCEMENT = "event_announcement"
# Body: "This is a notification regarding your event. Event Name: {{1}}
#        Date: {{2}} Time: {{3}} Venue: {{4}}."

FEE_ASSIGNED = "fee_assigned"
# Body: "Dear {{1}}, a fee of {{2}} has been assigned to you for {{3}}.
#        Due date: {{4}}."

FEE_PAYMENT_RECEIPT = "fee_payment_receipt"
# Body: "Payment of {{1}} received. Receipt number: {{2}}.
#        Outstanding balance: {{3}}."

FEE_SETTLED = "fee_settled"
# Body: "Dear {{1}}, your fee for {{2}} has been fully settled."

ENABLED_TEMPLATES = (
    WELCOME_STUDENT,
    TIMETABLE_PUBLISHED,
    ATTENDANCE_ALERT,
    ATTENDANCE_MONTHLY_REPORT,
    ATTENDANCE_DEFAULTER,
    EXAM_SCHEDULE,
    EXAM_MARKS_VERIFIED,
    FEE_DUE_REMINDER,
)

ALL_TEMPLATES = (
    WELCOME_STUDENT,
    TIMETABLE_PUBLISHED,
    ATTENDANCE_ALERT,
    ATTENDANCE_MONTHLY_REPORT,
    ATTENDANCE_DEFAULTER,
    EXAM_SCHEDULE,
    EXAM_MARKS_VERIFIED,
    FEE_DUE_REMINDER,
    RESULT_PUBLISHED,
    ADMISSION_APPLICATION_SUBMITTED,
    DOCUMENT_STATUS,
    ASSIGNMENT_POSTED,
    ASSIGNMENT_EVALUATED,
    EVENT_ANNOUNCEMENT,
    FEE_ASSIGNED,
    FEE_PAYMENT_RECEIPT,
    FEE_SETTLED,
)
