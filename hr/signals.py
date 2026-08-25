from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db import transaction
from .models import LeaveType, LeaveBalance, Employee, AcademicYear


@receiver(post_save, sender=LeaveType)
def create_leave_balances_for_new_leave_type(sender, instance, created, raw=False, **kwargs):
    """
    When a new leave type is created, automatically create leave balance entries
    for all active employees for the current academic year.
    """
    if raw:
        return  # Skip during fixture loading (loaddata) - fixture provides its own rows
    if not created:
        return  # Only process when a new leave type is created, not when updated

    # Get current academic year
    current_ay = AcademicYear.objects.filter(is_current=True).first()
    if not current_ay:
        return  # No current academic year found, skip

    # Get all active employees
    active_employees = Employee.objects.filter(is_active=True, status='active')

    # Create leave balance entries for all active employees
    leave_balances_to_create = []
    for employee in active_employees:
        # Check if applicable_to filter applies
        if instance.applicable_to == 'faculty':
            # Only for faculty
            if not hasattr(employee, 'user'):
                continue
            if employee.user.role.name not in ['faculty', 'hod']:
                continue
        elif instance.applicable_to == 'non_faculty':
            # Only for non-faculty
            if not hasattr(employee, 'user'):
                continue
            if employee.user.role.name in ['faculty', 'hod']:
                continue

        # Check if balance already exists (avoid duplicates)
        if not LeaveBalance.objects.filter(
            employee=employee,
            leave_type=instance,
            academic_year=current_ay
        ).exists():
            leave_balances_to_create.append(
                LeaveBalance(
                    employee=employee,
                    leave_type=instance,
                    academic_year=current_ay,
                    total_days=instance.total_days,
                    institution=employee.institution
                )
            )

    # Bulk create leave balances
    if leave_balances_to_create:
        LeaveBalance.objects.bulk_create(leave_balances_to_create)
        print(f"Created {len(leave_balances_to_create)} leave balance entries for leave type: {instance.name}")
