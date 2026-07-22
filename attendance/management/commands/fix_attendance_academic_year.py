from django.core.management.base import BaseCommand
from django.db import transaction
from attendance.models import Attendance
from academic.models import AcademicYear
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Fix attendance records that have null academic_year by setting them to the current academic year'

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

        # Get all attendance records with null academic_year
        attendances_without_year = Attendance.objects.filter(academic_year__isnull=True)

        total_count = attendances_without_year.count()

        if total_count == 0:
            self.stdout.write(self.style.SUCCESS('All attendance records have academic_year set!'))
            return

        self.stdout.write(f'Found {total_count} attendance records without academic_year')

        # Get the current academic year
        current_year = AcademicYear.objects.filter(is_current=True).first()

        if not current_year:
            # If no current year, get the latest academic year
            current_year = AcademicYear.objects.order_by('-year').first()

        if not current_year:
            self.stdout.write(self.style.ERROR('No academic year found in the system!'))
            return

        self.stdout.write(f'Will set academic_year to: {current_year.year}')

        if dry_run:
            self.stdout.write('\nWould update the following attendance records:')
            for att in attendances_without_year[:10]:  # Show first 10
                self.stdout.write(
                    f"  - ID {att.id}: {att.date} | {att.course_subject} | Section {att.section_id}"
                )
            if total_count > 10:
                self.stdout.write(f"  ... and {total_count - 10} more")
        else:
            with transaction.atomic():
                updated_count = attendances_without_year.update(academic_year=current_year)

            self.stdout.write(
                self.style.SUCCESS(f'\nSuccess! Updated {updated_count} attendance records')
            )

            # Verify
            remaining = Attendance.objects.filter(academic_year__isnull=True).count()
            if remaining == 0:
                self.stdout.write(self.style.SUCCESS('All attendance records now have academic_year set!'))
            else:
                self.stdout.write(self.style.WARNING(f'Warning: {remaining} records still without academic_year'))
