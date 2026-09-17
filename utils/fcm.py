"""FCM push fan-out for notifications — mirrors `utils/whatsapp.py`.

`send_notification_via_fcm(notification)` resolves the recipient list with
`resolve_notification_users()` (same targeting as WhatsApp and the in-app
list) and multicasts a push to each recipient's registered device tokens.

Credentials come from the `FIREBASE_SERVICE_ACCOUNT_JSON` env var (a path
to the service-account file). When it is unset the module is a no-op, so
local dev is unaffected.
"""
import logging
import os

logger = logging.getLogger(__name__)

_app = None
_init_tried = False


def _get_firebase_app():
    """Lazily initialize the default firebase_admin app. Returns None when
    credentials are not configured (or initialization failed)."""
    global _app, _init_tried
    if _app is not None:
        return _app
    if _init_tried:
        return None
    _init_tried = True

    creds_path = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", "")
    if not creds_path:
        logger.info("FCM disabled: FIREBASE_SERVICE_ACCOUNT_JSON is not set.")
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials

        _app = firebase_admin.initialize_app(credentials.Certificate(creds_path))
        logger.info("FCM initialized.")
    except Exception:
        logger.exception("FCM initialization failed — push disabled.")
        return None
    return _app


def send_notification_via_fcm(notification):
    """Send `notification` as a push to all resolved recipients' devices.

    Returns {"success": bool, "sent": int, "failed": int, "error": str?}.
    Best-effort like the WhatsApp path — callers must not rely on delivery.
    """
    app = _get_firebase_app()
    if app is None:
        return {"success": False, "sent": 0, "failed": 0,
                "error": "FCM not configured"}

    try:
        from firebase_admin import messaging

        from .models import DeviceToken
        from utils.whatsapp import resolve_notification_users

        users = resolve_notification_users(notification)
        tokens = list(
            DeviceToken.objects.filter(user__in=users, is_active=True)
            .values_list("token", flat=True)
        )
        if not tokens:
            return {"success": True, "sent": 0, "failed": 0}

        sent = failed = 0
        # send_each_for_multicast accepts up to 500 tokens per call.
        for i in range(0, len(tokens), 500):
            chunk = tokens[i : i + 500]
            message = messaging.MulticastMessage(
                tokens=chunk,
                notification=messaging.Notification(
                    title=notification.title,
                    body=notification.message[:500],
                ),
                data={
                    "notification_id": str(notification.id),
                    "type": notification.notification_type,
                    "priority": notification.priority,
                },
            )
            response = messaging.send_each_for_multicast(message)
            sent += response.success_count
            failed += response.failure_count
            _prune_dead_tokens(chunk, response)

        return {"success": True, "sent": sent, "failed": failed}
    except Exception:
        logger.exception("FCM send failed for notification %s", notification.id)
        return {"success": False, "sent": 0, "failed": 0, "error": "send error"}


def _prune_dead_tokens(chunk, response):
    """Deactivate tokens FCM reports as no longer registered so dead
    devices don't accumulate forever."""
    try:
        from firebase_admin import messaging

        from .models import DeviceToken

        dead = [
            chunk[idx]
            for idx, resp in enumerate(response.responses)
            if not resp.success
            and isinstance(resp.exception, messaging.UnregisteredError)
        ]
        if dead:
            DeviceToken.objects.filter(token__in=dead).update(is_active=False)
    except Exception:
        logger.exception("Failed to prune dead FCM tokens")
