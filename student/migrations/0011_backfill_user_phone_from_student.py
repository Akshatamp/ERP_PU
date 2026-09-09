from django.db import migrations


def backfill_user_phones(apps, schema_editor):
    Student = apps.get_model('student', 'Student')

    updated = 0
    for student in Student.objects.select_related('user').all():
        user = student.user
        if user and not (user.phone or '').strip() and (student.phone or '').strip():
            user.phone = student.phone.strip()
            user.save(update_fields=['phone'])
            updated += 1

    if updated:
        print(f"Backfilled phone numbers for {updated} student accounts.")


def reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("student", "0010_alter_student_student_id_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_user_phones, reverse),
    ]