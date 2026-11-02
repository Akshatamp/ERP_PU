from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.db.models import Sum
from django.utils import timezone
import logging

from .models import FeePayment, FeeRefund, FeeAssignment

logger = logging.getLogger(__name__)

# Snapshots of the previous financial state of a FeeAssignment before a save,
# keyed by pk, so post_save can tell a genuine re-assign from a routine
# status flip (e.g. the payment signal marking an assignment paid).
_FEE_ASSIGNMENT_SNAPSHOTS = {}

# Maps FeePayment pk -> Notification pk for the "Payment Received" receipt
# notification Scenario A creates. The fee collection view reads this (and pops
# the entry) so its create-response can expose a notification_id for the
# button-driven WhatsApp send.
_PAYMENT_NOTIFICATION_IDS = {}


def _inr(amount):
    """Format a decimal amount as Indian rupee text, e.g. ₹25,000."""
    try:
        num = int(round(float(amount)))
    except (TypeError, ValueError):
        return f"₹{amount}"
    s = str(abs(num))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        return f"₹{','.join(groups)},{tail}"
    return f"₹{s}"


def _send_whatsapp_for_notification(notification, attachment=None):
    """Best-effort auto-send of a notification over WhatsApp. Never raises."""
    from utils.notify import send_whatsapp_auto
    return send_whatsapp_auto(notification, attachment=attachment)


def _send_email_for_notification(notification, attachment=None, **kwargs):
    """Best-effort auto-send of a notification over email. Never raises."""
    from utils.notify import send_email_auto
    return send_email_auto(notification, attachment=attachment, **kwargs)


def _fee_component_label(fee_structure):
    """Human label for a fee structure, e.g. 'TUITION - Year 1'."""
    if not fee_structure:
        return "fee"
    try:
        code = fee_structure.fee_component.code if fee_structure.fee_component else ""
    except Exception:
        code = ""
    year = fee_structure.year_number or ""
    label = code or "fee"
    if year:
        label = f"{label} - Year {year}"
    return label


@receiver(pre_save, sender=FeeAssignment)
def capture_fee_assignment_snapshot(sender, instance, **kwargs):
    """Capture the previous financial state so post_save can detect re-assigns."""
    if not instance.pk:
        return
    try:
        previous = FeeAssignment.objects.get(pk=instance.pk)
        _FEE_ASSIGNMENT_SNAPSHOTS[instance.pk] = (
            previous.amount,
            previous.original_amount,
            previous.concession_amount,
            previous.concession_reason,
            previous.due_date,
        )
    except FeeAssignment.DoesNotExist:
        pass


@receiver(post_save, sender=FeeAssignment)
def notify_fee_assignment_assigned(sender, instance, created, **kwargs):
    """
    Notify the student + finance roles when fees are assigned or re-assigned.

    Fires on every creation (single, bulk, carry-forward) and on re-assigns
    that actually change the financial terms. Status-only saves (e.g. the
    payment signal marking an assignment paid) never trigger a notification.
    """
    try:
        from notification.models import Notification

        student = instance.student
        if not student or not student.user_id:
            return

        label = _fee_component_label(instance.fee_structure)
        due_text = instance.due_date.strftime("%d %b %Y") if instance.due_date else "not set"
        student_name = student.user.get_full_name() if student.user else student.student_id

        previous = _FEE_ASSIGNMENT_SNAPSHOTS.pop(instance.pk, None) if not created else None

        if created:
            title = f"Fee Assigned: {label}"
            message = (
                f"Fee of {_inr(instance.amount)} for {label} has been assigned "
                f"to {student_name}. Due date: {due_text}."
            )
        elif previous is not None:
            old_amount, old_original, old_concession, old_reason, old_due = previous
            financial_changed = (
                old_amount != instance.amount
                or old_original != instance.original_amount
                or old_concession != instance.concession_amount
                or old_reason != instance.concession_reason
                or old_due != instance.due_date
            )
            if not financial_changed:
                return
            title = f"Fee Updated: {label}"
            message = (
                f"Fee for {label} assigned to {student_name} was updated "
                f"from {_inr(old_amount)} to {_inr(instance.amount)}. "
                f"Due date: {due_text}."
            )
        else:
            return

        notification = Notification.objects.create(
            title=title,
            message=message,
            notification_type='fee',
            priority='medium',
            sent_by=instance.assigned_by,
            target_users=[student.user_id],
            target_roles=['super_admin', 'admin_staff', 'accountant'],
            sent_at=timezone.now(),
        )
        # Send fee_assigned template via WhatsApp
        try:
            from utils.whatsapp import send_whatsapp_template, get_user_phone
            phone = get_user_phone(student.user)
            if phone:
                send_whatsapp_template(
                    phone=phone,
                    template_name='fee_assigned',
                    params=[
                        student_name or student.student_id,
                        _inr(instance.amount),
                        label,
                        due_text,
                    ],
                )
        except Exception:
            logger.exception('Fee assignment WhatsApp template send failed for %s', instance.pk)
        from utils.email import context_rows
        _send_email_for_notification(
            notification,
            context={
                "institution": student.institution,
                "context_rows": context_rows({
                    "Student": student_name,
                    "Fee": label,
                    "Amount": _inr(instance.amount),
                    "Due Date": due_text,
                }),
            },
        )
    except Exception:
        logger.exception("Fee assignment notification failed for assignment %s", instance.pk)


