import random
import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import CustomUser
from academic.models import AcademicYear, Department
from hr.models import Employee, LeaveType, LeaveBalance, LeaveApplication

class Command(BaseCommand):
    help = 'Seed dummy pending leave applications for testing'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding pending leave applications...")

        # Get required data
        departments = Department.objects.all()
        if not departments.exists():
            self.stdout.write(self.style.ERROR("No departments found. Please seed academic data first."))
            return

        academic_year = AcademicYear.objects.filter(is_current=True).first()
        if not academic_year:
            academic_year = AcademicYear.objects.first()

        # Get leave types
        leave_types = LeaveType.objects.all()
        if not leave_types.exists():
            self.stdout.write(self.style.ERROR("No leave types found. Please seed HR data first."))
            return

        # Get employees who have leave balance
        employees = Employee.objects.filter(status='active')
        if not employees.exists():
            self.stdout.write(self.style.ERROR("No employees found. Please seed HR data first."))
            return

        admin = CustomUser.objects.filter(role__name='super_admin').first()

        # Sample leave reasons and contacts
        leave_reasons = [
            "Family function",
            "Medical appointment",
            "Personal work",
            "Travel to hometown",
            "Attending wedding",
            "Property registration",
            "Bank work",
            "Child school event",
            "Health checkup",
            "Emergency at home",
            "Vehicle service",
            "Document submission",
            "Visiting relatives",
            "Religious ceremony",
            "Annual maintenance"
        ]

        # Create multiple pending leave applications
        created_count = 0

        for i in range(15):  # Create 15 pending applications
            try:
                employee = random.choice(employees)
                leave_type = random.choice(list(leave_types))

                # Random dates within next 30 days
                days_from_now = random.randint(1, 30)
                from_date = timezone.now().date() + datetime.timedelta(days=days_from_now)

                # Random duration (1-5 days)
                total_days = random.randint(1, 5)
                to_date = from_date + datetime.timedelta(days=total_days - 1)

                # Ensure leave balance exists
                LeaveBalance.objects.get_or_create(
                    employee=employee,
                    leave_type=leave_type,
                    academic_year=academic_year,
                    defaults={'total_days': leave_type.total_days}
                )

                # Create pending leave application
                LeaveApplication.objects.create(
                    employee=employee,
                    leave_type=leave_type,
                    from_date=from_date,
                    to_date=to_date,
                    total_days=total_days,
                    reason=random.choice(leave_reasons),
                    contact_during_leave=f"+91-{random.randint(7000000000, 9999999999)}",
                    address_during_leave=f"#{random.randint(1, 100)} Main St, City",
                    status='pending'
                )
                created_count += 1

            except Exception as e:
                self.stdout.write(self.style.WARNING(f"Could not create leave application {i+1}: {str(e)}"))
                continue

        self.stdout.write(self.style.SUCCESS(f"Successfully created {created_count} pending leave applications."))

        # Show summary
        pending_count = LeaveApplication.objects.filter(status='pending').count()
        self.stdout.write(f"Total pending leave applications: {pending_count}")
