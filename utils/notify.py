import logging

logger = logging.getLogger(__name__)


def send_whatsapp_auto(notification, attachment=None):
    """Best-effort guarded auto-send of a notification over WhatsApp.

    Exactly-once: the underlying send_notification_via_whatsapp claims
    whatsapp_sent_at and dedupe per-recipient, so duplicate triggers from
    different code paths never double-deliver. Never raises.

    ``attachment`` is an optional ``(file_bytes, filename)`` pair that, when
    given, bypasses the notification's FileField so a file generated in-memory
    (e.g. a fee receipt PDF) rides along even if the media disk write failed.
    """
    try:
        from utils.whatsapp import send_notification_via_whatsapp

        result = send_notification_via_whatsapp(notification, force=False, attachment=attachment)
        if not result.get("success"):
            logger.warning(
                "WhatsApp send for notification %s did not succeed: %s",
                notification.pk, result.get("error"),
            )
        return result
    except Exception:
        logger.exception("WhatsApp auto-send failed for notification %s", notification.pk)
        return {"success": False, "error": "whatsapp-auto-send-exception"}


def send_email_auto(notification, attachment=None, context=None, template_name=None):
    """Best-effort guarded auto-send of a notification over email.

    Exactly-once: the underlying send_email_notification claims email_sent_at
    and dedupes per-recipient. Never raises.

    ``attachment`` is an optional ``(filename, file_bytes)`` pair that, when
    given, bypasses the notification's FileField so a file generated in-memory
    (e.g. a fee receipt PDF) rides along even if the media disk write failed.
    ``context`` / ``template_name`` are forwarded to the email renderer.
    """
    try:
        from utils.email import send_email_notification

        result = send_email_notification(
            notification,
            force=False,
            attachment=attachment,
            context=context,
            template_name=template_name,
        )
        if not result.get("success"):
            logger.warning(
                "Email send for notification %s did not succeed: %s",
                notification.pk, result.get("error"),
            )
        return result
    except Exception:
        logger.exception("Email auto-send failed for notification %s", notification.pk)
        return {"success": False, "error": "email-auto-send-exception"}


def resend_whatsapp_forced(notification, attachment=None):
    """Force a WhatsApp re-send to every recipient (button-driven).

    Bypasses the exactly-once guards so an admin re-sending a failed or
    missed notification reaches all recipients again. Never raises.
    """
    try:
        from utils.whatsapp import send_notification_via_whatsapp

        return send_notification_via_whatsapp(notification, force=True, attachment=attachment)
    except Exception:
        logger.exception("WhatsApp forced send failed for notification %s", notification.pk)
        return {"success": False, "error": "whatsapp-forced-send-exception"}