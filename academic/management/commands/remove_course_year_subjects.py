from django.core.management.base import BaseCommand

from academic.models import CourseYear, CourseSubject
from timetable.models import TimetableEntry


class Command(BaseCommand):
    help = 'Remove wrongly-mapped subjects from a course year (with dependent data cleanup)'

    def add_arguments(self, parser):
        parser.add_argument('--program-code', required=True, help='Program code, e.g. PCMB')
        parser.add_argument('--year-number', type=int, required=True, help='Course year number, e.g. 1')
        parser.add_argument(
            '--subjects',
            required=True,
            help='Comma-separated list of SubjectMaster codes, e.g. Accountancy,Business Studies,Computer Science',
        )
        parser.add_argument(
            '--institution-id',
            type=int,
            default=5,
            help='Institution id (default: 5)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        program_code = options['program_code']
        year_number = options['year_number']
        institution_id = options['institution_id']
        subject_codes = [s.strip() for s in options['subjects'].split(',') if s.strip()]

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))

        course_year = CourseYear.objects.filter(
            program__code=program_code,
            program__institution_id=institution_id,
            year_number=year_number,
            institution_id=institution_id,
        ).first()

        if not course_year:
            self.stdout.write(
                self.style.ERROR(
                    f'Course year {program_code} Y{year_number} not found in institution {institution_id}'
                )
            )
            return

        self.stdout.write(f'Target: {course_year}')

        course_subjects = list(
            CourseSubject.objects.filter(
                course_year=course_year,
                subject__code__in=subject_codes,
            ).select_related('subject')
        )

        if not course_subjects:
            self.stdout.write(self.style.SUCCESS('Nothing to remove - subjects already absent.'))
            return

        removed_registrations = 0
        removed_allocations = 0
        removed_timetable = 0

        for cs in course_subjects:
            tt_count = TimetableEntry.objects.filter(course_subject=cs).count()
            reg_count = cs.student_registrations.count()
            fa_count = cs.faculty_allocations.count()

            self.stdout.write(
                f'  {cs.subject.code} ({cs.subject.name}): '
                f'{tt_count} timetable, {reg_count} registrations, {fa_count} faculty allocations'
            )

            removed_timetable += tt_count
            removed_registrations += reg_count
            removed_allocations += fa_count

            if dry_run:
                continue

            TimetableEntry.objects.filter(course_subject=cs).delete()
            cs.delete()

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'\nDry run complete. Would remove {len(course_subjects)} subject(s), '
                    f'{removed_timetable} timetable entr(y/ies), '
                    f'{removed_registrations} registrations, {removed_allocations} faculty allocations.'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\nComplete! Removed {len(course_subjects)} subject(s), '
                    f'{removed_timetable} timetable entr(y/ies), '
                    f'{removed_registrations} registrations, {removed_allocations} faculty allocations.'
                )
            )
