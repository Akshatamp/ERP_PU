from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from student.models import Student, StudentSubjectRegistration
from academic.models import AcademicYear, CourseSubject, CourseYear
from accounts.models import CustomUser
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Automatically carry forward failed subjects for students when they are promoted to next year'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            dest='dry_run',
            help='Dry run - show what would be carried forward without actually doing it',
        )
        parser.add_argument(
            '--academic-year',
            type=str,
            dest='academic_year',
            help='Target academic year (e.g., "2024-25"). If not specified, uses current academic year.',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        target_academic_year = options.get('academic_year')

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made'))

        # Get the target academic year
        if target_academic_year:
            try:
                academic_year = AcademicYear.objects.get(year=target_academic_year)
                self.stdout.write(f"Using specified academic year: {academic_year.year}")
            except AcademicYear.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'Academic year "{target_academic_year}" not found'))
                return
        else:
            # Use current active academic year
            academic_year = AcademicYear.objects.filter(is_current=True).first()
            if not academic_year:
                self.stdout.write(self.style.ERROR('No current academic year found. Please specify --academic-year'))
                return
            self.stdout.write(f"Using current academic year: {academic_year.year}")

        # Find students who have failed/withdrawn subjects in previous registrations
        failed_registrations = StudentSubjectRegistration.objects.filter(
            status__in=['failed', 'withdrew'],
            is_carry_forward=False  # Don't re-carry already carried forward subjects
        ).select_related(
            'student', 'course_subject', 'academic_year', 'student__current_year'
        )

        # Group by student
        from collections import defaultdict
        students_with_failures = defaultdict(list)

        for registration in failed_registrations:
            students_with_failures[registration.student].append(registration)

        if not students_with_failures:
            self.stdout.write(self.style.SUCCESS('No students with failed subjects found'))
            return

        self.stdout.write(f"Found {len(students_with_failures)} students with failed subjects")

        carry_forward_count = 0
        skipped_count = 0

        for student, failed_subjects in students_with_failures.items():
            self.stdout.write(f"\n{'='*60}")
            self.stdout.write(f"Student: {student.student_id} - {student.user.get_full_name()}")
            self.stdout.write(f"Current Year: {student.current_year.name if student.current_year else 'Not assigned'}")
            self.stdout.write(f"Failed Subjects: {len(failed_subjects)}")

            for failed_reg in failed_subjects:
                subject_name = failed_reg.course_subject.subject.name
                failed_year = failed_reg.academic_year.year if failed_reg.academic_year else 'Unknown'
                self.stdout.write(f"  - {subject_name} (failed in {failed_year})")

                # Check if the student is now in a different academic year than when they failed
                current_student_academic_year = student.academic_year
                failed_academic_year = failed_reg.academic_year

                # Check if student has already been registered for this subject in the current year
                existing_registration = StudentSubjectRegistration.objects.filter(
                    student=student,
                    course_subject=failed_reg.course_subject,
                    academic_year=current_student_academic_year
                ).first()

                if existing_registration:
                    self.stdout.write(f"    ⏭️  Already registered for {subject_name} in current year - skipping")
                    skipped_count += 1
                    continue

                # Check if the subject is still available in the current year
                # (The subject should be available regardless of the student's current year for carry-forwards)
                subject_available = CourseSubject.objects.filter(
                    id=failed_reg.course_subject.id
                ).exists()

                if not subject_available:
                    self.stdout.write(f"    ⚠️  Subject {subject_name} no longer available - skipping")
                    skipped_count += 1
                    continue

                if not dry_run:
                    try:
                        # Create carry-forward registration
                        carry_forward_reg = StudentSubjectRegistration.objects.create(
                            student=student,
                            course_subject=failed_reg.course_subject,
                            academic_year=current_student_academic_year,
                            status='registered',
                            is_carry_forward=True,
                            original_registration=failed_reg,
                            carry_forward_reason=failed_reg.status
                        )
                        carry_forward_count += 1
                        self.stdout.write(f"    ✅ Carry-forward registration created for {subject_name}")
                    except Exception as e:
                        self.stdout.write(f"    ❌ Error creating carry-forward for {subject_name}: {str(e)}")
                        logger.error(f"Error creating carry-forward for {student.student_id}: {str(e)}")
                else:
                    carry_forward_count += 1
                    self.stdout.write(f"    🔄 [DRY RUN] Would carry forward {subject_name}")

        self.stdout.write(f"\n{'='*60}")
        self.stdout.write(self.style.SUCCESS(f"Carry-forward Summary:"))
        self.stdout.write(f"  Total students processed: {len(students_with_failures)}")
        self.stdout.write(f"  Carry-forwards created: {carry_forward_count}")
        self.stdout.write(f"  Skipped (already registered): {skipped_count}")

        if dry_run:
            self.stdout.write(self.style.WARNING("\nThis was a DRY RUN. Run without --dry-run to apply changes."))