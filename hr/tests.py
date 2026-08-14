from django.test import TestCase
import io

from openpyxl import Workbook
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import Department
from hr.models import Designation, Employee

EMPLOYEE_HEADERS = [
    "First Name", "Last Name", "Email", "Role", "Employee ID", "Department Code",
    "Designation Code", "Date of Joining", "Date of Birth", "Gender", "Employment Type",
    "Qualification", "Specialization", "Experience Years", "Phone", "Address", "PAN Number",
    "Aadhar Number", "Bank Name", "Bank Account Number", "Bank IFSC", "Blood Group",
    "Emergency Contact Name", "Emergency Contact Phone", "Status",
]


def _make_employees_xlsx(rows):
    wb = Workbook()
    ws = wb.active
    ws.append(EMPLOYEE_HEADERS)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    buf.name = 'employees.xlsx'
    return buf


def _employee_row(**overrides):
    row = [''] * len(EMPLOYEE_HEADERS)
    row[EMPLOYEE_HEADERS.index('First Name')] = 'John'
    row[EMPLOYEE_HEADERS.index('Last Name')] = 'Doe'
    row[EMPLOYEE_HEADERS.index('Email')] = 'john@import.com'
    row[EMPLOYEE_HEADERS.index('Role')] = 'faculty'
    row[EMPLOYEE_HEADERS.index('Date of Joining')] = '2025-08-01'
    for header, value in overrides.items():
        row[EMPLOYEE_HEADERS.index(header)] = value
    return row


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class EmployeeImportTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Import College', short_name='IC')
        set_current_institution(self.institution)

        roles = ['super_admin', 'principal', 'hod', 'faculty', 'admin_staff', 'hr_manager']
        self.roles = {}
        for idx, name in enumerate(roles, start=1):
            self.roles[name] = Role.objects.create(name=name, hierarchy_level=idx)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@import.com', role=self.roles['super_admin'],
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.designation = Designation.objects.create(title='Professor', code='PROF')

    def test_template_download(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/hr/employees/import/template/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    def test_import_creates_employee_and_user(self):
        client = auth_client(self.super_admin)
        buf = _make_employees_xlsx([
            _employee_row(**{
                'Department Code': 'SCI', 'Designation Code': 'PROF',
                'Phone': '9876543210', 'Date of Birth': '1985-06-15',
            }),
        ])
        response = client.post('/api/hr/employees/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(response.data['errors'], [], response.data)
        employee = Employee.objects.get()
        self.assertEqual(employee.department, self.department)
        self.assertEqual(employee.designation, self.designation)
        self.assertTrue(employee.employee_id.startswith('EMP'))
        user = CustomUser.objects.get(email='john@import.com')
        self.assertEqual(user.role.name, 'faculty')
        self.assertTrue(user.check_password('Emp@15061985'))

    def test_import_skips_duplicate_email_within_file(self):
        client = auth_client(self.super_admin)
        buf = _make_employees_xlsx([
            _employee_row(Email='dupe@import.com'),
            _employee_row(Email='dupe@import.com'),
        ])
        response = client.post('/api/hr/employees/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn('Duplicate email', response.data['errors'][0]['message'])
        self.assertEqual(Employee.objects.count(), 1)

    def test_hr_manager_can_create_faculty(self):
        hr_manager = CustomUser.objects.create(
            username='hr', email='hr@import.com', role=self.roles['hr_manager'],
            institution=self.institution, first_name='HR', last_name='Manager'
        )
        client = auth_client(hr_manager)
        buf = _make_employees_xlsx([_employee_row()])
        response = client.post('/api/hr/employees/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(Employee.objects.count(), 1)

    def test_hr_manager_cannot_create_hod(self):
        hr_manager = CustomUser.objects.create(
            username='hr', email='hr@import.com', role=self.roles['hr_manager'],
            institution=self.institution, first_name='HR', last_name='Manager'
        )
        client = auth_client(hr_manager)
        buf = _make_employees_xlsx([_employee_row(Role='hod')])
        response = client.post('/api/hr/employees/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn("cannot create 'hod' accounts", response.data['errors'][0]['message'])
        self.assertEqual(Employee.objects.count(), 0)
