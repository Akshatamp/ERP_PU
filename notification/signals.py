"""FCM push hook — fires whenever a Notification is saved as sent.

`post_save` is used instead of editing every creation site (notification
app, attendance, results, exams) so all existing send paths gain push
for free. `push_sent_at` guards duplicates: the push fires exactly once,
the first time a notification is saved with `sent_at` set.

The claim + send are deferred to `transaction.on_commit` so a notification
created inside a transaction that later rolls back is never pushed, and the
atomic `push_sent_at` claim is made through `_base_manager` (the default
`objects` manager is institution-scoped and sees nothing once the request
context is cleared).
"""
import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

logger = logging.getLogger(__name__)


def register():
    """Wire the post_save receiver (called from AppConfig.ready())."""
    from .models import Notification

    def _claim_and_push(notification_id):
        from utils.fcm import send_notification_via_fcm

        # Mark first so a save inside/after the send can never re-trigger.
        # (A failed send is not retried — best-effort like WhatsApp.)
        # The conditional UPDATE doubles as the exactly-once claim: only the
        # writer that actually flips push_sent_at is allowed to send.
        now = timezone.now()
        claimed = Notification._base_manager.filter(
            pk=notification_id, push_sent_at__isnull=True
        ).update(push_sent_at=now)
        if not claimed:
            return
        notification = Notification._base_manager.filter(pk=notification_id).first()
        if not notification:
            return

        try:
            result = send_notification_via_fcm(notification)
            if not result.get("success"):
                logger.warning(
                    "FCM push for notification %s did not succeed: %s",
                    notification.pk, result.get("error"),
                )
        except Exception:
            logger.exception(
                "FCM push failed for notification %s", notification.pk
            )

    @receiver(post_save, sender=Notification,
              dispatch_uid="notification_fcm_push")
    def _push_on_sent(sender, instance, **kwargs):
        if instance.sent_at is None or instance.push_sent_at is not None:
            return
        transaction.on_commit(lambda: _claim_and_push(instance.pk))
