from decimal import Decimal
from django.core.management.base import BaseCommand
from academic.models import Department, AcademicYear
from hr.models import Designation, Recruitment
from accounts.models import CustomUser
from datetime import date, timedelta
from django.utils import timezone

class Command(BaseCommand):
    help = 'Seed sample job vacancies'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding vacancies...")

        # Get or create admin user
        admin = CustomUser.objects.filter(role__name='super_admin').first()
        if not admin:
            admin = CustomUser.objects.filter(is_superuser=True).first()
        if not admin:
            self.stdout.write(self.style.ERROR("No admin user found. Create a super admin first."))
            return

        # Get current academic year
        ay = AcademicYear.objects.filter(is_current=True).first()
        if not ay:
            ay = AcademicYear.objects.first()

        # Get departments
        depts = {d.code: d for d in Department.objects.all()}
        # Get designations
        desigs = {d.code: d for d in Designation.objects.all()}

        today = timezone.now().date()

        vacancies = [
            {
                'position': 'Assistant Professor - Computer Science',
                'department': depts.get('CSE'),
                'designation': desigs.get('ASST_PROF'),
                'vacancy_count': 3,
                'description': 'Teaching and research in Computer Science. Specialization in AI/ML preferred.',
                'required_qualification': 'Ph.D. or M.Tech in CSE with minimum 2 years of experience',
                'salary_range_min': Decimal('50000'),
                'salary_range_max': Decimal('100000'),
                'last_date': today + timedelta(days=30),
                'status': 'open',
            },
            {
                'position': 'Associate Professor - Computer Science',
                'department': depts.get('CSE'),
                'designation': desigs.get('ASSO_PROF'),
                'vacancy_count': 1,
                'description': 'Senior faculty position to lead research groups and mentor junior faculty.',
                'required_qualification': 'Ph.D. in CSE with minimum 8 years of teaching experience',
                'salary_range_min': Decimal('100000'),
                'salary_range_max': Decimal('150000'),
                'last_date': today + timedelta(days=45),
                'status': 'open',
            },
            {
                'position': 'Professor - Computer Science',
                'department': depts.get('CSE'),
                'designation': desigs.get('PROF'),
                'vacancy_count': 1,
                'description': 'Chair Professor position to head the department of Computer Science.',
                'required_qualification': 'Ph.D. in CSE with 15+ years of experience and proven research record',
                'salary_range_min': Decimal('150000'),
                'salary_range_max': Decimal('250000'),
                'last_date': today + timedelta(days=60),
                'status': 'open',
            },
            {
                'position': 'Lab Assistant - Computer Science',
                'department': depts.get('CSE'),
                'designation': desigs.get('LAB_ASST'),
                'vacancy_count': 2,
                'description': 'Manage computer labs, assist students during practical sessions.',
                'required_qualification': 'BCA/B.Sc in CS with 1 year of lab experience',
                'salary_range_min': Decimal('20000'),
                'salary_range_max': Decimal('40000'),
                'last_date': today + timedelta(days=20),
                'status': 'open',
            },
        ]

        # Add more departments if they exist
        if 'ME' in depts:
            vacancies.append({
                'position': 'Assistant Professor - Mechanical Engineering',
                'department': depts['ME'],
                'designation': desigs.get('ASST_PROF'),
                'vacancy_count': 2,
                'description': 'Teaching and research in Mechanical Engineering disciplines.',
                'required_qualification': 'Ph.D. or M.Tech in Mechanical Engineering',
                'salary_range_min': Decimal('50000'),
                'salary_range_max': Decimal('100000'),
                'last_date': today + timedelta(days=30),
                'status': 'open',
            })

        if 'CE' in depts:
            vacancies.append({
                'position': 'Assistant Professor - Civil Engineering',
                'department': depts['CE'],
                'designation': desigs.get('ASST_PROF'),
                'vacancy_count': 2,
                'description': 'Teaching Structural Engineering and related subjects.',
                'required_qualification': 'Ph.D. or M.Tech in Civil Engineering',
                'salary_range_min': Decimal('50000'),
                'salary_range_max': Decimal('100000'),
                'last_date': today + timedelta(days=35),
                'status': 'draft',
            })

        if 'EC' in depts:
            vacancies.append({
                'position': 'Associate Professor - Electronics',
                'department': depts['EC'],
                'designation': desigs.get('ASSO_PROF'),
                'vacancy_count': 1,
                'description': 'Lead the Electronics department research initiatives.',
                'required_qualification': 'Ph.D. in ECE with 8+ years of experience',
                'salary_range_min': Decimal('100000'),
                'salary_range_max': Decimal('150000'),
                'last_date': today + timedelta(days=45),
                'status': 'open',
            })

        created = 0
        for v in vacancies:
            if not v['department'] or not v['designation']:
                self.stdout.write(f"Skipping '{v['position']}': missing department or designation")
                continue

            obj, was_created = Recruitment.objects.get_or_create(
                position=v['position'],
                department=v['department'],
                defaults={**v, 'created_by': admin}
            )
            if was_created:
                created += 1
                self.stdout.write(f"  Created: {obj.position}")
            else:
                self.stdout.write(f"  Exists: {obj.position}")

        self.stdout.write(self.style.SUCCESS(f"\nDone! Created {created} new vacancies."))
