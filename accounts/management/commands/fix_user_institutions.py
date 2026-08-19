from django.core.management.base import BaseCommand
from accounts.models import CustomUser
from institution.models import Institution


class Command(BaseCommand):
    help = 'Fix users without institutions by assigning them to the first active institution'

    def handle(self, *args, **options):
        # Get first active institution
        active_institution = Institution.objects.filter(is_active=True).first()

        if not active_institution:
            self.stdout.write(self.style.ERROR('No active institution found. Please create an active institution first.'))
            return

        # Find users without institutions
        users_without_institution = CustomUser.objects.filter(institution__isnull=True, is_active=True)
        count = users_without_institution.count()

        if count == 0:
            self.stdout.write(self.style.SUCCESS('All active users already have institutions assigned.'))
            return

        self.stdout.write(f'Found {count} active users without institutions.')
        self.stdout.write(f'Assigning them to: {active_institution.name}')

        # Update users
        updated = users_without_institution.update(institution=active_institution)

        self.stdout.write(self.style.SUCCESS(f'Successfully assigned institutions to {updated} users.'))

        # Show breakdown by role
        from django.db.models import Count
        role_breakdown = CustomUser.objects.filter(institution=active_institution, is_active=True).values('role__name').annotate(count=Count('id'))

        self.stdout.write('\nCurrent user distribution in this institution:')
        for item in role_breakdown:
            role_name = item['role__name'] or 'No Role'
            self.stdout.write(f'  {role_name}: {item["count"]} users')
