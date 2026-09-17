"""FCM push hook — fires whenever a Notification is saved as sent.

`post_save` is used instead of editing every creation site (notification
app, attendance, results, exams) so all existing send paths gain push
for free. `push_sent_at` guards duplicates: the push fires exactly once,
the first time a notification is saved with `sent_at` set.
"""
import logging

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

logger = logging.getLogger(__name__)


def register():
    """Wire the post_save receiver (called from AppConfig.ready())."""
    from .models import Notification

    @receiver(post_save, sender=Notification,
              dispatch_uid="notification_fcm_push")
    def _push_on_sent(sender, instance, **kwargs):
        if instance.sent_at is None or instance.push_sent_at is not None:
            return

        # Mark first so a save inside/after the send can never re-trigger.
        # (A failed send is not retried — best-effort like WhatsApp.)
        now = timezone.now()
        Notification.objects.filter(
            pk=instance.pk, push_sent_at__isnull=True
        ).update(push_sent_at=now)
        instance.push_sent_at = now

        from utils.fcm import send_notification_via_fcm

        try:
            result = send_notification_via_fcm(instance)
            if not result.get("success"):
                logger.warning(
                    "FCM push for notification %s did not succeed: %s",
                    instance.pk, result.get("error"),
                )
        except Exception:
            logger.exception(
                "FCM push failed for notification %s", instance.pk
            )
