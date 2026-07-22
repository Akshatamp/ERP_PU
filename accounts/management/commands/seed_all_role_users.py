from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password
from accounts.models import CustomUser, Role
from academic.models import Department
from hr.models import Employee, Designation
from student.models import Student
from django.db import transaction


class Command(BaseCommand):
    help = 'Seed all role users with known credentials for testing'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Seeding all role users...'))
        
        # Get or create roles
        role_map = self.get_or_create_roles()
        
        # Get or create CSE department
        cse_dept = Department.objects.filter(code='CSE').first()
        if not cse_dept:
            cse_dept = Department.objects.create(
                code='CSE',
                name='Computer Science and Engineering',
                description='Department of Computer Science and Engineering'
            )
            self.stdout.write(self.style.WARNING(f'Created CSE Department'))
        
        # Seed users
        users_data = []
        
        # 1. Principal
        principal = self.create_or_update_user(
            username='principal',
            email='principal@collegeerp.com',
            password='Principal@123',
            role=role_map['principal'],
            first_name='Dr. Principal',
            last_name='Singh',
            is_staff=True
        )
        users_data.append(('Principal', principal.email, 'Principal@123'))
        
        # 2. HOD (CSE)
        hod = self.create_or_update_user(
            username='hod_cse',
            email='hod.cse@collegeerp.com',
            password='Hod@123',
            role=role_map['hod'],
            first_name='Dr. Rajesh',
            last_name='Kumar',
            is_staff=True
        )
        # Create or update Employee profile for HOD
        self.create_or_update_employee(
            user=hod,
            department=cse_dept,
            designation_title='Professor',
            employee_id='EMP001'
        )
        # Update department HOD
        cse_dept.hod = hod
        cse_dept.save()
        users_data.append(('HOD (CSE)', hod.email, 'Hod@123'))
        
        # 3. Faculty (CSE)
        faculty = self.create_or_update_user(
            username='faculty_cse',
            email='faculty.cse@collegeerp.com',
            password='Faculty@123',
            role=role_map['faculty'],
            first_name='Prof. Anita',
            last_name='Sharma',
            is_staff=True
        )
        # Create or update Employee profile for Faculty
        self.create_or_update_employee(
            user=faculty,
            department=cse_dept,
            designation_title='Assistant Professor',
            employee_id='EMP002'
        )
        users_data.append(('Faculty (CSE)', faculty.email, 'Faculty@123'))
        
        # 4. Admin Staff
        admin_staff = self.create_or_update_user(
            username='admin_staff',
            email='admin.staff@collegeerp.com',
            password='AdminStaff@123',
            role=role_map['admin_staff'],
            first_name='Ramesh',
            last_name='Patil',
            is_staff=True
        )
        # Create or update Employee profile for Admin Staff
        self.create_or_update_employee(
            user=admin_staff,
            department=cse_dept,
            designation_title='Admin Officer',
            employee_id='EMP003'
        )
        users_data.append(('Admin Staff', admin_staff.email, 'AdminStaff@123'))
        
        # 5. Accountant
        accountant = self.create_or_update_user(
            username='accountant',
            email='accountant@collegeerp.com',
            password='Accountant@123',
            role=role_map['accountant'],
            first_name='Suresh',
            last_name='Jain',
            is_staff=True
        )
        # Create or update Employee profile for Accountant
        self.create_or_update_employee(
            user=accountant,
            department=cse_dept,
            designation_title='Accountant',
            employee_id='EMP004'
        )
        users_data.append(('Accountant', accountant.email, 'Accountant@123'))
        
        # 6. HR Manager
        hr_manager = self.create_or_update_user(
            username='hr_manager',
            email='hr@collegeerp.com',
            password='Hr@123',
            role=role_map['hr_manager'],
            first_name='Priya',
            last_name='Menon',
            is_staff=True
        )
        # Create or update Employee profile for HR Manager
        self.create_or_update_employee(
            user=hr_manager,
            department=cse_dept,
            designation_title='HR Manager',
            employee_id='EMP005'
        )
        users_data.append(('HR Manager', hr_manager.email, 'Hr@123'))
        
        # 7. Student (update existing)
        student_user = self.update_existing_student()
        if student_user:
            users_data.append(('Student', student_user.email, 'Student@123'))
        else:
            self.stdout.write(self.style.WARNING('No existing student found to update'))
        
        # Print table
        self.print_credentials_table(users_data)
        
        self.stdout.write(self.style.SUCCESS('All role users seeded successfully!'))

    def get_or_create_roles(self):
        """Get or create all required roles"""
        role_data = {
            'super_admin': {'description': 'Super Admin role', 'display_name': 'Super Admin', 'hierarchy_level': 1},
            'principal': {'description': 'Principal role', 'display_name': 'Principal', 'hierarchy_level': 2},
            'hod': {'description': 'Head of Department role', 'display_name': 'HOD', 'hierarchy_level': 3},
            'hr_manager': {'description': 'HR Manager role', 'display_name': 'HR Manager', 'hierarchy_level': 4},
            'admin_staff': {'description': 'Admin Staff role', 'display_name': 'Admin Staff', 'hierarchy_level': 5},
            'accountant': {'description': 'Accountant role', 'display_name': 'Accountant', 'hierarchy_level': 6},
            'faculty': {'description': 'Faculty role', 'display_name': 'Faculty', 'hierarchy_level': 7},
            'student': {'description': 'Student role', 'display_name': 'Student', 'hierarchy_level': 8},
        }
        role_map = {}

        for role_name, defaults in role_data.items():
            role, created = Role.objects.get_or_create(
                name=role_name,
                defaults=defaults
            )
            if created:
                self.stdout.write(self.style.WARNING(f'Created role: {role_name}'))
            role_map[role_name] = role

        return role_map

    def create_or_update_user(self, username, email, password, role, first_name, last_name, is_staff=False):
        """Create or update a user"""
        user, created = CustomUser.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'password': make_password(password),
                'role': role,
                'first_name': first_name,
                'last_name': last_name,
                'is_staff': is_staff,
                'is_active': True
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created user: {username}'))
        else:
            # Update existing user
            user.email = email
            user.password = make_password(password)
            user.role = role
            user.first_name = first_name
            user.last_name = last_name
            user.is_staff = is_staff
            user.is_active = True
            user.save()
            self.stdout.write(self.style.WARNING(f'Updated user: {username}'))
        
        return user

    def create_or_update_employee(self, user, department, designation_title, employee_id):
        """Create or update employee profile"""
        # Get or create designation
        designation, _ = Designation.objects.get_or_create(
            title=designation_title,
            defaults={'code': designation_title.upper().replace(' ', '_')}
        )
        
        employee, created = Employee.objects.get_or_create(
            user=user,
            defaults={
                'employee_id': employee_id,
                'department': department,
                'designation': designation,
                'date_of_joining': '2024-01-01',
                'is_active': True
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS(f'Created employee profile for: {user.username}'))
        else:
            # Update existing employee
            employee.employee_id = employee_id
            employee.department = department
            employee.designation = designation
            employee.is_active = True
            employee.save()
            self.stdout.write(self.style.WARNING(f'Updated employee profile for: {user.username}'))
        
        return employee

    def update_existing_student(self):
        """Update the first existing student with known credentials"""
        student = Student.objects.first()
        if not student:
            self.stdout.write(self.style.WARNING('No student found in database'))
            return None
        
        user = student.user
        if user:
            user.email = 'student1@collegeerp.com'
            user.username = 'student1'
            user.password = make_password('Student@123')
            user.is_active = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f'Updated student user: {user.username}'))
            return user
        
        return None

    def print_credentials_table(self, users_data):
        """Print a clean table of credentials"""
        self.stdout.write('\n' + '=' * 80)
        self.stdout.write(self.style.SUCCESS('CREDENTIALS TABLE'))
        self.stdout.write('=' * 80)
        
        # Header
        self.stdout.write(f"{'Role':<20} {'Email':<35} {'Password':<20}")
        self.stdout.write('-' * 80)
        
        # Rows
        for role, email, password in users_data:
            self.stdout.write(f"{role:<20} {email:<35} {password:<20}")
        
        self.stdout.write('=' * 80 + '\n')