from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('alumni', '0002_alumniprofile_submitted_student_id'),
    ]

    operations = [
        migrations.AddField(
            model_name='alumniprofile',
            name='date_of_birth',
            field=models.DateField(blank=True, null=True),
        ),
    ]
