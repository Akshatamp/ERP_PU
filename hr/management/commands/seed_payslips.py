from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import datetime, timedelta
from accounts.models import CustomUser
from academic.models import AcademicYear
from hr.models import (
    Employee, Payroll, Payslip, SalaryStructure
)
import random


class Command(BaseCommand):
    help = 'Seed test payslips data for faculty'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding test payslips data...")

        # Get current academic year
        ay = AcademicYear.objects.filter(is_current=True).first()
        if not ay:
            ay = AcademicYear.objects.first()

        if not ay:
            self.stdout.write(self.style.ERROR('No academic year found. Please create one first.'))
            return

        # Get current institution - ensure we have one before proceeding
        from institution.models import Institution
        institution = Institution.objects.first()
        if not institution:
            self.stdout.write(self.style.ERROR('No institution found. Please create one first.'))
            return

        # Get faculty employees - role is a ForeignKey to Role model
        faculty_employees = Employee.objects.filter(
            user__role__name='faculty',
            status='active'
        ).select_related('user', 'designation', 'department')

        if not faculty_employees.exists():
            self.stdout.write(self.style.WARNING('No faculty employees found. Please create faculty employees first.'))
            return

        # Get or create salary structures for each designation
        for employee in faculty_employees:
            salary_structure, created = SalaryStructure.objects.get_or_create(
                designation=employee.designation,
                academic_year=ay,
                defaults={
                    'basic_pay': Decimal(50000),
                    'components': {
                        'HRA': {'type': 'percentage_of_basic', 'value': 40},
                        'DA': {'type': 'percentage_of_basic', 'value': 10},
                        'TA': {'type': 'fixed', 'value': 3000},
                        'PF': {'type': 'percentage_of_basic', 'value': 12},
                        'PT': {'type': 'fixed', 'value': 200},
                        'IT': {'type': 'fixed', 'value': 1000},
                    },
                    'total_earnings': Decimal(78000),
                    'total_deductions': Decimal(7200),
                    'net_salary': Decimal(70800)
                }
            )

            # Generate payslips for the last 6 months
            current_date = datetime.now()
            payslips_created = 0

            for months_ago in range(6):
                # Calculate month and year
                temp_date = current_date - timedelta(days=30 * months_ago)
                month = temp_date.month
                year = temp_date.year

                # Check if payroll already exists
                existing_payroll = Payroll.objects.filter(
                    employee=employee,
                    month=month,
                    year=year
                ).first()

                if existing_payroll:
                    self.stdout.write(f"  Payslip already exists for {employee.user.get_full_name()} - {month}/{year}")
                    continue

                # Create payroll
                basic_pay = salary_structure.basic_pay

                # Calculate earnings
                hra = (Decimal(40) / 100) * basic_pay
                da = (Decimal(10) / 100) * basic_pay
                ta = Decimal(3000)

                # Calculate deductions
                pf = (Decimal(12) / 100) * basic_pay
                pt = Decimal(200)
                it_tax = Decimal(1000)

                # Add some variation based on month
                if months_ago > 0:
                    variation = Decimal(random.randint(-500, 500))
                    hra += variation

                earnings = {
                    'basic': float(basic_pay),
                    'hra': float(hra),
                    'da': float(da),
                    'ta': float(ta)
                }

                deductions = {
                    'pf': float(pf),
                    'professional_tax': float(pt),
                    'income_tax': float(it_tax)
                }

                total_earnings = basic_pay + hra + da + ta
                total_deductions = pf + pt + it_tax
                net_salary = total_earnings - total_deductions

                payroll = Payroll.objects.create(
                    institution=institution,
                    employee=employee,
                    salary_structure=salary_structure,
                    month=month,
                    year=year,
                    basic_pay=basic_pay,
                    earnings=earnings,
                    total_earnings=total_earnings,
                    deductions=deductions,
                    total_deductions=total_deductions,
                    net_salary=net_salary,
                    paid_days=30,
                    unpaid_days=0,
                    status='processed',
                    payment_date=temp_date.replace(day=1) + timedelta(days=25),
                    payment_mode='bank_transfer',
                    processed_by=employee.user,  # Self-processed for test data
                    processed_at=temp_date.replace(day=1)
                )

                # Generate payslip number
                payslip_number = f"PSL{year}{month:02d}{employee.employee_id[-4:]}"

                # Create payslip
                Payslip.objects.create(
                    institution=institution,
                    payroll=payroll,
                    payslip_number=payslip_number
                )

                payslips_created += 1
                self.stdout.write(f"  Created payslip for {employee.user.get_full_name()} - {month}/{year} - {net_salary}")

            self.stdout.write(self.style.SUCCESS(f"  Created {payslips_created} payslips for {employee.user.get_full_name()}"))

        self.stdout.write(self.style.SUCCESS('Test payslips seeded successfully!'))
