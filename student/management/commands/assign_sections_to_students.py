from django.core.management.base import BaseCommand
from django.db import transaction
from student.models import Student
from academic.models import Section
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Assign sections to students who do not have a current_section assigned'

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

        # Get all active students without a current_section
        students_without_section = Student.objects.filter(
            is_active=True,
            current_section__isnull=True
        ).select_related('current_year', 'current_year__program')

        total_count = students_without_section.count()

        if total_count == 0:
            self.stdout.write(self.style.SUCCESS('All students have sections assigned!'))
            return

        self.stdout.write(f'Found {total_count} students without sections')

        updated_count = 0
        skipped_count = 0

        for student in students_without_section:
            course_year = student.current_year

            if not course_year:
                self.stdout.write(
                    self.style.WARNING(
                        f"  Skipping {student.student_id} - {student.user.get_full_name()} "
                        f"(No course year assigned)"
                    )
                )
                skipped_count += 1
                continue

            # Find available sections for this course year
            sections = Section.objects.filter(
                course_year=course_year,
                is_active=True
            ).order_by('name')

            if not sections.exists():
                self.stdout.write(
                    self.style.WARNING(
                        f"  Skipping {student.student_id} - {student.user.get_full_name()} "
                        f"(No sections found for {course_year})"
                    )
                )
                skipped_count += 1
                continue

            # Find section with available capacity
            assigned_section = None
            for section in sections:
                current_count = Student.objects.filter(
                    current_section=section,
                    is_active=True
                ).count()
                if current_count < section.capacity:
                    assigned_section = section
                    break

            # If all sections are at capacity, skip this student
            if not assigned_section:
                self.stdout.write(
                    self.style.WARNING(
                        f"  Skipping {student.student_id} - {student.user.get_full_name()} "
                        f"(All sections for {course_year} are at full capacity)"
                    )
                )
                skipped_count += 1
                continue

            if dry_run:
                self.stdout.write(
                    f"  Would assign {student.student_id} - {student.user.get_full_name()} "
                    f"to Section {assigned_section.name} of {course_year}"
                )
            else:
                with transaction.atomic():
                    student.current_section = assigned_section
                    student.save(update_fields=['current_section'])

                self.stdout.write(
                    f"  Assigned {student.student_id} - {student.user.get_full_name()} "
                    f"to Section {assigned_section.name} of {course_year}"
                )

            updated_count += 1

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"\nDry run complete. Would update {updated_count} students, skipped {skipped_count}"
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f"\nComplete! Updated {updated_count} students, skipped {skipped_count}"
                )
            )
