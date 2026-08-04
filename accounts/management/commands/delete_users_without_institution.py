from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import CustomUser
from hr.models import Employee
from student.models import Student


class Command(BaseCommand):
    help = 'Safely delete users without institutions and their related records'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            dest='dry_run',
            help='Show what would be deleted without actually deleting',
        )
        parser.add_argument(
            '--user-id',
            type=int,
            dest='user_id',
            help='Delete specific user by ID instead of all users without institution',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        user_id = options.get('user_id')

        if user_id:
            users = CustomUser.objects.filter(id=user_id)
        else:
            users = CustomUser.objects.filter(institution__isnull=True)

        if not users.exists():
            self.stdout.write(self.style.WARNING('No users found to delete.'))
            return

        self.stdout.write(f'Found {users.count()} users to delete:')

        for user in users:
            self.stdout.write(f'  - {user.email} ({user.role.name if user.role else "No role"})')

        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - No changes will be made.'))
            return

        if not input('\nAre you sure you want to delete these users? (yes/no): ').lower() == 'yes':
            self.stdout.write(self.style.WARNING('Operation cancelled.'))
            return

        deleted_count = 0
        skipped_count = 0

        with transaction.atomic():
            for user in users:
                try:
                    self.stdout.write(f'\nDeleting user: {user.email} ({user.role.name if user.role else "No role"})')

                    # Check and delete related records
                    # Employee records
                    try:
                        employee = Employee.objects.get(user=user)
                        self.stdout.write(f'  - Deleting employee record: {employee.employee_id}')
                        employee.delete()
                    except Employee.DoesNotExist:
                        pass

                    # Student records
                    try:
                        student = Student.objects.get(user=user)
                        self.stdout.write(f'  - Deleting student record: {student.student_id if hasattr(student, "student_id") else "N/A"}')
                        student.delete()
                    except Student.DoesNotExist:
                        pass

                    # Delete the user
                    user.delete()
                    deleted_count += 1
                    self.stdout.write(self.style.SUCCESS(f'  ✓ Successfully deleted user {user.email}'))

                except Exception as e:
                    skipped_count += 1
                    self.stdout.write(self.style.ERROR(f'  ✗ Failed to delete user {user.email}: {str(e)}'))

        self.stdout.write(f'\nSummary:')
        self.stdout.write(f'  Deleted: {deleted_count}')
        self.stdout.write(f'  Skipped: {skipped_count}')
