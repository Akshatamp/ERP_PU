from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('notification', '0009_notification_merge_0008_and_add_whatsapp_email_sent_at'),
    ]

    operations = [
        migrations.AddField(
            model_name='notification',
            name='attachment_error',
            field=models.TextField(blank=True, default=''),
        ),
    ]