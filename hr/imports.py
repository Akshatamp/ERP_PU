"""
Excel bulk-import endpoints for Employees (Faculty/Staff).

GET  /api/hr/employees/import/template/  -> downloadable .xlsx template
POST /api/hr/employees/import/           -> validate (?preview=true) or import employees
"""

import random

from django.db import transaction
from django.utils import timezone

from accounts.models import CustomUser, Role
from accounts.permissions import IsSuperAdminOrHRManagerOrPrincipal
from academic.models import Department
from hr.models import Designation, Employee
from institution.models import get_current_institution
from utils.imports import BaseExcelImportView
from utils.xlsx import XLSXTemplateField, parse_date

EMPLOYEE_TEMPLATE_FIELDS = [
    XLSXTemplateField("First Name", "first_name", required=True),
    XLSXTemplateField("Last Name", "last_name", required=True),
    XLSXTemplateField("Email", "email", required=True),
    XLSXTemplateField("Role", "role", required=True,
                      choices=["faculty", "hod", "admin_staff", "accountant", "hr_manager"]),
    XLSXTemplateField("Employee ID", "employee_id"),
    XLSXTemplateField("Department Code", "department_code"),
    XLSXTemplateField("Designation Code", "designation_code"),
    XLSXTemplateField("Date of Joining", "date_of_joining", required=True, example="2025-08-01"),
    XLSXTemplateField("Date of Birth", "date_of_birth", example="1985-06-15"),
    XLSXTemplateField("Gender", "gender", choices=["male", "female", "other"]),
    XLSXTemplateField("Employment Type", "employment_type",
                      choices=["permanent", "contract", "temporary", "part_time", "guest"]),
    XLSXTemplateField("Qualification", "qualification"),
    XLSXTemplateField("Specialization", "specialization"),
    XLSXTemplateField("Experience Years", "experience_years"),
    XLSXTemplateField("Phone", "phone"),
    XLSXTemplateField("Address", "address"),
    XLSXTemplateField("PAN Number", "pan_number"),
    XLSXTemplateField("Aadhar Number", "aadhar_number"),
    XLSXTemplateField("Bank Name", "bank_name"),
    XLSXTemplateField("Bank Account Number", "bank_account_number"),
    XLSXTemplateField("Bank IFSC", "bank_ifsc"),
    XLSXTemplateField("Blood Group", "blood_group"),
    XLSXTemplateField("Emergency Contact Name", "emergency_contact_name"),
    XLSXTemplateField("Emergency Contact Phone", "emergency_contact_phone"),
    XLSXTemplateField("Status", "status",
                      choices=["active", "inactive", "resigned", "terminated", "retired", "on_leave"]),
]

TEMPLATE_NOTE = ("Fill one employee per row. Required columns: First Name, Last Name, Email, "
                 "Role, Date of Joining. The employee's login password is auto-generated "
                 "from their date of birth (Emp@DDMMYYYY).")

REQUESTER_ALLOWED_ROLES = {
    'super_admin': {'faculty', 'hod', 'admin_staff', 'accountant', 'hr_manager'},
    'principal': {'faculty', 'hod'},
    'hr_manager': {'faculty', 'admin_staff', 'accountant'},
}


