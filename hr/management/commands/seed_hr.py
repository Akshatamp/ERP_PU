import random
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import CustomUser
from academic.models import AcademicYear, Department
from hr.models import (
    Designation, Employee, LeaveType, LeaveBalance, LeaveApplication,
    SalaryComponent, SalaryStructure
)
import datetime

class Command(BaseCommand):
    help = 'Seed HR, Leave and Salary data'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding HR data...")

        # 1. Create Designations
        default_dept = Department.objects.filter(code='SCI').first() or Department.objects.first()
        designations_data = [
            ('Professor', 'PROF', default_dept, 150000, 250000),
            ('Associate Professor', 'ASSO_PROF', default_dept, 100000, 150000),
            ('Assistant Professor', 'ASST_PROF', default_dept, 50000, 100000),
            ('Lab Assistant', 'LAB_ASST', default_dept, 20000, 40000),
            ('Clerk', 'CLERK', None, 15000, 30000),
        ]
        
        designations = {}
        for title, code, dept, mins, maxs in designations_data:
            desig, _ = Designation.objects.get_or_create(
                code=code,
                defaults={'title': title, 'department': dept, 'min_salary': mins, 'max_salary': maxs}
            )
            designations[code] = desig

        # 2. Create Salary Components
        components_data = [
            ('Basic Pay', 'BASIC', 'earning', 'fixed', 0, True),
            ('HRA', 'HRA', 'earning', 'percentage_of_basic', 40, False),
            ('DA', 'DA', 'earning', 'percentage_of_basic', 10, False),
            ('TA', 'TA', 'earning', 'fixed', 3000, False),
            ('PF', 'PF', 'deduction', 'percentage_of_basic', 12, True),
            ('Professional Tax', 'PT', 'deduction', 'fixed', 200, True),
            ('Income Tax', 'IT', 'deduction', 'fixed', 1000, False),
        ]
        
        for name, code, ctype, calctype, val, mandatory in components_data:
            SalaryComponent.objects.get_or_create(
                code=code,
                defaults={
                    'name': name, 'component_type': ctype, 
                    'calculation_type': calctype, 'calculation_value': val,
                    'is_mandatory': mandatory
                }
            )

        # 3. Salary Structure for Assistant Professor
        ay = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
        basic = Decimal(50000)
        hra = (Decimal(40) / 100) * basic # 20000
        da = (Decimal(10) / 100) * basic # 5000
        ta = Decimal(3000)
        pf = (Decimal(12) / 100) * basic # 6000
        pt = Decimal(200)
        it_tax = Decimal(1000)
        
        total_e = basic + hra + da + ta # 78000
        total_d = pf + pt + it_tax # 7200
        net = total_e - total_d # 70800
        
        SalaryStructure.objects.get_or_create(
            designation=designations['ASST_PROF'],
            academic_year=ay,
            defaults={
                'basic_pay': basic,
                'components': {
                    'HRA': {'type': 'percentage_of_basic', 'value': 40},
                    'DA': {'type': 'percentage_of_basic', 'value': 10},
                    'TA': {'type': 'fixed', 'value': 3000},
                    'PF': {'type': 'percentage_of_basic', 'value': 12},
                    'PT': {'type': 'fixed', 'value': 200},
                    'IT': {'type': 'fixed', 'value': 1000},
                },
                'total_earnings': total_e,
                'total_deductions': total_d,
                'net_salary': net
            }
        )

        # 4. Leave Types
        leave_types_data = [
            ('Casual Leave', 'CL', 12, True),
            ('Sick Leave', 'SL', 10, True),
            ('Earned Leave', 'EL', 15, True),
            ('Medical Leave', 'ML', 5, True),
            ('Loss of Pay', 'LOP', 0, False),
        ]
        ltypes = {}
        for name, code, days, is_paid in leave_types_data:
            lt, _ = LeaveType.objects.get_or_create(
                code=code,
                defaults={'name': name, 'total_days': days, 'is_paid': is_paid}
            )
            ltypes[code] = lt

        # 5. Create Employee profiles for Faculty and Admin Staff
        admin = CustomUser.objects.filter(role__name='super_admin').first()

        # Department mapping based on username prefix
        sci_dept = Department.objects.filter(code='SCI').first()
        com_dept = Department.objects.filter(code='COM').first()
        default_dept = sci_dept or com_dept or Department.objects.first()

        def get_department_for_user(user):
            username = user.username.lower()
            if 'sci' in username:
                return sci_dept or default_dept
            elif 'com' in username:
                return com_dept or default_dept
            return default_dept

        # Also include admin roles that should have Employee records
        admin_roles = ['principal', 'hr_manager', 'hod', 'admin_staff', 'faculty', 'accountant']
        admin_users = CustomUser.objects.filter(role__name__in=admin_roles)

        employees = []

        # Create Employee records for admin users (faculty, principal, hr_manager, etc.)
        for user in admin_users:
            # Determine designation based on role
            if user.role.name == 'faculty':
                designation = designations['ASST_PROF']
            elif user.role.name == 'principal':
                designation = designations.get('PROF', designations['ASST_PROF'])
            elif user.role.name == 'hr_manager':
                designation = designations.get('CLERK', designations['ASST_PROF'])
            elif user.role.name == 'hod':
                designation = designations.get('PROF', designations['ASST_PROF'])
            else:
                designation = designations['ASST_PROF']

            emp, created = Employee.objects.get_or_create(
                user=user,
                defaults={
                    'employee_id': f"EMP2025{random.randint(1000, 9999)}",
                    'department': get_department_for_user(user),
                    'designation': designation,
                    'date_of_joining': timezone.now().date(),
                    'status': 'active',
                    'created_by': admin
                }
            )
            employees.append(emp)
        
        # Fix departments for existing employees that are in wrong department
        for emp in Employee.objects.all():
            correct_dept = get_department_for_user(emp.user)
            if correct_dept and emp.department != correct_dept:
                emp.department = correct_dept
                emp.save(update_fields=['department'])
                self.stdout.write(f"  Fixed department for {emp.employee_id} -> {correct_dept.code}")
            
            # Initialize Balance
            for code, lt in ltypes.items():
                LeaveBalance.objects.get_or_create(
                    employee=emp,
                    leave_type=lt,
                    academic_year=ay,
                    defaults={'total_days': lt.total_days}
                )

        # 6. Sample Leave Applications
        if employees:
            emp1 = employees[0]
            # Approved CL
            LeaveApplication.objects.create(
                employee=emp1,
                leave_type=ltypes['CL'],
                from_date=timezone.now().date(),
                to_date=timezone.now().date() + datetime.timedelta(days=1),
                total_days=2,
                reason="Personal work",
                contact_during_leave="9876543210",
                status='approved',
                approved_by=admin,
                approved_at=timezone.now()
            )
            # Update used days
            lb = LeaveBalance.objects.get(employee=emp1, leave_type=ltypes['CL'], academic_year=ay)
            lb.used_days = 2
            lb.save()

            # Pending SL
            if len(employees) > 1:
                LeaveApplication.objects.create(
                    employee=employees[1],
                    leave_type=ltypes['SL'],
                    from_date=timezone.now().date() + datetime.timedelta(days=10),
                    to_date=timezone.now().date() + datetime.timedelta(days=10),
                    total_days=1,
                    reason="Medical checkup",
                    contact_during_leave="9876543211",
                    status='pending'
                )

        self.stdout.write(self.style.SUCCESS("All HR data seeded successfully."))
