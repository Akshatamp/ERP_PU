"""Scheduled monthly-attendance WhatsApp reports.

Intended to be run from cron, e.g. on the 1st of each month for the previous
month:

    python manage.py send_monthly_attendance --dry-run
    python manage.py send_monthly_attendance --month 9 --year 2025

Iterates every active institution, creates one notification per student with
their own attendance percentage for the month and auto-sends WhatsApp. Students
with no attendance recorded for the month are skipped. Use --dry-run first to
see the volume.
"""
import calendar
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from institution.models import Institution, set_current_institution, clear_institution
from student.models import Student
from academic.models import AcademicYear
from attendance.views import _month_stats_for_student, collapse_students_by_phone
from utils.messages import attendance_month_message
from utils.notify import (
    create_student_notification,
    notification_recipient_ids,
    run_parallel,
)


class Command(BaseCommand):
    help = "Send monthly attendance percentage reports over WhatsApp."

    def add_arguments(self, parser):
        parser.add_argument("--month", type=int, default=None,
                            help="Month number 1-12 (defaults to previous month).")
        parser.add_argument("--year", type=int, default=None,
                            help="Year (defaults to the previous month's year).")
        parser.add_argument("--section", type=int, default=None,
                            help="Limit to a section id.")
        parser.add_argument("--academic-year", type=int, default=None,
                            help="Limit to an academic year id.")
        parser.add_argument("--limit", type=int, default=0,
                            help="Cap the number of students processed (0 = all).")
        parser.add_argument("--dry-run", action="store_true",
                            help="List recipients without sending.")
        parser.add_argument("--force", action="store_true",
                            help="Re-send even if this month's report was already sent.")

    def handle(self, *args, **options):
        # Default to the previous month.
        today = timezone.localdate()
        first_of_month = today.replace(day=1)
        prev_month_last_day = first_of_month - timedelta(days=1)

        year = options["year"] or prev_month_last_day.year
        month = options["month"] or prev_month_last_day.month

        if not (1 <= month <= 12):
            self.stderr.write(self.style.ERROR("--month must be between 1 and 12."))
            return

        month_name = calendar.month_name[month]
        total_sent = 0
        total_failed = 0
        total_students = 0

        for institution in Institution.objects.filter(is_active=True):
            set_current_institution(institution)
            try:
                academic_year_id = options["academic_year"]
                if not academic_year_id:
                    current_year = AcademicYear.objects.filter(is_current=True).first()
                    if current_year:
                        academic_year_id = current_year.id

                students_qs = Student.objects.filter(is_active=True).exclude(user_id=None)
                if options["section"]:
                    students_qs = students_qs.filter(current_section_id=options["section"])
                students_qs = students_qs.distinct().order_by("id")

                if options["limit"]:
                    students_qs = students_qs[: options["limit"]]

                report_title = f"Attendance Report: {month_name} {year}"
                # Idempotency: a re-run on the same month skips students who
                # already received this report, unless --force is given.
                already_sent = set()
                if not options["force"]:
                    already_sent = notification_recipient_ids("attendance", report_title)

                kept = collapse_students_by_phone(list(students_qs))
                kept_user_ids = {s.user_id for s in kept if s.user_id}

                def make_job(student):
                    def job():
                        if not student.user_id or student.user_id not in kept_user_ids:
                            return {"skipped": True}
                        if student.user_id in already_sent:
                            return {"skipped": True}
                        stats = _month_stats_for_student(student, year, month, academic_year_id)
                        if not stats["total_classes"]:
                            return {"skipped": True}
                        name = student.user.get_full_name() or student.student_id
                        message = attendance_month_message(name, month_name, year, stats)
                        notification = create_student_notification(
                            student,
                            title=report_title,
                            message=message,
                            notification_type="attendance",
                            priority="medium",
                            whatsapp=True,
                            email=False,
                            whatsapp_template="attendance_monthly_report",
                            whatsapp_template_params=[name, month_name, str(year), str(stats.get("percentage", ""))],
                        )
                        if notification:
                            return {"sent": True, "id": notification.pk}
                        return {"failed": True}
                    return job

                count = 0
                if options["dry_run"]:
                    for student in kept:
                        if student.user_id in already_sent:
                            continue
                        stats = _month_stats_for_student(student, year, month, academic_year_id)
                        if not stats["total_classes"]:
                            continue
                        name = student.user.get_full_name() or student.student_id
                        count += 1
                        self.stdout.write(
                            f"  [dry-run] {student.student_id} {name}: {stats['percentage']}%"
                        )
                else:
                    for result in run_parallel(institution, [make_job(s) for s in kept]):
                        if not result:
                            continue
                        if result.get("sent"):
                            total_sent += 1
                            count += 1
                        elif result.get("failed"):
                            total_failed += 1
                            count += 1

                total_students += count
                self.stdout.write(
                    self.style.SUCCESS(
                        f"{institution.name}: {count} student(s) processed for {month_name} {year}"
                    )
                )
            finally:
                clear_institution()

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Students: {total_students}, WhatsApp sent: {total_sent}, failed: {total_failed}."
            )
        )
