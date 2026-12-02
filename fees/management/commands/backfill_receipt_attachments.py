import logging

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from fees.models import FeePayment
from fees.views import generate_fee_receipt_pdf
from notification.models import Notification

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Regenerate fee receipt PDFs and attach them to existing "
        "'Payment Received' notifications that have no attachment. "
        "Receipt notifications always get the one-page Student Copy"
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--resend",
            action="store_true",
            help="Also re-send email with the receipt (force). "
                 "Useful for recipients who only received the text before.",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Replace existing attachments too. Use this to convert "
                 "old two-page receipts to the one-page Student Copy.",
        )

    def handle(self, *args, **options):
        resend = options["resend"]
        force = options["force"]
        receipt_numbers = (
            FeePayment.objects.filter(status="successful")
            .exclude(receipt_number="")
            .values_list("receipt_number", flat=True)
            .distinct()
            .order_by("receipt_number")
        )

        attached = 0
        skipped = 0
        failed = 0

        for receipt_number in receipt_numbers:
            payment = (
                FeePayment.objects.filter(
                    receipt_number=receipt_number, status="successful"
                ).first()
            )
            if not payment:
                continue

            notifications = Notification.objects.filter(
                notification_type="fee",
                title=f"Payment Received: {receipt_number}",
            )
            pending = [n for n in notifications if force or not n.attachment]
            if not pending:
                skipped += len(notifications)
                continue

            pdf_bytes = None
            pdf_filename = ""
            try:
                pdf_bytes, pdf_filename = generate_fee_receipt_pdf(
                    payment, getattr(payment.student, "institution", None),
                    student_only=True,
                )
            except Exception as exc:
                failed += len(pending)
                self.stderr.write(f"PDF generation failed for {receipt_number}: {exc}")
                logger.exception("Backfill PDF generation failed for receipt %s", receipt_number)
                continue

            if not pdf_bytes:
                failed += len(pending)
                self.stderr.write(f"PDF generation returned no data for {receipt_number}")
                continue

            for notification in pending:
                try:
                    notification.attachment.save(
                        pdf_filename, ContentFile(pdf_bytes), save=True
                    )
                    notification.attachment_error = ""
                    notification.save(update_fields=["attachment", "attachment_error"])
                    attached += 1
                    self.stdout.write(
                        f"Attached receipt {receipt_number} to notification {notification.pk}"
                    )
                except Exception as exc:
                    notification.attachment_error = f"PDF saved to media failed: {exc}"
                    notification.save(update_fields=["attachment_error"])
                    failed += 1
                    self.stderr.write(
                        f"Media save failed for {receipt_number} "
                        f"(notification {notification.pk}): {exc}"
                    )
                    logger.exception(
                        "Backfill attachment save failed for receipt %s (notification %s)",
                        receipt_number, notification.pk,
                    )

                if resend:
                    self._resend(notification, pdf_bytes, pdf_filename)

        self.stdout.write(self.style.SUCCESS(
            f"Backfill complete: {attached} attached, {skipped} skipped, {failed} failed."
        ))

    def _resend(self, notification, pdf_bytes, pdf_filename):
        # Force re-send so recipients who already got the text-only message
        # also receive the document. Bypasses the exactly-once guards by design.
        try:
            from utils.email import send_email_notification

            send_email_notification(
                notification,
                force=True,
                attachment=(pdf_filename, pdf_bytes),
            )
            self.stdout.write(
                f"Forced re-send for notification {notification.pk}"
            )
        except Exception as exc:
            logger.exception("Backfill re-send failed for notification %s", notification.pk)
            self.stderr.write(
                f"Re-send failed for notification {notification.pk}: {exc}"
            )