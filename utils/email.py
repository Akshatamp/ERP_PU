import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger(__name__)

# Map each Notification.notification_type to a dedicated HTML email template.
# Anything not listed falls back to the generic general email template.
EMAIL_TEMPLATES = {
    "announcement": "emails/announcement_email.html",
    "exam": "emails/examination_email.html",
    "fee": "emails/fee_email.html",
    "attendance": "emails/attendance_email.html",
    "result": "emails/result_email.html",
    "leave": "emails/leave_email.html",
    "timetable": "emails/timetable_email.html",
    "assignment": "emails/assignment_email.html",
    "emergency": "emails/emergency_email.html",
    "event": "emails/event_email.html",
    "general": "emails/general_email.html",
}
DEFAULT_EMAIL_TEMPLATE = "emails/general_email.html"

TYPE_LABELS = {
    "announcement": "Announcement",
    "exam": "Examination",
    "fee": "Fees",
    "attendance": "Attendance",
    "result": "Results",
    "leave": "Leave",
    "timetable": "Timetable",
    "assignment": "Assignment",
    "general": "General",
    "emergency": "Emergency",
    "event": "Event",
}

PRIORITY_LABELS = {
    "low": "Low",
    "medium": "Medium",
    "high": "High",
    "urgent": "Urgent",
}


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


def _absolute_url(path):
    """Resolve a site-relative path against SITE_URL for email links/images."""
    if not path:
        return ""
    if path.startswith(("http://", "https://", "//")):
        return path
    site_url = getattr(settings, "SITE_URL", "").rstrip("/")
    if not site_url:
        return ""
    return f"{site_url}/{path.lstrip('/')}"


def _default_brand_name():
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "PUC ERP <no-reply@puc.edu>")
    if "<" in from_email:
        name = from_email.split("<")[0].strip()
        if name:
            return name
    return "PUC ERP"


def _institution_context(institution):
    """Flatten an Institution into the branding variables the templates use."""
    name = (institution.name if institution else "") or ""
    logo_url = ""
    if institution is not None:
        try:
            if institution.logo:
                logo_url = _absolute_url(institution.logo.url)
        except Exception:
            logo_url = ""
    return {
        "brand_name": name or _default_brand_name(),
        "institution_name": name,
        "institution_short_name": (institution.short_name if institution else "") or "",
        "institution_address": (institution.address if institution else "") or "",
        "institution_email": (institution.email if institution else "") or "",
        "institution_logo_url": logo_url,
    }


def _base_context(subject="", title="", message="", **extra):
    """Defaults shared by every email template."""
    site_url = getattr(settings, "SITE_URL", "").rstrip("/")
    context = {
        "subject": subject,
        "title": title,
        "message": message,
        "notification_type": "general",
        "notification_type_label": "General",
        "priority": "medium",
        "priority_label": "Medium",
        "sent_at": None,
        "portal_url": site_url,
        "cta_url": site_url,
        "cta_label": "View in Portal",
        "section_label": "",
        "context_rows": [],
        "brand_name": _default_brand_name(),
        "institution_name": "",
        "institution_short_name": "",
        "institution_address": "",
        "institution_email": "",
        "institution_logo_url": "",
        "year": timezone.now().year,
    }
    context.update(extra)
    return context


def context_rows(rows=None, **fields):
    """Build the list of {key, value} pairs templates render as info rows.

    Accepts a dict of label -> value (labels may contain spaces/dots) and/or
    keyword arguments: context_rows({"Application No.": num}, Student=name).
    Empty values are dropped so templates never render blank rows.
    """
    items = []
    if rows:
        items.extend(rows.items())
    items.extend(fields.items())
    return [
        {"key": key, "value": value}
        for key, value in items
        if value is not None and value != ""
    ]


