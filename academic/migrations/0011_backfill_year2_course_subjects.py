from django.db import migrations


def backfill_year2_course_subjects(apps, schema_editor):
    """
    Keep Year 2 mapped like Year 1 for EXISTING programs: create the missing
    Year-2 CourseYear for every program that has Year-1 subjects, then copy
    each Year-1 CourseSubject to it (same SubjectMaster, elective/practical
    flags and weekly hours). Idempotent - existing Year-2 rows are untouched.
    """
    CourseSubject = apps.get_model('academic', 'CourseSubject')
    CourseYear = apps.get_model('academic', 'CourseYear')
    Program = apps.get_model('academic', 'Program')

    stats = {'years_created': 0, 'subjects_created': 0}

    programs_with_y1 = Program._base_manager.filter(
        course_years__year_number=1,
        course_years__subjects__isnull=False,
    ).distinct()

    for program in programs_with_y1:
        year2 = CourseYear._base_manager.filter(
            program=program, year_number=2
        ).first()
        if not year2:
            y1_ay = (
                CourseYear._base_manager.filter(program=program, year_number=1)
                .values_list('academic_year_id', flat=True).first()
            )
            short = (program.short_name or program.code or '').strip() or 'Program'
            year2 = CourseYear._base_manager.create(
                program=program,
                year_number=2,
                name=f'{short} - Year II',
                academic_year_id=y1_ay,
                is_current=False,
                status='active',
                institution_id=program.institution_id,
            )
            stats['years_created'] += 1

        y1_subjects = CourseSubject._base_manager.filter(
            course_year__program=program,
            course_year__year_number=1,
        )
        for source in y1_subjects:
            _, created = CourseSubject._base_manager.get_or_create(
                course_year=year2,
                subject_id=source.subject_id,
                defaults={
                    'is_elective': source.is_elective,
                    'is_practical': source.is_practical,
                    'lecture_hours_per_week': source.lecture_hours_per_week,
                    'practical_hours_per_week': source.practical_hours_per_week,
                    'institution_id': source.institution_id or year2.institution_id,
                },
            )
            if created:
                stats['subjects_created'] += 1

    if any(stats.values()):
        print(f"    backfill_year2_course_subjects: {stats}")


class Migration(migrations.Migration):

    dependencies = [
        ('academic', '0010_merge_20260824_0956'),
    ]

    operations = [
        migrations.RunPython(backfill_year2_course_subjects, migrations.RunPython.noop),
    ]
