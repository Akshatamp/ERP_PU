"""
Script to fix CustomUser.institution for all students where it's None or doesn't match Student.institution
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import CustomUser
from student.models import Student
from django.db import transaction

def fix_student_institutions():
    """Fix CustomUser.institution for all students"""
    students = Student.objects.select_related('user', 'institution').all()

    fixed_count = 0
    skipped_count = 0
    error_count = 0

    with transaction.atomic():
        for student in students:
            try:
                user = student.user
                if not user:
                    skipped_count += 1
                    continue

                # Check if institutions match
                user_inst_id = user.institution_id
                student_inst_id = student.institution_id

                if user_inst_id != student_inst_id:
                    print(f"Fixing: {student.student_id} - User.institution: {user_inst_id}, Student.institution: {student_inst_id}")
                    user.institution = student.institution
                    user.save(update_fields=['institution'])
                    fixed_count += 1
                else:
                    skipped_count += 1

            except Exception as e:
                print(f"Error fixing {student.student_id}: {e}")
                error_count += 1

    print(f"\n=== Summary ===")
    print(f"Fixed: {fixed_count}")
    print(f"Skipped (already correct): {skipped_count}")
    print(f"Errors: {error_count}")

if __name__ == '__main__':
    print("Starting to fix student institutions...")
    fix_student_institutions()
    print("Done!")
