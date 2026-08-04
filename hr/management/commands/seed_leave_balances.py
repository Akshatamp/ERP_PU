from django.core.management.base import BaseCommand
from accounts.models import CustomUser
from academic.models import AcademicYear
from hr.models import Employee, LeaveType, LeaveBalance
from django.db import transaction


class Command(BaseCommand):
    help = 'Create leave balance records for all employees based on configured leave types'

    def handle(self, *args, **kwargs):
        self.stdout.write("Creating leave balance records for all employees...")

        # Get current academic year
        academic_year = AcademicYear.objects.filter(is_current=True).first()
        if not academic_year:
            academic_year = AcademicYear.objects.first()
        
        if not academic_year:
            self.stdout.write(self.style.ERROR("No academic year found. Please create an academic year first."))
            return

        # Get all active leave types
        leave_types = LeaveType.objects.filter(is_active=True)
        if not leave_types.exists():
            self.stdout.write(self.style.ERROR("No active leave types found. Please create leave types first."))
            return

        # Get all employees (excluding super_admin users)
        super_admin_role = CustomUser.objects.filter(role__name='super_admin').first()
        employees = Employee.objects.filter(status='active')
        
        if super_admin_role:
            employees = employees.exclude(user__role__name='super_admin')

        if not employees.exists():
            self.stdout.write(self.style.ERROR("No active employees found."))
            return

        created_count = 0
        skipped_count = 0

        with transaction.atomic():
            for employee in employees:
                for leave_type in leave_types:
                    # Check if leave balance already exists
                    existing_balance = LeaveBalance.objects.filter(
                        employee=employee,
                        leave_type=leave_type,
                        academic_year=academic_year
                    ).first()

                    if existing_balance:
                        skipped_count += 1
                        continue

                    # Create leave balance record
                    total_days = leave_type.total_days if leave_type.total_days > 0 else 10
                    
                    LeaveBalance.objects.create(
                        employee=employee,
                        leave_type=leave_type,
                        academic_year=academic_year,
                        total_days=total_days,
                        used_days=0,
                        carry_forward_days=0,
                        institution=employee.institution
                    )
                    created_count += 1

        self.stdout.write(self.style.SUCCESS(f"Successfully created {created_count} leave balance records."))
        self.stdout.write(f"Skipped {skipped_count} existing records.")
        
        # Show summary
        total_balances = LeaveBalance.objects.filter(academic_year=academic_year).count()
        self.stdout.write(f"Total leave balance records for academic year {academic_year.year}: {total_balances}")
