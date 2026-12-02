from django.db import migrations


def backfill_academic_years(apps, schema_editor):
    """Copy the linked student's academic year onto existing alumni rows."""
    for model_name in ('AlumniProfile', 'AlumniRegistrationRequest'):
        Model = apps.get_model('alumni', model_name)
        queryset = Model.objects.select_related(
            'student',
            'student__academic_year',
            'student__current_year__academic_year',
        ).iterator()
        for obj in queryset:
            if obj.academic_year or not obj.student_id:
                continue
            student = obj.student
            year = ''
            if student is not None:
                if student.academic_year_id:
                    year = student.academic_year.year
                elif student.current_year_id and student.current_year:
                    year = student.current_year.academic_year.year
            if year:
                Model.objects.filter(pk=obj.pk).update(academic_year=year)


class Migration(migrations.Migration):

    dependencies = [
        ('alumni', '0004_add_academic_year'),
    ]

    operations = [
        migrations.RunPython(backfill_academic_years, migrations.RunPython.noop),
    ]