@receiver(post_save, sender=FeePayment)
def update_fee_assignment_status_on_payment(sender, instance, created, **kwargs):
    """
    Automatically update FeeAssignment status when a payment is created or updated.
    """
    if not created or instance.status != 'successful':
        return

    assignment = instance.fee_assignment
    if not assignment:
        return

    # Scenario A: notify the student of a successful payment receipt
    try:
        from notification.models import Notification
        from utils.email import context_rows
        student = assignment.student
        if student and student.user_id:
            notification = Notification.objects.create(
                title=f"Payment Received: {instance.receipt_number}",
                message=(
                    f"Payment of {_inr(instance.amount_paid)} received. "
                    f"Receipt: {instance.receipt_number}. "
                    f"Balance: {_inr(assignment.remaining_balance)}."
                ),
                notification_type='fee',
                priority='medium',
                sent_by=instance.collected_by,
                target_users=[student.user_id],
                sent_at=timezone.now(),
            )

            # Attach the receipt PDF so the student can download it from the
            # in-app notification, and it rides along on Email + WhatsApp too.
            # The PDF bytes are kept in-memory and handed directly to the
            # senders below, so a media-dir write failure on the host (e.g. a
            # cPanel/Passenger permissions problem) can no longer silently drop
            # the receipt from every channel; any such failure is recorded on
            # the notification instead of being swallowed.
            pdf_bytes = None
            pdf_filename = None
            attachment_error = ""
            try:
                from fees.views import generate_fee_receipt_pdf
                pdf_bytes, pdf_filename = generate_fee_receipt_pdf(instance, student.institution)
            except Exception as exc:
                attachment_error = f"PDF generation failed: {exc}"
                logger.exception("Receipt PDF generation failed for payment %s", instance.pk)
            if pdf_bytes:
                try:
                    from django.core.files.base import ContentFile
                    notification.attachment.save(pdf_filename, ContentFile(pdf_bytes), save=True)
                except Exception as exc:
                    attachment_error = f"PDF saved to media failed: {exc}"
                    logger.exception("Receipt PDF media save failed for payment %s", instance.pk)
            if attachment_error:
                notification.attachment_error = attachment_error
                notification.save(update_fields=['attachment_error'])

            # The receipt rides along on Email + WhatsApp automatically (the
            # generated bytes bypass the media FileField so it survives even if
            # the disk write failed). The exactly-once guard in
            # utils/whatsapp.py prevents duplicate sends; the fee collection UI
            # "Send WhatsApp Receipt" button force re-sends via
            # NotificationWhatsAppSendView if needed.
            # Send fee_payment_receipt template via WhatsApp
            try:
                from utils.whatsapp import send_whatsapp_template, get_user_phone, _upload_media, _media_kind
                phone = get_user_phone(student.user)
                if phone:
                    header_media_id = None
                    if pdf_bytes and pdf_filename:
                        try:
                            media_kind, media_mime = _media_kind(pdf_filename)
                            upload = _upload_media(pdf_bytes, pdf_filename, media_mime)
                            if upload.get('success'):
                                header_media_id = upload['media_id']
                        except Exception:
                            logger.exception('Failed to upload receipt PDF for WhatsApp')
                    send_whatsapp_template(
                        phone=phone,
                        template_name='fee_payment_receipt',
                        params=[
                            _inr(instance.amount_paid),
                            instance.receipt_number,
                            _inr(assignment.remaining_balance),
                        ],
                        header_media_id=header_media_id,
                    )
            except Exception:
                logger.exception('Fee payment receipt WhatsApp template send failed for %s', instance.pk)
            _send_email_for_notification(
                notification,
                attachment=(pdf_filename, pdf_bytes) if pdf_bytes else None,
                template_name="emails/payment_receipt_email.html",
                context={
                    "institution": student.institution,
                    "context_rows": context_rows({
                        "Receipt No.": instance.receipt_number,
                        "Amount Paid": _inr(instance.amount_paid),
                        "Outstanding Balance": _inr(assignment.remaining_balance),
                    }),
                },
            )
            _PAYMENT_NOTIFICATION_IDS[instance.pk] = notification.pk
    except Exception:
        logger.exception("Payment receipt notification failed for payment %s", instance.pk)

    # Capture previous status before recalculating so we can detect the
    # pending -> paid transition (and avoid duplicate "settled" alerts).
    previous_status = assignment.status

    # Calculate total paid amount
    total_paid = assignment.payments.filter(status='successful').aggregate(
        total=Sum('amount_paid')
    )['total'] or 0

    # Update assignment status based on payment
    if total_paid >= assignment.amount:
        assignment.status = 'paid'
    elif total_paid > 0:
        assignment.status = 'partially_paid'
    else:
        assignment.status = 'pending'

    assignment.save(update_fields=['status'])

