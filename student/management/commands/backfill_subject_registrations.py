from django.core.management.base import BaseCommand
from django.db import transaction

from academic.models import CourseSubject
from student.models import Student, StudentSubjectRegistration


class Command(BaseCommand):
    help = 'Backfill missing core (non-elective) subject registrations for existing students'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))

        students = Student.objects.filter(is_active=True).select_related('current_year').order_by('student_id')
        updated_students = 0
        total_registrations = 0

        for student in students:
            if not student.current_year:
                self.stdout.write(self.style.WARNING(f'  Skipping {student.student_id} (no current year assigned)'))
                continue

            expected = CourseSubject.objects.filter(
                course_year=student.current_year,
                is_elective=False,
            )
            existing = set(
                StudentSubjectRegistration.objects.filter(student=student)
                .values_list('course_subject_id', flat=True)
            )
            missing = [cs for cs in expected if cs.id not in existing]

            if not missing:
                continue

            updated_students += 1
            total_registrations += len(missing)

            for cs in missing:
                self.stdout.write(f'  {student.student_id} -> {cs.subject.code} ({cs.subject.name})')

            if not dry_run:
                with transaction.atomic():
                    StudentSubjectRegistration.objects.bulk_create([
                        StudentSubjectRegistration(
                            student=student,
                            course_subject=cs,
                            status='registered',
                            institution_id=student.institution_id,
                        ) for cs in missing
                    ])

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'\nDry run complete. Would register {total_registrations} subject(s) for '
                    f'{updated_students} student(s).'
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'\nComplete! Registered {total_registrations} subject(s) for {updated_students} student(s).'
                )
            )
