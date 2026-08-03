from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import date, timedelta
from accounts.models import CustomUser
from academic.models import AcademicYear, Program
from admissions.models import AdmissionCycle, AdmissionApplication
import random


class Command(BaseCommand):
    help = 'Seed sample admission applications for testing statistics'

    def handle(self, *args, **options):
        self.stdout.write('Seeding sample admission applications...')

        try:
            active_ay = AcademicYear.objects.get(is_current=True)
            self.stdout.write(f'  Using academic year: {active_ay.year}')
        except AcademicYear.DoesNotExist:
            self.stdout.write(self.style.ERROR('No active academic year found.'))
            return

        # Get admission cycles
        cycles = AdmissionCycle.objects.filter(academic_year=active_ay, status__in=['active', 'upcoming'])
        if not cycles.exists():
            self.stdout.write(self.style.ERROR('No active admission cycles found. Run seed_admission_cycles first.'))
            return

        # Get programs
        programs = Program.objects.filter(is_active=True)
        if not programs.exists():
            self.stdout.write(self.style.ERROR('No active programs found.'))
            return

        # Sample data
        first_names = ['Rahul', 'Priya', 'Amit', 'Sneha', 'Vikram', 'Neha', 'Arjun', 'Pooja', 'Karan', 'Anjali']
        last_names = ['Sharma', 'Patel', 'Kumar', 'Singh', 'Mehta', 'Joshi', 'Das', 'Reddy', 'Gupta', 'Verma']
        categories = ['general', 'obc', 'sc', 'st', 'ews']
        statuses = ['applied', 'shortlisted', 'offered', 'accepted', 'enrolled', 'rejected']
        boards = ['cbse', 'state', 'icse']

        applications_created = 0

        # Create applications for each cycle
        for cycle in cycles[:3]:  # Create for first 3 cycles
            # Create 10-20 applications per cycle
            for i in range(random.randint(10, 20)):
                first_name = random.choice(first_names)
                last_name = random.choice(last_names)

                try:
                    application = AdmissionApplication.objects.create(
                        admission_cycle=cycle,
                        first_name=first_name,
                        middle_name='',
                        last_name=last_name,
                        email=f'{first_name.lower()}.{last_name.lower()}{random.randint(1, 100)}@gmail.com',
                        phone=f'{random.randint(7000000000, 9999999999)}',
                        date_of_birth=date(random.randint(1995, 2005), random.randint(1, 12), random.randint(1, 28)),
                        gender=random.choice(['male', 'female']),
                        category=random.choice(categories),
                        program_preference_1=cycle.program,
                        program_preference_2=random.choice(list(programs.exclude(id=cycle.program.id))) if programs.count() > 1 else None,
                        previous_school='Demo School',
                        previous_board=random.choice(boards),
                        previous_qualification='12th Standard',
                        previous_percentage=random.uniform(60, 95),
                        sslc_marks=random.uniform(70, 98),
                        status=random.choice(statuses),
                        merit_score=random.uniform(50, 100)
                    )
                    applications_created += 1
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'  Error creating application: {str(e)}'))

        if applications_created > 0:
            self.stdout.write(self.style.SUCCESS(f'Created {applications_created} sample admission applications'))
        else:
            self.stdout.write(self.style.WARNING('No applications created'))
