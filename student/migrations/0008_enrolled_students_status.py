from django.db import migrations


def mark_enrolled_application_students(apps, schema_editor):
    """Students created via the admissions enroll flow were left with
    status='admitted'. Any student linked to an application whose status is
    'enrolled' should itself be 'enrolled'."""
    Student = apps.get_model('student', 'Student')
    AdmissionApplication = apps.get_model('admissions', 'AdmissionApplication')

    enrolled_app_student_ids = list(
        AdmissionApplication.objects.filter(
            status='enrolled', student__isnull=False
        ).values_list('student_id', flat=True)
    )
    if enrolled_app_student_ids:
        Student.objects.filter(
            id__in=enrolled_app_student_ids
        ).exclude(status='enrolled').update(status='enrolled')


class Migration(migrations.Migration):

    dependencies = [
        ('student', '0007_add_carry_forward_fields'),
        ('admissions', '0009_cycle_unique'),
    ]

    operations = [
        migrations.RunPython(mark_enrolled_application_students, migrations.RunPython.noop),
    ]
