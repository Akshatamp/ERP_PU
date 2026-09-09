from django.core.management.base import BaseCommand, CommandError

from notification.models import Notification
from utils.whatsapp import get_user_phone, normalize_phone, resolve_notification_users


class Command(BaseCommand):
    help = (
        "Print the resolved WhatsApp recipient numbers for a notification in the "
        "exact E.164 format Meta's test-recipient allowed list expects, e.g. "
        "'username -> +919876543210'."
    )

    def add_arguments(self, parser):
        parser.add_argument("notification_id", type=int)

    def handle(self, *args, **options):
        notification_id = options["notification_id"]
        try:
            notification = Notification.objects.get(pk=notification_id)
        except Notification.DoesNotExist:
            raise CommandError(f"No notification found with id {notification_id}")

        users = resolve_notification_users(notification)
        if not users:
            raise CommandError(
                f"Notification {notification_id} resolves to 0 recipients "
                "(no active users match its targeting)."
            )

        self.stdout.write(
            f"Notification {notification_id}: '{notification.title}' -> "
            f"{len(users)} resolved recipient(s). "
            "Add these exact numbers in Meta (WhatsApp -> API Setup -> 'To')."
        )
        for user in users:
            phone = get_user_phone(user)
            e164 = normalize_phone(phone) if phone else None
            if e164:
                self.stdout.write(f"  {user.username} -> {e164}")
            else:
                self.stdout.write(f"  {user.username} -> (no phone number)")