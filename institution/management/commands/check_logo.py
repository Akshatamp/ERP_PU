import os

from django.core.management.base import BaseCommand

from institution.models import Institution


class Command(BaseCommand):
    help = 'Check institution logos: DB name, disk existence, file size'

    def handle(self, *args, **kwargs):
        institutions = Institution.objects.all()
        if not institutions.exists():
            self.stdout.write(self.style.WARNING('No institutions found.'))
            return

        for inst in institutions:
            self.stdout.write(f'Institution: {inst.name} (id={inst.id})')
            if not inst.logo:
                self.stdout.write('  Logo: NONE')
                continue

            name = inst.logo.name
            try:
                path = inst.logo.path
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'  Logo: {name} (path error: {e})'))
                continue

            if os.path.exists(path):
                size = os.path.getsize(path)
                self.stdout.write(
                    f'  Logo: {name}\n'
                    f'  Path: {path}\n'
                    f'  Status: OK ({size} bytes)'
                )
            else:
                self.stdout.write(
                    self.style.ERROR(
                        f'  Logo: {name}\n'
                        f'  Path: {path}\n'
                        f'  Status: MISSING ON DISK'
                    )
                )