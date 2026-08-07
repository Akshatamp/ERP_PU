from django.core.management.base import BaseCommand
from hr.models import Employee, LeaveBalance
from academic.models import AcademicYear


class Command(BaseCommand):
    help = 'Check leave balance for a specific employee'

    def handle(self, *args, **kwargs):
        emp = Employee.objects.filter(employee_id='EMP20265985').first()
        self.stdout.write(f'Employee: {emp}')
        if emp:
            self.stdout.write(f'User: {emp.user}')
            self.stdout.write(f'User role: {emp.user.role.name if emp.user else None}')
            self.stdout.write(f'User institution: {emp.user.institution if emp.user else None}')
            self.stdout.write(f'Employee institution: {emp.institution}')
            self.stdout.write(f'Employee status: {emp.status}')

        ay = AcademicYear.objects.filter(is_current=True).first()
        self.stdout.write(f'Current academic year: {ay}')

        self.stdout.write('Leave balances for this employee:')
        if emp:
            balances = LeaveBalance.objects.filter(employee=emp, academic_year=ay)
            self.stdout.write(f'Found {balances.count()} balances')
            for bal in balances:
                self.stdout.write(f'  {bal.leave_type.code} - {bal.leave_type.name}: {bal.balance_days}/{bal.total_days} (Institution: {bal.institution})')
