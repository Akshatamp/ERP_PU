"""Scheduled pending-fee reminders.

Intended to be run from cron, e.g. weekly:

    python manage.py send_fee_reminders --dry-run
    python manage.py send_fee_reminders --section 12

Iterates every active institution, creates one notification per student with
pending fees (listing the total outstanding), and sends the approved
``fee_due_reminder`` WhatsApp template to each student (one of the three
approved fee-reminder triggers, alongside the single and bulk portal
buttons). Use --dry-run first to see the volume.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from institution.models import Institution, set_current_institution, clear_institution
from notification.models import Notification
from student.models import Student
from fees.models import FeeAssignment
from fees.views import _pending_fee_summary, _inr
from utils.messages import fee_pending_message
from utils.notify import notification_recipient_ids, run_parallel

REMINDER_TITLE = "Pending Fees Reminder"


class Command(BaseCommand):
    help = "Send pending-fee reminders to students with open balances."

    def add_arguments(self, parser):
        parser.add_argument("--section", type=int, default=None,
                            help="Limit to a section id.")
        parser.add_argument("--academic-year", type=int, default=None,
                            help="Limit to an academic year id.")
        parser.add_argument("--limit", type=int, default=0,
                            help="Cap the number of students processed (0 = all).")
        parser.add_argument("--cooldown-days", type=int, default=7,
                            help="Skip students reminded within this many days (default 7).")
        parser.add_argument("--force", action="store_true",
                            help="Ignore the cooldown and remind everyone again.")
        parser.add_argument("--dry-run", action="store_true",
                            help="List recipients without sending.")

    def handle(self, *args, **options):
        total_sent = 0
        total_failed = 0
        total_students = 0
        total_skipped = 0
        current_year = timezone.now().year
        cutoff = timezone.now() - timedelta(days=max(0, options["cooldown_days"]))

        for institution in Institution.objects.filter(is_active=True):
            set_current_institution(institution)
            try:
                recently_reminded = set()
                if not options["force"]:
                    recently_reminded = notification_recipient_ids(
                        "fee", REMINDER_TITLE, since=cutoff
                    )

                students_qs = Student.objects.filter(is_active=True).exclude(user_id=None)
                if options["section"]:
                    students_qs = students_qs.filter(current_section_id=options["section"])
                if options["academic_year"]:
                    students_qs = students_qs.filter(academic_year_id=options["academic_year"])
                students_qs = students_qs.filter(
                    fee_assignments__status__in=["pending", "partially_paid"]
                ).distinct().order_by("id")

                if options["limit"]:
                    students_qs = students_qs[: options["limit"]]

                def make_job(student):
                    def job():
                        if student.user_id in recently_reminded:
                            return {"skipped": True}
                        line_items, total_remaining, truncated, open_count = _pending_fee_summary(student)
                        if open_count == 0:
                            return {"no_pending": True}
                        name = student.user.get_full_name() or student.student_id
                        message = fee_pending_message(name, line_items, total_remaining, truncated=truncated)
                        notification = Notification.objects.create(
                            title=REMINDER_TITLE,
                            message=message,
                            notification_type="fee",
                            priority="high",
                            target_users=[student.user_id],
                            target_roles=["super_admin", "admin_staff", "accountant"],
                            whatsapp_audience="target_users_only",
                            sent_at=timezone.now(),
                        )

                        # fee_due_reminder template: "Dear {{1}}, a reminder
                        # that your fee of {{2}} is due on {{3}}."
                        earliest_due = FeeAssignment.objects.filter(
                            student=student, status__in=["pending", "partially_paid"]
                        ).order_by("due_date").first()
                        due_label = (
                            earliest_due.due_date.strftime("%d %b %Y")
                            if earliest_due and earliest_due.due_date else "soon"
                        )
                        whatsapp_sent = 0
                        try:
                            from utils.whatsapp import send_notification_via_whatsapp
                            from utils.whatsapp_templates import FEE_DUE_REMINDER
                            whatsapp_result = send_notification_via_whatsapp(
                                notification, force=True,
                                template_name=FEE_DUE_REMINDER,
                                template_params=[name, _inr(total_remaining), due_label],
                            )
                            if not whatsapp_result.get("success"):
                                self.stderr.write(
                                    f"Fee reminder WhatsApp for student {student.student_id} "
                                    f"did not succeed: {whatsapp_result.get('error')}"
                                )
                            else:
                                whatsapp_sent = whatsapp_result.get("sent", 0)
                        except Exception:
                            self.stderr.write(
                                f"Fee reminder WhatsApp failed for student {student.student_id}"
                            )
                        return {"success": True, "sent": whatsapp_sent}
                    return job

                count = 0
                skipped = 0
                if options["dry_run"]:
                    for student in students_qs:
                        if student.user_id in recently_reminded:
                            skipped += 1
                            continue
                        line_items, total_remaining, truncated, open_count = _pending_fee_summary(student)
                        if open_count == 0:
                            continue
                        name = student.user.get_full_name() or student.student_id
                        count += 1
                        self.stdout.write(
                            f"  [dry-run] {student.student_id} {name}: {_inr(total_remaining)}"
                        )
                else:
                    for result in run_parallel(institution, [make_job(s) for s in students_qs]):
                        if not result:
                            total_failed += 1
                            continue
                        if result.get("skipped"):
                            skipped += 1
                            continue
                        if result.get("no_pending"):
                            continue
                        count += 1
                        total_sent += result.get("sent", 0)

                total_students += count
                total_skipped += skipped
                self.stdout.write(
                    self.style.SUCCESS(
                        f"{institution.name}: {count} student(s) with pending fees"
                        + (f" ({skipped} skipped, reminded recently)" if skipped else "")
                    )
                )
            finally:
                clear_institution()

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Students: {total_students}, reminders sent: {total_sent}, "
                f"failed: {total_failed}, skipped (recent): {total_skipped}."
            )
        )
