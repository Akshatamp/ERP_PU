from django.core.management.base import BaseCommand
from django.db import transaction
from academic.models import Department


class Command(BaseCommand):
    help = 'Remove unwanted departments (Computer Science, Engineering) from database'

    def handle(self, *args, **options):
        self.stdout.write('Cleaning up unwanted departments...')

        unwanted_departments = ['Computer Science', 'Engineering']
        kept_departments = ['Science', 'Commerce']

        with transaction.atomic():
            for dept_name in unwanted_departments:
                try:
                    dept = Department.objects.get(name__icontains=dept_name)
                    self.stdout.write(self.style.WARNING(f'  Deleting: {dept.name} ({dept.code})'))
                    dept.delete()
                    self.stdout.write(self.style.SUCCESS(f'    Deleted: {dept.name}'))
                except Department.DoesNotExist:
                    self.stdout.write(self.style.WARNING(f'  Department not found: {dept_name}'))

        # Show remaining departments
        self.stdout.write('\nRemaining departments:')
        for dept in Department.objects.all():
            self.stdout.write(f'  - {dept.name} ({dept.code})')

        self.stdout.write(self.style.SUCCESS('\nDepartment cleanup completed!'))
