from django.core.management.base import BaseCommand
from accounts.models import Role


class Command(BaseCommand):
    help = 'Seed all roles for the Haegl CampusOS system'

    def handle(self, *args, **options):
        roles_data = [
            {
                'name': 'super_admin',
                'display_name': 'Super Admin',
                'description': 'System administrator with full access to all modules',
                'hierarchy_level': 1
            },
            {
                'name': 'principal',
                'display_name': 'Principal',
                'description': 'College principal with administrative oversight',
                'hierarchy_level': 2
            },
            {
                'name': 'hod',
                'display_name': 'Head of Department',
                'description': 'Department head with faculty and student management',
                'hierarchy_level': 3
            },
            {
                'name': 'faculty',
                'display_name': 'Faculty',
                'description': 'Teaching staff with academic responsibilities',
                'hierarchy_level': 4
            },
            {
                'name': 'admin_staff',
                'display_name': 'Admin Staff',
                'description': 'Administrative staff for college operations',
                'hierarchy_level': 5
            },
            {
                'name': 'accountant',
                'display_name': 'Accountant',
                'description': 'Finance and accounting staff',
                'hierarchy_level': 6
            },
            {
                'name': 'hr_manager',
                'display_name': 'HR Manager',
                'description': 'Human resources management staff',
                'hierarchy_level': 7
            },
            {
                'name': 'student',
                'display_name': 'Student',
                'description': 'Students enrolled in the college',
                'hierarchy_level': 8
            },
        ]

        created_count = 0
        updated_count = 0

        for role_data in roles_data:
            role, created = Role.objects.get_or_create(
                name=role_data['name'],
                defaults=role_data
            )
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'Created role: {role.display_name}')
                )
                created_count += 1
            else:
                # Update existing role
                for key, value in role_data.items():
                    setattr(role, key, value)
                role.save()
                self.stdout.write(
                    self.style.WARNING(f'Updated role: {role.display_name}')
                )
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'\nSuccessfully seeded roles: {created_count} created, {updated_count} updated'
            )
        )
