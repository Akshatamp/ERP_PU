from django.db import migrations
from django.db.models import Count, Q


def dedupe_subject_registrations(apps, schema_editor):
    """
    Repair subject registrations that were duplicated by the promotion
    carry-over interacting with older NULL-academic-year rows:

    1. (student, course_subject) pairs having both an academic-year row and a
       NULL-AY row: keep the AY row, delete the NULL twin.
    2. Rows still carrying a NULL academic year: backfill it from the
       student's academic year (falling back to the institution's current AY)
       so the (student, course_subject, academic_year) unique constraint can
       dedupe future writes.
    3. Elective registrations the student never chose (a past carry-over
       registered EVERY elective row): delete non-carry-forward elective
       registrations without an approved ElectiveSelection.
    """
    Registration = apps.get_model('student', 'StudentSubjectRegistration')
    Student = apps.get_model('student', 'Student')
    AcademicYear = apps.get_model('academic', 'AcademicYear')
    ElectiveSelection = apps.get_model('enrollment', 'ElectiveSelection')

    stats = {'null_twins_deleted': 0, 'ay_backfilled': 0, 'wrong_electives_deleted': 0}

    # --- 1. delete NULL-AY twins of AY-set rows ---
    dupes = (
        Registration._base_manager.values('student_id', 'course_subject_id')
        .annotate(c=Count('id'), ay_set=Count('academic_year'))
        .filter(c__gt=1)
    )
    for pair in dupes:
        if pair['ay_set'] == 0:
            continue  # only NULL rows - handled by step 2
        twin_ids = list(
            Registration._base_manager.filter(
                student_id=pair['student_id'],
                course_subject_id=pair['course_subject_id'],
                academic_year__isnull=True,
            ).values_list('id', flat=True)
        )
        if twin_ids:
            Registration._base_manager.filter(id__in=twin_ids).delete()
            stats['null_twins_deleted'] += len(twin_ids)

    # --- 2. backfill NULL academic years ---
    null_rows = list(
        Registration._base_manager
        .select_related('student', 'student__academic_year')
        .filter(academic_year__isnull=True)
    )
    for row in null_rows:
        ay_id = None
        student = row.student
        if student and student.academic_year_id:
            ay_id = student.academic_year_id
        elif student:
            ay_id = (
                AcademicYear._base_manager.filter(
                    institution_id=student.institution_id, is_current=True
                ).values_list('id', flat=True).first()
            )
        if ay_id:
            # Avoid recreating a duplicate when an AY row already appeared
            # after step 1 deletions
            exists = Registration._base_manager.filter(
                student_id=row.student_id,
                course_subject_id=row.course_subject_id,
                academic_year_id=ay_id,
            ).exclude(pk=row.pk).exists()
            if exists:
                Registration._base_manager.filter(pk=row.pk).delete()
                stats['null_twins_deleted'] += 1
            else:
                Registration._base_manager.filter(pk=row.pk).update(academic_year_id=ay_id)
                stats['ay_backfilled'] += 1

    # --- 3. remove elective rows the student never chose ---
    approved_pairs = set(
        ElectiveSelection._base_manager.filter(is_approved=True).values_list(
            'student_id', 'chosen_elective_subject_id'
        )
    )
    elective_rows = (
        Registration._base_manager
        .select_related('course_subject')
        .filter(course_subject__is_elective=True, is_carry_forward=False)
    )
    to_delete = [
        r.id for r in elective_rows
        if (r.student_id, r.course_subject_id) not in approved_pairs
    ]
    if to_delete:
        Registration._base_manager.filter(id__in=to_delete).delete()
        stats['wrong_electives_deleted'] += len(to_delete)

    if any(stats.values()):
        print(f"    dedupe_subject_registrations: {stats}")


class Migration(migrations.Migration):

    dependencies = [
        ('student', '0008_enrolled_students_status'),
        ('enrollment', '0004_alter_courseenrollment_institution_and_more'),
        ('academic', '0010_merge_20260824_0956'),
    ]

    operations = [
        migrations.RunPython(dedupe_subject_registrations, migrations.RunPython.noop),
    ]
