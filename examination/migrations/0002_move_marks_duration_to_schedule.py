from django.db import migrations, models


def backfill_schedule_marks_from_exam_type(apps, schema_editor):
    ExamSchedule = apps.get_model('examination', 'ExamSchedule')
    for schedule in ExamSchedule.objects.select_related('exam_type').all():
        exam_type = schedule.exam_type
        if exam_type is None:
            continue
        updated = False
        if getattr(schedule, 'max_marks', None) in (None, 0):
            schedule.max_marks = getattr(exam_type, 'max_marks', 100) or 100
            updated = True
        if getattr(schedule, 'pass_marks', None) is None:
            schedule.pass_marks = getattr(exam_type, 'pass_marks', 40) or 0
            updated = True
        if getattr(schedule, 'exam_duration_minutes', None) in (None, 0):
            schedule.exam_duration_minutes = getattr(exam_type, 'exam_duration_minutes', 180) or 180
            updated = True
        if updated:
            schedule.save(update_fields=['max_marks', 'pass_marks', 'exam_duration_minutes'])


class Migration(migrations.Migration):

    dependencies = [
        ('examination', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='examschedule',
            name='max_marks',
            field=models.IntegerField(default=100),
        ),
        migrations.AddField(
            model_name='examschedule',
            name='pass_marks',
            field=models.IntegerField(default=40),
        ),
        migrations.AddField(
            model_name='examschedule',
            name='exam_duration_minutes',
            field=models.IntegerField(default=180),
        ),
        migrations.RunPython(backfill_schedule_marks_from_exam_type, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='examtype',
            name='max_marks',
        ),
        migrations.RemoveField(
            model_name='examtype',
            name='pass_marks',
        ),
        migrations.RemoveField(
            model_name='examtype',
            name='exam_duration_minutes',
        ),
    ]