# Scenario B: notify the student + finance admins when fully settled
    if assignment.status == 'paid' and previous_status != 'paid':
        try:
            from notification.models import Notification
            student = assignment.student
            target_user_ids = [student.user_id] if student and student.user_id else []
            year_label = ""
            if assignment.fee_structure and assignment.fee_structure.academic_year:
                year_label = str(assignment.fee_structure.academic_year.year)
            from utils.whatsapp import get_whatsapp_template
            tmpl = get_whatsapp_template('fee_settled')
            student_name = student.user.get_full_name() if student and student.user else ''
            notification = Notification.objects.create(
                title=f"Fee Settled{f' {year_label}' if year_label else ''}",
                message=(
                    f"Fee due{f' for {year_label}' if year_label else ''} fully settled. "
                    "No outstanding balance."
                ),
                notification_type='fee',
                priority='medium',
                sent_by=instance.collected_by,
                target_users=target_user_ids,
                target_roles=['super_admin', 'admin_staff'],
                sent_at=timezone.now(),
            )
            # Send fee_settled template via WhatsApp
            try:
                from utils.whatsapp import send_whatsapp_template, get_user_phone
                phone = get_user_phone(student.user)
                if phone:
                    send_whatsapp_template(
                        phone=phone,
                        template_name='fee_settled',
                        params=[
                            student_name or student.student_id,
                            year_label or 'Academic Year 2026-27',
                        ],
                    )
            except Exception:
                logger.exception('Fee settled WhatsApp template send failed for %s', assignment.pk)
            _send_email_for_notification(notification)
        except Exception:
            logger.exception("Fee settled notification failed for assignment %s", assignment.pk)


@receiver(post_save, sender=FeeRefund)
def update_payment_status_on_refund_processed(sender, instance, created, **kwargs):
    """
    Automatically update FeePayment and FeeAssignment when a refund is processed.
    This ensures data consistency across the payment chain.
    """
    # Only act on processed refunds
    if instance.status != 'processed':
        return

    fee_payment = instance.fee_payment
    if not fee_payment:
        return

    # Calculate total refunds for this payment
    total_refunded = fee_payment.refunds.filter(status='processed').aggregate(
        total=Sum('refund_amount')
    )['total'] or 0

    # Update payment status if fully refunded
    if total_refunded >= fee_payment.amount_paid:
        fee_payment.status = 'refunded'
        fee_payment.save(update_fields=['status'])

        # Update the fee assignment
        assignment = fee_payment.fee_assignment
        if assignment:
            # Recalculate paid amount for the assignment
            paid_amount = assignment.payments.filter(status='successful').aggregate(
                total=Sum('amount_paid')
            )['total'] or 0

            # Update assignment status
            if paid_amount <= 0:
                assignment.status = 'refunded'
            elif paid_amount < assignment.amount:
                assignment.status = 'partially_paid'
            else:
                assignment.status = 'paid'

            assignment.save(update_fields=['status'])


@receiver(pre_save, sender=FeePayment)
def prevent_payment_modification_for_refunded(sender, instance, **kwargs):
    """
    Prevent modification of payments that have been refunded.
    """
    if instance.pk:
        try:
            old_instance = FeePayment.objects.get(pk=instance.pk)
            # If payment was refunded, prevent status changes back to successful
            if old_instance.status == 'refunded' and instance.status == 'successful':
                raise ValueError("Cannot modify a refunded payment back to successful status. Create a new payment instead.")
        except FeePayment.DoesNotExist:
            pass
