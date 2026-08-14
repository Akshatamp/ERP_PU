from django.core.management.base import BaseCommand

from academic.models import Program, SubjectMaster, CourseSubject


# Combination subjects per program, keyed by SubjectMaster code.
COMBINATION_SUBJECTS = {
    'PCMB': ['PHY1', 'Chemistry', 'Mathematics', 'Biology'],
    'PCMC': ['PHY1', 'Chemistry', 'Mathematics', 'Computer Science'],
    'CEBA': ['Computer Science', 'Economics', 'Business Studies', 'Accountancy'],
    'HEBA': ['History', 'Economics', 'Business Studies', 'Accountancy'],
    'SEBA': ['Statistics', 'Economics', 'Business Studies', 'Accountancy'],
    'HEPS': ['History', 'Economics', 'Political Science', 'Sociology'],
}

# Compulsory English - mapped as a non-elective subject for every course year.
COMMON_NON_ELECTIVES = ['ENG']

# First language electives - mapped as electives for every course year.
LANGUAGE_ELECTIVES = ['HIN', 'KAN', 'SAN']


class Command(BaseCommand):
    help = 'Ensure CourseSubject mappings (combination + English + language electives) exist for each program'

    def add_arguments(self, parser):
        parser.add_argument(
            '--institution-id',
            type=int,
            default=5,
            help='Institution id to fix subject mappings for (default: 5)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        institution_id = options.get('institution_id')

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))

        created_total = 0

        programs = Program.objects.filter(
            code__in=list(COMBINATION_SUBJECTS.keys()),
            institution_id=institution_id,
        ).order_by('code')

        for program in programs:
            for course_year in program.course_years.order_by('year_number'):
                existing_non_elective = set(
                    CourseSubject.objects.filter(course_year=course_year, is_elective=False)
                    .values_list('subject__code', flat=True)
                )
                existing_elective = set(
                    CourseSubject.objects.filter(course_year=course_year, is_elective=True)
                    .values_list('subject__code', flat=True)
                )

                for subject_code in COMBINATION_SUBJECTS.get(program.code, []) + COMMON_NON_ELECTIVES:
                    created_total += self._ensure_subject(
                        program, course_year, subject_code, is_elective=False,
                        existing=existing_non_elective, dry_run=dry_run,
                    )

                for subject_code in LANGUAGE_ELECTIVES:
                    created_total += self._ensure_subject(
                        program, course_year, subject_code, is_elective=True,
                        existing=existing_elective, dry_run=dry_run,
                    )

        if dry_run:
            self.stdout.write(
                self.style.WARNING(f'\nDry run complete. Would create {created_total} CourseSubject mapping(s).')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(f'\nComplete! Created {created_total} CourseSubject mapping(s).')
            )

    def _ensure_subject(self, program, course_year, subject_code, is_elective, existing, dry_run):
        if subject_code in existing:
            return 0

        subject = SubjectMaster.objects.filter(
            code=subject_code,
            institution_id=program.institution_id,
        ).first()

        if not subject:
            self.stdout.write(
                self.style.WARNING(
                    f'  SubjectMaster {subject_code} not found in institution {program.institution_id} - skipping'
                )
            )
            return 0

        label = 'elective' if is_elective else 'subject'
        if dry_run:
            self.stdout.write(
                f'  Would map {label} {subject_code} ({subject.name}) to {program.code} - {course_year.name}'
            )
            return 1

        CourseSubject.objects.create(
            course_year=course_year,
            subject=subject,
            is_elective=is_elective,
            institution_id=program.institution_id,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'  Mapped {label} {subject.code} ({subject.name}) to {program.code} - {course_year.name}'
            )
        )
        return 1
