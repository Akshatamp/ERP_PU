from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import date
from accounts.models import CustomUser
from academic.models import AcademicYear, Program
from admissions.models import AdmissionCycle


class Command(BaseCommand):
    help = 'Seed admission cycles with sample data'

    def handle(self, *args, **options):
        self.stdout.write('Seeding admission cycles...')

        try:
            super_admin = CustomUser.objects.get(email='admin@collegeerp.com')
        except CustomUser.DoesNotExist:
            self.stdout.write(self.style.ERROR('Super admin not found. Run seed_superadmin first.'))
            return

        try:
            active_ay = AcademicYear.objects.get(is_current=True)
            self.stdout.write(f'  Using academic year: {active_ay.year}')
        except AcademicYear.DoesNotExist:
            self.stdout.write(self.style.ERROR('No active academic year found. Run seed_academic_data first.'))
            return

        try:
            prev_ay = AcademicYear.objects.filter(is_current=False).order_by('-start_date').first()
        except AcademicYear.DoesNotExist:
            prev_ay = None

        programs = Program.objects.filter(is_active=True)
        if not programs.exists():
            self.stdout.write(self.style.ERROR('No active programs found. Run seed_academic_data first.'))
            return

        cycles_data = []

        for prog in programs:
            cycles_data.append({
                'name': f'{prog.short_name} - Regular Admission {active_ay.year}',
                'academic_year': active_ay,
                'program': prog,
                'start_date': date(2025, 4, 1),
                'end_date': date(2025, 8, 31),
                'status': 'active' if active_ay.is_current else 'closed',
                'total_seats': 60,
                'reserved_seats': 15,
                'created_by': super_admin,
            })

            cycles_data.append({
                'name': f'{prog.short_name} - Early Admission {active_ay.year}',
                'academic_year': active_ay,
                'program': prog,
                'start_date': date(2025, 3, 1),
                'end_date': date(2025, 7, 31),
                'status': 'active' if active_ay.is_current else 'closed',
                'total_seats': 30,
                'reserved_seats': 8,
                'created_by': super_admin,
            })

        if prev_ay:
            for prog in programs[:3]:
                cycles_data.append({
                    'name': f'{prog.short_name} - Late Admission {prev_ay.year}',
                    'academic_year': prev_ay,
                    'program': prog,
                    'start_date': date(2025, 1, 1),
                    'end_date': date(2025, 3, 31),
                    'status': 'closed',
                    'total_seats': 20,
                    'reserved_seats': 5,
                    'created_by': super_admin,
                })

        created_count = 0
        for data in cycles_data:
            cycle, created = AdmissionCycle.objects.get_or_create(
                name=data['name'],
                program=data['program'],
                academic_year=data['academic_year'],
                defaults=data
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'  Created: {cycle.name}'))
                created_count += 1

        if created_count == 0:
            self.stdout.write(self.style.WARNING('  No new cycles created (all already exist)'))
        else:
            self.stdout.write(self.style.SUCCESS(f'\nCreated {created_count} admission cycles'))