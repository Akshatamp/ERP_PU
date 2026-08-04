from django.core.management.base import BaseCommand
from accounts.models import CustomUser, Role


class Command(BaseCommand):
    help = 'Create platform admin user'

    def add_arguments(self, parser):
        parser.add_argument('--email', type=str, default='platform@collegeerp.com', help='Platform admin email')
        parser.add_argument('--password', type=str, default='Admin@123', help='Platform admin password')

    def handle(self, *args, **options):
        email = options['email']
        password = options['password']

        # Check if user already exists
        if CustomUser.objects.filter(email=email).exists():
            self.stdout.write(self.style.WARNING(f'User with email {email} already exists.'))
            return

        # Get or create platform_admin role
        role, created = Role.objects.get_or_create(
            name='platform_admin',
            defaults={
                'display_name': 'Platform Admin',
                'description': 'System administrator with full access',
                'hierarchy_level': 1
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created role: {role.name}'))

        # Create platform admin user
        user = CustomUser.objects.create_superuser(
            email=email,
            username='platform_admin',
            password=password,
            first_name='Platform',
            last_name='Admin',
            role=role,
            phone='',
            is_active=True
        )

        self.stdout.write(self.style.SUCCESS(f'Successfully created platform admin user: {email}'))
        self.stdout.write(f'Username: platform_admin')
        self.stdout.write(f'Password: {password}')
        self.stdout.write(f'Role: {role.display_name}')
