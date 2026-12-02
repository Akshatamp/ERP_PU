from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('alumni', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='alumniprofile',
            name='submitted_student_id',
            field=models.CharField(blank=True, max_length=50),
        ),
    ]
