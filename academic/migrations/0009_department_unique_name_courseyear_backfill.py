from django.db import migrations, models


def dedupe_departments_and_backfill_course_years(apps, schema_editor):
    Department = apps.get_model('academic', 'Department')
    CourseYear = apps.get_model('academic', 'CourseYear')
    AcademicYear = apps.get_model('academic', 'AcademicYear')

    # --- Department dedupe on (institution, name), case-insensitive ---
    # Keep the oldest row per unique key; delete later duplicates (children cascade).
    seen = set()
    dupes = []
    for dept in Department.objects.order_by('id'):
        key = (dept.institution_id, (dept.name or '').strip().lower())
        if key in seen:
            dupes.append(dept.id)
        else:
            seen.add(key)
    if dupes:
        Department.objects.filter(id__in=dupes).delete()

    # --- CourseYear.academic_year backfill ---
    # Assign NULL academic years to the institution's current AY, falling back
    # to its most recently started AY. Rows with no resolvable AY stay NULL.
    for cy in CourseYear.objects.filter(academic_year__isnull=True):
        ay = (
            AcademicYear.objects.filter(
                institution_id=cy.institution_id, is_current=True
            ).order_by('-start_date').first()
            or AcademicYear.objects.filter(
                institution_id=cy.institution_id
            ).order_by('-start_date').first()
        )
        if ay:
            cy.academic_year = ay
            CourseYear.objects.filter(pk=cy.pk).update(academic_year=ay)


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('academic', '0008_alter_academicyear_year_alter_department_code_and_more'),
    ]

    operations = [
        migrations.RunPython(dedupe_departments_and_backfill_course_years, reverse_noop),
        migrations.AlterUniqueTogether(
            name='department',
            unique_together={('institution', 'code'), ('institution', 'name')},
        ),
    ]
