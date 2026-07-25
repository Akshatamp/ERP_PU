from django.core.management.base import BaseCommand
from accounts.models import CustomUser, Role


class Command(BaseCommand):
    help = 'Create a super admin user for the Haegl CampusOS system'

    def handle(self, *args, **options):
        email = 'admin@collegeerp.com'
        username = 'superadmin'
        password = 'Admin@12345'
        first_name = 'Super'
        last_name = 'Admin'

        try:
            role = Role.objects.get(name='super_admin')
        except Role.DoesNotExist:
            self.stdout.write(
                self.style.ERROR('Super admin role does not exist. Please run seed_roles first.')
            )
            return

        # Check if super admin already exists
        if CustomUser.objects.filter(email=email).exists():
            user = CustomUser.objects.get(email=email)
            self.stdout.write(
                self.style.WARNING(f'Super admin user already exists: {email}')
            )
            
            # Update the user if needed
            user.username = username
            user.first_name = first_name
            user.last_name = last_name
            user.role = role
            user.is_staff = True
            user.is_superuser = True
            user.is_verified = True
            user.set_password(password)
            user.save()
            
            self.stdout.write(
                self.style.SUCCESS(f'Super admin user updated: {email}')
            )
        else:
            # Create new super admin
            user = CustomUser.objects.create_superuser(
                email=email,
                username=username,
                first_name=first_name,
                last_name=last_name,
                role=role,
                password=password
            )
            
            self.stdout.write(
                self.style.SUCCESS(f'Super admin user created: {email}')
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nSuper admin credentials:\n'
                f'Email: {email}\n'
                f'Username: {username}\n'
                f'Password: {password}'
            )
        )