class EmployeeImportView(BaseExcelImportView):
    permission_classes = [IsSuperAdminOrHRManagerOrPrincipal]
    template_fields = EMPLOYEE_TEMPLATE_FIELDS
    template_filename = "employees_import_template.xlsx"
    template_sheet_title = "Employees Import"
    template_note = TEMPLATE_NOTE

    def process_rows(self, rows, report, request, save):
        seen_emails = set()
        seen_employee_ids = set()

        for row in rows:
            row_no = row.pop('_row')
            payload, errors = self.build_payload(row, request)

            email = row.get('email')
            if email:
                norm_email = str(email).strip().lower()
                if norm_email in seen_emails:
                    errors.append(f"Duplicate email '{email}' within the file")
                seen_emails.add(norm_email)

            employee_id = row.get('employee_id')
            if employee_id:
                norm_emp_id = str(employee_id).strip()
                if norm_emp_id in seen_employee_ids:
                    errors.append(f"Duplicate Employee ID '{employee_id}' within the file")
                seen_employee_ids.add(norm_emp_id)

            if errors:
                report.add_error(row_no, '; '.join(errors))
                continue

            if save:
                try:
                    with transaction.atomic():
                        self.create_employee(payload, request)
                except Exception as exc:
                    report.add_error(row_no, str(exc))
                    continue
            report.add_ok(row_no, created=True)

    def create_employee(self, payload, request):
        institution = get_current_institution()
        user_role = Role.objects.get(name=payload['role_name'])

        username = payload['email'].lower()
        password = payload['password']

        user = CustomUser.objects.create_user(
            email=payload['email'],
            username=username,
            first_name=payload['first_name'],
            last_name=payload['last_name'],
            role=user_role,
            password=password,
            phone=payload.get('phone', ''),
            institution=institution,
            is_active=True,
            is_verified=True,
        )

        employee_id = payload.get('employee_id')
        if not employee_id:
            employee_id = self.generate_employee_id()

        Employee.objects.create(
            user=user,
            employee_id=employee_id,
            department_id=payload.get('department'),
            designation_id=payload.get('designation'),
            date_of_joining=payload['date_of_joining'],
            date_of_birth=payload.get('date_of_birth'),
            gender=payload.get('gender', ''),
            employment_type=payload.get('employment_type', 'permanent'),
            qualification=payload.get('qualification', ''),
            specialization=payload.get('specialization', ''),
            experience_years=payload.get('experience_years', 0),
            phone=payload.get('phone', ''),
            address=payload.get('address', ''),
            pan_number=payload.get('pan_number', ''),
            aadhar_number=payload.get('aadhar_number', ''),
            bank_name=payload.get('bank_name', ''),
            bank_account_number=payload.get('bank_account_number', ''),
            bank_ifsc=payload.get('bank_ifsc', ''),
            blood_group=payload.get('blood_group', ''),
            emergency_contact_name=payload.get('emergency_contact_name', ''),
            emergency_contact_phone=payload.get('emergency_contact_phone', ''),
            status=payload.get('status', 'active'),
            created_by=request.user,
        )

    @staticmethod
    def generate_employee_id():
        year = timezone.now().year
        for _ in range(10):
            emp_id = f"EMP{year}{random.randint(1000, 9999)}"
            if not Employee.objects.filter(employee_id=emp_id).exists():
                return emp_id
        import time
        return f"EMP{year}{int(time.time() * 1000) % 10000:04d}"

    def build_payload(self, row, request):
        errors = []
        for field in self.template_fields:
            message = field.validate(row.get(field.key))
            if message:
                errors.append(message)

        email = str(row.get('email')).strip().lower()
        if CustomUser.objects.filter(email=email).exists():
            errors.append(f"A user with email '{email}' already exists")

        role_name = str(row.get('role')).strip().lower()
        allowed = REQUESTER_ALLOWED_ROLES.get(request.user.role.name, set())
        if role_name and role_name not in allowed:
            allowed_display = ', '.join(sorted(allowed)) or 'none'
            errors.append(
                f"Your role cannot create '{role_name}' accounts. Allowed roles: {allowed_display}"
            )

        department = None
        dept_code = row.get('department_code')
        if dept_code:
            department = Department.objects.filter(code=str(dept_code).strip()).first()
            if not department:
                errors.append(f"Department '{dept_code}' not found")

        designation = None
        designation_code = row.get('designation_code')
        if designation_code:
            designation = Designation.objects.filter(code=str(designation_code).strip()).first()
            if not designation:
                errors.append(f"Designation '{designation_code}' not found")

        date_of_joining = None
        try:
            date_of_joining = parse_date(row.get('date_of_joining'), 'Date of Joining')
        except ValueError as exc:
            errors.append(str(exc))

        date_of_birth = None
        try:
            date_of_birth = parse_date(row.get('date_of_birth'), 'Date of Birth')
        except ValueError as exc:
            errors.append(str(exc))

        experience_years = row.get('experience_years')
        if experience_years:
            try:
                experience_years = float(str(experience_years).strip())
            except ValueError:
                errors.append("Experience Years must be a number")
        else:
            experience_years = 0

        if errors:
            return None, errors

        if date_of_birth:
            password = f"Emp@{date_of_birth.strftime('%d%m%Y')}"
        else:
            password = "Emp@12345"

        payload = {
            'first_name': str(row.get('first_name')).strip(),
            'last_name': str(row.get('last_name')).strip(),
            'email': email,
            'role_name': role_name,
            'date_of_joining': date_of_joining,
            'experience_years': experience_years,
            'password': password,
        }

        if row.get('employee_id'):
            payload['employee_id'] = str(row.get('employee_id')).strip()
        if department:
            payload['department'] = department.id
        if designation:
            payload['designation'] = designation.id
        if date_of_birth:
            payload['date_of_birth'] = date_of_birth
        gender = row.get('gender')
        if gender:
            payload['gender'] = str(gender).strip().lower()
        employment_type = row.get('employment_type')
        if employment_type:
            payload['employment_type'] = str(employment_type).strip().lower()
        status = row.get('status')
        if status:
            payload['status'] = str(status).strip().lower()

        for key in ('qualification', 'specialization', 'phone', 'address', 'pan_number',
                    'aadhar_number', 'bank_name', 'bank_account_number', 'bank_ifsc',
                    'blood_group', 'emergency_contact_name', 'emergency_contact_phone'):
            value = row.get(key)
            if value:
                payload[key] = str(value).strip()

        return payload, []
