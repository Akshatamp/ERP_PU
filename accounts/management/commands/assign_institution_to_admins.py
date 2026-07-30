from django.core.management.base import BaseCommand
from accounts.models import CustomUser
from institution.models import Institution


class Command(BaseCommand):
    help = 'Assign institution to super_admin users who have no institution set'

    def handle(self, *args, **options):
        orphaned = CustomUser.objects.filter(
            role__name='super_admin',
            institution__isnull=True
        ).exclude(role__name='platform_admin')

        if not orphaned.exists():
            self.stdout.write(self.style.SUCCESS('No orphaned super_admin users found.'))
            return

        for user in orphaned:
            inst = Institution.objects.filter(is_active=True).first()
            if inst:
                user.institution = inst
                user.save()
                self.stdout.write(
                    self.style.SUCCESS(f'Assigned {user.email} to institution "{inst.name}" (id={inst.id})')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'No active institutions found. Skipping {user.email}.')
                )
