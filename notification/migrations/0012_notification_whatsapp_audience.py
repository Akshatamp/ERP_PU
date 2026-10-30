from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('notification', '0011_merge_20260923_1250'),
    ]

    operations = [
        migrations.AddField(
            model_name='notification',
            name='whatsapp_audience',
            field=models.CharField(
                choices=[
                    ('all_targets', 'All resolved targets'),
                    ('target_users_only', 'Only explicitly targeted users'),
                ],
                default='all_targets',
                max_length=20,
            ),
        ),
    ]
