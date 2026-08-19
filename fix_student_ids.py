"""
Script to fix student records whose student_id was incorrectly set to the
admission application number (APP-...) by the enrollment regression.

For each affected student:
- Re-issues a proper generated student_id ({PROGRAM}{YY}{0001} format)
  using the student's program + academic year
- Updates roll_number if it still equals the old APP- value (it will be
  re-derived from the new student_id)

Usage:
    python fix_student_ids.py            # apply changes
    python fix_student_ids.py --dry-run  # only print what would change
"""
import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.db import transaction
from institution.models import set_allow_all
from student.models import Student
from student.services import EnrollmentService

# Application numbers are prefixed with APP- by AdmissionApplication
APPLICATION_NUMBER_PREFIX = 'APP-'


def fix_student_ids(dry_run=False):
    # Student.objects is institution-scoped; we need the full table here
    set_allow_all(True)

    students = Student.objects.select_related('program', 'academic_year').filter(
        student_id__startswith=APPLICATION_NUMBER_PREFIX
    )

    service = EnrollmentService()
    fixed_count = 0
    skipped_count = 0
    error_count = 0

    print(f"Found {students.count()} student(s) with APP- student_ids\n")

    if dry_run:
        for student in students:
            print(f"Would fix: {student.student_id} -> (generated from "
                  f"program={student.program}, academic_year={student.academic_year})")
        print("\nDry run complete. No changes made.")
        return

    with transaction.atomic():
        for student in students:
            old_student_id = student.student_id
            try:
                if not (student.program and student.academic_year):
                    print(f"SKIPPED {old_student_id}: missing program or academic_year "
                          f"(cannot generate a new ID)")
                    skipped_count += 1
                    continue

                new_student_id = service.generate_student_id(
                    student.program, student.academic_year
                )
                if not new_student_id or new_student_id == old_student_id:
                    print(f"SKIPPED {old_student_id}: could not generate a different ID")
                    skipped_count += 1
                    continue

                old_roll_number = student.roll_number

                student.student_id = new_student_id
                # Roll number follows the new student_id unless it was
                # customised to something other than the old APP- value
                if not old_roll_number or old_roll_number == old_student_id:
                    student.roll_number = new_student_id
                student.save(update_fields=['student_id', 'roll_number'])

                print(f"Fixed: {old_student_id} -> {new_student_id} "
                      f"(roll_no: {old_roll_number} -> {student.roll_number})")
                fixed_count += 1

            except Exception as e:
                print(f"ERROR fixing {old_student_id}: {e}")
                error_count += 1

    print(f"\n=== Summary ===")
    print(f"Fixed: {fixed_count}")
    print(f"Skipped: {skipped_count}")
    print(f"Errors: {error_count}")


if __name__ == '__main__':
    dry_run = '--dry-run' in sys.argv
    print("Starting to fix student IDs..."
          + (" (dry run)" if dry_run else ""))
    fix_student_ids(dry_run=dry_run)
    print("Done!")
