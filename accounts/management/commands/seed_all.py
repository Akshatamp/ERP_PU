from django.core.management.base import BaseCommand
from django.core.management import call_command


class Command(BaseCommand):
    help = 'Master seed command to populate all ERP data in correct order'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('='*80))
        self.stdout.write(self.style.SUCCESS('STARTING MASTER SEED - ERP DATABASE POPULATION'))
        self.stdout.write(self.style.SUCCESS('='*80))

        # Define seed commands in order
        seed_commands = [
            ('seed_roles', 'Creating user roles...'),
            ('seed_superadmin', 'Creating super admin user...'),
            ('seed_all_role_users', 'Creating all role users (Principal, HOD, Faculty, etc.)...'),
            ('seed_academic_data', 'Creating academic data (Years, Departments, Programs, Subjects)...'),
            ('seed_students', 'Creating sample students...'),
            ('seed_timetable', 'Creating timetable data (Classrooms, TimeSlots, Entries)...'),
            ('seed_assignments', 'Creating sample assignments...'),
            ('seed_attendance', 'Creating sample attendance records...'),
            ('seed_examinations', 'Creating examination data...'),
            ('seed_fees', 'Creating fee structures and payments...'),
            ('seed_hr', 'Creating HR data (Designations, Leave Types, etc.)...'),
            ('seed_results', 'Creating student results...'),
            ('seed_notifications', 'Creating sample notifications...'),
        ]

        # Track results
        successful = []
        failed = []

        # Run each seed command
        for command_name, description in seed_commands:
            self.stdout.write('\n' + '-'*80)
            self.stdout.write(self.style.WARNING(f'Running: {command_name}'))
            self.stdout.write(self.style.SUCCESS(f'       {description}'))
            self.stdout.write('-'*80)

            try:
                call_command(command_name)
                successful.append(command_name)
                self.stdout.write(self.style.SUCCESS(f'[OK] {command_name} completed successfully'))
            except Exception as e:
                failed.append((command_name, str(e)))
                self.stdout.write(self.style.ERROR(f'[FAIL] {command_name} failed: {e}'))

        # Summary
        self.stdout.write('\n' + '='*80)
        self.stdout.write(self.style.SUCCESS('SEEDING SUMMARY'))
        self.stdout.write('='*80)
        self.stdout.write(self.style.SUCCESS(f'\nSuccessful ({len(successful)}):'))
        for cmd in successful:
            self.stdout.write(self.style.SUCCESS(f'  [OK] {cmd}'))

        if failed:
            self.stdout.write(self.style.ERROR(f'\nFailed ({len(failed)}):'))
            for cmd, error in failed:
                self.stdout.write(self.style.ERROR(f'  [FAIL] {cmd}: {error}'))
        else:
            self.stdout.write(self.style.SUCCESS('\n[OK] All seed commands completed successfully!'))

        self.stdout.write('='*80 + '\n')