def render_notification_email(notification, context=None, template_name=None):
    """Render the branded HTML body for a Notification using its per-type template."""
    template_name = template_name or EMAIL_TEMPLATES.get(
        notification.notification_type, DEFAULT_EMAIL_TEMPLATE
    )
    data = _base_context(
        subject=notification.title,
        title=notification.title,
        message=notification.message,
        notification_type=notification.notification_type,
        notification_type_label=TYPE_LABELS.get(
            notification.notification_type, notification.notification_type.capitalize()
        ),
        priority=notification.priority,
        priority_label=PRIORITY_LABELS.get(
            notification.priority, notification.priority.capitalize()
        ),
        sent_at=notification.sent_at or notification.created_at or timezone.now(),
    )
    data.update(_institution_context(getattr(notification, "institution", None)))
    if context:
        data.update(context)
    try:
        return render_to_string(template_name, data)
    except Exception as exc:
        logger.error(
            "Failed to render email template %s for notification %s: %s",
            template_name, getattr(notification, "id", None), exc,
        )
        return None


def send_email_message(to_email, subject, body, html=None, attachments=None):
    """Send an email with a plain-text part plus an optional HTML alternative.

    ``html`` is the branded HTML body; ``attachments`` is an optional list of
    ``(filename, bytes, mime_type)``.
    """
    if not _is_configured():
        return {"success": False, "error": "Email is not configured"}
    if not to_email:
        return {"success": False, "error": "Missing recipient email"}
    safe_to = to_email if isinstance(to_email, (list, tuple)) else [to_email]
    try:
        message = EmailMultiAlternatives(
            subject=subject,
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=list(safe_to),
        )
        if html:
            message.attach_alternative(html, "text/html")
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


def send_email_notification(notification, force=False, attachment=None, context=None, template_name=None):
    """
    Send a notification to all resolved recipients over email.

    Recipients are resolved with the same target rules used for in-app and
    WhatsApp notifications (see utils.whatsapp.resolve_notification_users).
    Every attempt is logged to the EmailMessage table for visibility.

    Auto-sends are exactly-once: the notification's ``email_sent_at`` is
    claimed before any fan-out and recipients who already have a successful
    EmailMessage row are skipped. Button-driven re-sends pass ``force=True``
    to bypass both guards and email every recipient again.

    The email body is rendered from the per-type HTML template (see
    EMAIL_TEMPLATES). ``context`` can carry extra template values
    (context_rows, cta_label, ...) and ``template_name`` overrides the
    per-type lookup; when the HTML render fails the email still goes out
    with the plain-text body.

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

    if not NotificationModel._base_manager.filter(pk=notification.pk).exists():
        logger.warning("Notification %s no longer exists; skipping email send", notification.pk)
        return {"success": False, "error": "Notification no longer exists"}

    if not force:
        claimed = NotificationModel._base_manager.filter(
            pk=notification.pk, email_sent_at__isnull=True
        ).update(email_sent_at=timezone.now())
        if not claimed:
            return {"success": True, "skipped": True, "total": 0, "sent": 0,
                    "details": [], "error": "", "message": "already-sent"}

    recipients = resolve_notification_users(notification)
    subject = notification.title
    body = f"{notification.title}\n\n{notification.message}"

    # Render the branded HTML alternative once (plain text is always kept).
    html = render_notification_email(
        notification, context=context, template_name=template_name
    )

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
        result = send_email_message(email, subject, body, html=html, attachments=attachments)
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


def send_email_text(to_email, subject, body, template_name=None, context=None):
    """Best-effort direct email send to an external address. Never raises.

    Used for public flows (e.g. admissions applicants) who have no account yet.
    ``template_name`` renders a branded HTML alternative (skipped silently if
    the render fails); ``context`` can carry extra values (institution,
    context_rows, cta_label, ...) for the template.
    """
    try:
        if not to_email:
            return {"success": False, "error": "Missing recipient email"}
        html = None
        if template_name:
            institution = (context or {}).get("institution")
            data = _base_context(subject=subject, title=subject, message=body)
            data.update(_institution_context(institution))
            if context:
                data.update({k: v for k, v in context.items() if k != "institution"})
            try:
                html = render_to_string(template_name, data)
            except Exception as exc:
                logger.warning(
                    "Failed to render email template %s to %s: %s",
                    template_name, to_email, exc,
                )
                html = None
        return send_email_message(to_email, subject, body, html=html)
    except Exception as exc:
        logger.exception("Email text send failed to %s", to_email)
        return {"success": False, "error": str(exc)}