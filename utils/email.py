import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

logger = logging.getLogger(__name__)


def _is_configured():
    backend = getattr(settings, "EMAIL_BACKEND", "")
    # Console backend is a safe dev default: mail is not lost, just printed.
    if backend and "console" in backend:
        return True
    if not getattr(settings, "EMAIL_HOST", ""):
        logger.warning("EMAIL_HOST is not configured; email sending disabled.")
        return False
    if not getattr(settings, "EMAIL_HOST_USER", ""):
        logger.warning("EMAIL_HOST_USER is not configured; email sending disabled.")
        return False
    return True


def send_email_message(to_email, subject, body, attachments=None):
    """Send a plain-text email via Django's configured SMTP backend.

    ``attachments`` is an optional list of ``(filename, bytes, mime_type)``.
    """
    if not _is_configured():
        return {"success": False, "error": "Email is not configured"}
    if not to_email:
        return {"success": False, "error": "Missing recipient email"}
    safe_to = to_email if isinstance(to_email, (list, tuple)) else [to_email]
    try:
        message = EmailMessage(
            subject=subject,
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=list(safe_to),
        )
        for attachment in (attachments or []):
            name, data, mime_type = attachment
            message.attach(filename=name, content=data, mimetype=mime_type or "application/octet-stream")
        sent_count = message.send(fail_silently=False)
        return {"success": sent_count > 0, "status": "sent" if sent_count > 0 else "failed"}
    except Exception as exc:
        logger.error("Email send failed to %s: %s", to_email, exc)
        return {"success": False, "error": str(exc)}


def get_user_email(user):
    """Best-effort email resolution for a recipient.

    Uses the account email first; for students whose account has no email,
    falls back to the parent info father email.
    """
    account_email = getattr(user, "email", "") or ""
    if account_email.strip():
        return account_email.strip()

    student = getattr(user, "student_profile", None)
    if student is not None:
        parent_info = getattr(student, "parent_info", None)
        if parent_info is not None:
            for field in ("father_email",):
                value = getattr(parent_info, field, "") or ""
                if value.strip():
                    return value.strip()

    return None


def send_email_notification(notification, force=False, attachment=None):
    """
    Send a notification to all resolved recipients over email.

    Recipients are resolved with the same target rules used for in-app and
    WhatsApp notifications (see utils.whatsapp.resolve_notification_users).
    Every attempt is logged to the EmailMessage table for visibility.

    Auto-sends are exactly-once: the notification's ``email_sent_at`` is
    claimed before any fan-out and recipients who already have a successful
    EmailMessage row are skipped. Button-driven re-sends pass ``force=True``
    to bypass both guards and email every recipient again.

    ``attachment`` is an optional ``(filename, file_bytes)`` pair to attach,
    bypassing the notification's FileField. This lets callers that generate a
    file in-memory (e.g. the fee receipt PDF) carry it on the email even when
    the media disk write failed on the host, so a media-dir permission/disk
    failure can no longer silently strip the receipt. When ``None``, the
    notification's ``attachment`` FileField is used (if any).
    """
    if not getattr(settings, "EMAIL_AUTO_SEND", True):
        return {"success": False, "error": "Email auto-send is disabled"}
    if not _is_configured():
        return {"success": False, "error": "Email is not configured"}

    if not notification.pk:
        logger.warning("Notification has no id (deleted or unsaved); skipping email send")
        return {"success": False, "error": "Notification no longer exists"}

    from notification.models import Notification as NotificationModel
    from notification.models import EmailMessage
    from utils.whatsapp import resolve_notification_users

    if not NotificationModel.objects.filter(pk=notification.pk).exists():
        logger.warning("Notification %s no longer exists; skipping email send", notification.pk)
        return {"success": False, "error": "Notification no longer exists"}

    if not force:
        claimed = NotificationModel.objects.filter(
            pk=notification.pk, email_sent_at__isnull=True
        ).update(email_sent_at=timezone.now())
        if not claimed:
            return {"success": True, "skipped": True, "total": 0, "sent": 0,
                    "details": [], "error": "", "message": "already-sent"}

    recipients = resolve_notification_users(notification)
    subject = notification.title
    body = f"{notification.title}\n\n{notification.message}"

    # Resolve an attachment from the notification's FileField (if any), so a
    # single code path attaches files (e.g. receipt PDFs) automatically.
    # An in-memory ``attachment`` overrides the stored FileField so generated
    # files ride along even if the media disk write failed on the host.
    attachments = None
    if attachment:
        filename, data = attachment
        attachments = [(filename, data, "application/pdf")]
    else:
        attachment_field = getattr(notification, "attachment", None)
        if attachment_field:
            try:
                with attachment_field.open("rb") as fh:
                    data = fh.read()
                filename = attachment_field.name.rsplit("/", 1)[-1]
                attachments = [(filename, data, "application/pdf")]
            except Exception as exc:
                logger.error("Failed to load attachment for notification %s: %s", notification.id, exc)

    if not recipients:
        # Persist a failed log row so silent drops are visible to admins.
        try:
            EmailMessage.objects.create(
                notification=notification,
                recipient=None,
                email="",
                subject=subject,
                message_body=body,
                status="failed",
                error_detail="No recipients resolved for this notification",
            )
        except Exception as exc:
            logger.error("Failed to log email failure for notification %s: %s", notification.id, exc)
        return {"success": False, "error": "No recipients resolved for this notification"}

    if not force:
        already_sent = set(
            EmailMessage.objects.filter(
                notification_id=notification.pk,
                recipient_id__isnull=False,
                status__in=["sent", "delivered"],
            ).values_list("recipient_id", flat=True)
        )
        recipients = [u for u in recipients if u.id not in already_sent]
        if not recipients:
            return {"success": True, "skipped": True, "total": 0, "sent": 0,
                    "details": [], "error": "", "message": "already-sent"}

    results = []

    for user in recipients:
        email = get_user_email(user)
        if not email:
            results.append(
                {"user_id": user.id, "email": "", "success": False, "error": "No email on user profile"}
            )
            continue
        result = send_email_message(email, subject, body, attachments=attachments)
        try:
            EmailMessage.objects.create(
                notification=notification,
                recipient=user,
                email=email,
                subject=subject,
                message_body=body,
                status=result.get("status") or ("sent" if result["success"] else "failed"),
                error_detail=result.get("error") or "",
            )
        except Exception as exc:
            logger.error(
                "Failed to log email message for notification %s, user %s: %s",
                notification.id, user.id, exc,
            )
        results.append({"user_id": user.id, "email": email, **result})

    successes = sum(1 for r in results if r.get("success"))
    return {"success": True, "total": len(results), "sent": successes, "details": results}


def send_email_text(to_email, subject, body):
    """Best-effort direct email send to an external address. Never raises.

    Used for public flows (e.g. admissions applicants) who have no account yet.
    """
    try:
        if to_email:
            return send_email_message(to_email, subject, body)
        return {"success": False, "error": "Missing recipient email"}
    except Exception as exc:
        logger.exception("Email text send failed to %s", to_email)
        return {"success": False, "error": str(exc)}