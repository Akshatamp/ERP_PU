# Generated manually — merges two 0008 branches and adds whatsapp_sent_at/email_sent_at.

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('notification', '0008_notification_push_sent_at_devicetoken'),
        ('notification', '0008_emailmessage'),
    ]

    operations = [
        migrations.AddField(
            model_name='notification',
            name='whatsapp_sent_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='notification',
            name='email_sent_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
