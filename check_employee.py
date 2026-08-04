from hr.models import Employee, LeaveBalance
from academic.models import AcademicYear

emp = Employee.objects.filter(employee_id='EMP20265985').first()
print('Employee:', emp)
if emp:
    print('User:', emp.user)
    print('User role:', emp.user.role.name if emp.user else None)
    print('User institution:', emp.user.institution if emp.user else None)
    print('Employee institution:', emp.institution)
    print('Employee status:', emp.status)

ay = AcademicYear.objects.filter(is_current=True).first()
print('Current academic year:', ay)

print('Leave balances for this employee:')
if emp:
    balances = LeaveBalance.objects.filter(employee=emp, academic_year=ay)
    print(f'Found {balances.count()} balances')
    for bal in balances:
        print(f'  {bal.leave_type.code} - {bal.leave_type.name}: {bal.remaining_days}/{bal.total_days}')
