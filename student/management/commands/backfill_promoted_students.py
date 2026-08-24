from django.core.management.base import BaseCommand
from django.db import transaction

from academic.models import CourseSubject, StudentAcademicRecord
from institution.models import set_allow_all
from student.models import Student
from student.services import assign_section_for_year, carry_subjects_to_year


class Command(BaseCommand):
    help = (
        'Backfill academic setup for already-promoted students: ensures each '
        'student has an academic record, a section (same name as their '
        'previous-year section, mirrored into the current year when missing), '
        'and subject registrations for the current academic year reusing the '
        'previous year\'s CourseSubject rows. Safe to re-run (idempotent).'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        # Management commands run without a request institution context
        set_allow_all(True)

        students = Student.objects.filter(is_active=True).select_related(
            'current_year', 'current_year__program', 'academic_year'
        )

        stats = {'sections': 0, 'subjects': 0, 'skipped': 0}

        for student in students:
            year = student.current_year
            if not year:
                stats['skipped'] += 1
                continue

            section_note = ''
            section = student.current_section
            if not section or section.course_year_id != year.id:
                # Determine the section name the student had in their previous
                # year so the backfill maps Section A -> Section A too
                preferred = section.name if section else None
                if dry_run:
                    section_note = f'would assign section {preferred or ""} in {year.name}'
                else:
                    with transaction.atomic():
                        section = assign_section_for_year(student, year, preferred_name=preferred)
                stats['sections'] += 1
                section_note = section_note or f'section -> {section.name if section else "none available"}'

            # Subject registrations for the current academic year, reusing the
            # previous year's CourseSubject rows (Year 2 keeps Year 1 subjects)
            ay = student.academic_year
            source_year = None
            if ay:
                # Find the student's registrations' most recent OTHER course year
                source_year_id = (
                    student.subject_registrations.exclude(course_subject__course_year=year)
                    .order_by('-course_subject__course_year__year_number')
                    .values_list('course_subject__course_year_id', flat=True)
                    .first()
                )
                if source_year_id:
                    source_year = year.__class__._base_manager.filter(pk=source_year_id).first()

            if dry_run:
                if source_year and ay:
                    existing = student.subject_registrations.filter(
                        academic_year=ay, course_subject__course_year=source_year
                    ).count()
                    total = CourseSubject._base_manager.filter(course_year=source_year).count()
                    missing = max(0, total - existing)
                    stats['subjects'] += missing
                    self.stdout.write(
                        f'{student.student_id}: {section_note}; {missing} subject '
                        f'registrations missing for {ay.year} (reusing {source_year.name} subjects)'
                    )
                else:
                    self.stdout.write(f'{student.student_id}: {section_note}; no source year/AY to carry from')
                continue

            with transaction.atomic():
                if ay:
                    StudentAcademicRecord.objects.get_or_create(
                        student=student,
                        course_year=year,
                        defaults={
                            'academic_year': ay,
                            'institution': student.institution,
                        },
                    )
                    if source_year:
                        result = carry_subjects_to_year(student, source_year, ay)
                        stats['subjects'] += result['registered']

            self.stdout.write(f'{student.student_id}: {section_note}')

        if dry_run:
            self.stdout.write(self.style.WARNING(f"DRY RUN: {stats}"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Complete: {stats}"))
