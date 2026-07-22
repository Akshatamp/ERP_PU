# Generated migration for daily attendance simplification

from django.db import migrations, models
import django.db.models.deletion


def consolidate_duplicate_attendance(apps, schema_editor):
    """
    Consolidate duplicate attendance records for the same section and date.
    Keeps the most recent record (by created_at) and merges student records.
    """
    from django.db.models import Count, Max

    Attendance = apps.get_model('attendance', 'Attendance')
    AttendanceRecord = apps.get_model('attendance', 'AttendanceRecord')

    # Get all attendance records grouped by section and date
    # Find duplicates - group by section and date, count how many per group
    duplicates_query = Attendance.objects.values('section_id', 'date').annotate(
        total_count=Count('id')
    ).filter(total_count__gt=1)

    for dup in duplicates_query:
        section_id = dup['section_id']
        date = dup['date']

        # Get all attendance records for this section and date
        records = Attendance.objects.filter(section_id=section_id, date=date).order_by('-created_at')

        if records.count() <= 1:
            continue

        # Keep the first (most recent) one
        keeper = records.first()
        others = records[1:]

        # Merge records from others into keeper
        for other in others:
            # Get all attendance records from the other attendance
            other_records = AttendanceRecord.objects.filter(attendance=other)

            for record in other_records:
                # Check if student already has a record in keeper
                existing = AttendanceRecord.objects.filter(
                    attendance=keeper,
                    student=record.student
                ).first()

                if not existing:
                    # Move the record to keeper
                    record.attendance = keeper
                    record.save()
                # If student already has a record in keeper, we keep the keeper's record

            # Delete the duplicate attendance
            other.delete()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
        ('academic', '0001_initial'),
        ('timetable', '0001_initial'),
        ('attendance', '0001_initial'),
    ]

    operations = [
        # Step 1: Make faculty nullable
        migrations.AlterField(
            model_name='attendance',
            name='faculty',
            field=models.ForeignKey(
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='attendance_sessions',
                to='accounts.customuser'
            ),
        ),

        # Step 2: Make course_subject nullable
        migrations.AlterField(
            model_name='attendance',
            name='course_subject',
            field=models.ForeignKey(
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='attendance_sessions',
                to='academic.coursesubject'
            ),
        ),

        # Step 3: Make time_slot nullable
        migrations.AlterField(
            model_name='attendance',
            name='time_slot',
            field=models.ForeignKey(
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='attendance_sessions',
                to='timetable.timeslot'
            ),
        ),

        # Step 4: Consolidate duplicate records
        migrations.RunPython(consolidate_duplicate_attendance, migrations.RunPython.noop),

        # Step 5: Remove the old unique_together constraint
        migrations.AlterUniqueTogether(
            name='attendance',
            unique_together=set(),
        ),

        # Step 6: Add the new unique_together constraint (section, date)
        migrations.AlterUniqueTogether(
            name='attendance',
            unique_together={('section', 'date')},
        ),
    ]
