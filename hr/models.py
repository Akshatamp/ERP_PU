from django.db import models
from django.core.exceptions import ValidationError
from accounts.models import CustomUser
from academic.models import Department, AcademicYear
from institution.models import InstitutionAwareModel

class Designation(InstitutionAwareModel):
    title = models.CharField(max_length=200)
    code = models.CharField(max_length=30)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='designations')
    description = models.TextField(blank=True)
    min_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    max_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [['code', 'institution']]

    def __str__(self):
        return self.title

class Employee(InstitutionAwareModel):
    TYPE_CHOICES = [
        ('permanent', 'Permanent'),
        ('contract', 'Contract'),
        ('temporary', 'Temporary'),
        ('part_time', 'Part Time'),
        ('guest', 'Guest Faculty')
    ]
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('resigned', 'Resigned'),
        ('terminated', 'Terminated'),
        ('retired', 'Retired'),
        ('on_leave', 'On Leave')
    ]
    GENDER_CHOICES = [('male', 'Male'), ('female', 'Female'), ('other', 'Other')]

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='employee_profile')
    employee_id = models.CharField(max_length=30, unique=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='employees', null=True, blank=True)
    designation = models.ForeignKey(Designation, on_delete=models.SET_NULL, null=True, blank=True, related_name='employees')
    date_of_joining = models.DateField()
    date_of_leaving = models.DateField(null=True, blank=True)
    employment_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='permanent')
    qualification = models.CharField(max_length=200, blank=True)
    specialization = models.CharField(max_length=200, blank=True)
    experience_years = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    previous_employer = models.CharField(max_length=200, blank=True)
    pan_number = models.CharField(max_length=20, blank=True)
    aadhar_number = models.CharField(max_length=20, blank=True)
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_number = models.CharField(max_length=50, blank=True)
    bank_ifsc = models.CharField(max_length=20, blank=True)
    blood_group = models.CharField(max_length=10, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=200, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    photo = models.ImageField(upload_to='employees/photos/', blank=True, null=True)
    resume = models.FileField(upload_to='employees/resumes/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_employees')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.employee_id

    def save(self, *args, **kwargs):
        # Keep is_active in sync with status to prevent data drift
        self.is_active = (self.status == 'active')
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-created_at']

class Recruitment(InstitutionAwareModel):
    STATUS_CHOICES = [('open', 'Open'), ('closed', 'Closed'), ('on_hold', 'On Hold'), ('filled', 'Filled')]
    position = models.CharField(max_length=200)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='recruitments')
    designation = models.ForeignKey(Designation, on_delete=models.SET_NULL, null=True, blank=True, related_name='recruitments')
    vacancy_count = models.IntegerField(default=1)
    description = models.TextField(blank=True)
    required_qualification = models.TextField(blank=True)
    required_experience = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    salary_range_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    salary_range_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    last_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_recruitments')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.position} - {self.department.name}"

class LeaveType(InstitutionAwareModel):
    APP_CHOICES = [('all', 'All'), ('faculty', 'Faculty'), ('non_faculty', 'Non-Faculty')]
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20)
    total_days = models.IntegerField(default=0)
    is_carry_forward = models.BooleanField(default=False)
    max_carry_forward_days = models.IntegerField(default=0)
    is_paid = models.BooleanField(default=True)
    applicable_to = models.CharField(max_length=20, choices=APP_CHOICES, default='all')
    requires_proof = models.BooleanField(default=False, help_text='Requires proof/documents for approval')
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [['code', 'institution']]

    def __str__(self):
        return f"{self.code} - {self.name}"

class LeaveBalance(InstitutionAwareModel):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='leave_balances')
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name='balances')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='leave_balances')
    total_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    used_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    carry_forward_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('employee', 'leave_type', 'academic_year')

    @property
    def balance_days(self):
        return (self.total_days + self.carry_forward_days) - self.used_days

    def __str__(self):
        return f"{self.employee.employee_id} - {self.leave_type.code} - Balance: {self.balance_days}"

class LeaveApplication(InstitutionAwareModel):
    STATUS_CHOICES = [('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected'), ('cancelled', 'Cancelled')]
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='leave_applications')
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name='applications')
    from_date = models.DateField()
    to_date = models.DateField()
    total_days = models.DecimalField(max_digits=5, decimal_places=1)
    reason = models.TextField()
    contact_during_leave = models.CharField(max_length=20, blank=True)
    address_during_leave = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    applied_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_leaves')
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)

    def clean(self):
        if self.from_date and self.to_date and self.to_date < self.from_date:
            raise ValidationError("To date cannot be before from date")

    def __str__(self):
        return f"{self.employee.employee_id} - {self.leave_type.code} - {self.from_date} to {self.to_date}"

class SalaryComponent(InstitutionAwareModel):
    TYPE_CHOICES = [('earning', 'Earning'), ('deduction', 'Deduction')]
    CALC_CHOICES = [('fixed', 'Fixed'), ('percentage_of_basic', '% of Basic'), ('percentage_of_gross', '% of Gross')]
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20)
    component_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='earning')
    calculation_type = models.CharField(max_length=20, choices=CALC_CHOICES, default='fixed')
    calculation_value = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    is_mandatory = models.BooleanField(default=False)
    display_order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [['code', 'institution']]

    def __str__(self):
        return f"{self.code} - {self.name}"

class SalaryStructure(InstitutionAwareModel):
    designation = models.ForeignKey(Designation, on_delete=models.SET_NULL, null=True, blank=True, related_name='salary_structures')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='salary_structures')
    basic_pay = models.DecimalField(max_digits=12, decimal_places=2)
    components = models.JSONField(default=dict)
    total_earnings = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('designation', 'academic_year')

    def calculate_totals(self):
        """Calculate total earnings, deductions, and net salary based on components"""
        from .models import SalaryComponent

        total_earnings = float(self.basic_pay)
        total_deductions = 0
        actual_basic_pay = float(self.basic_pay)

        # Check if there's a basic salary component that should replace the basic_pay
        for code, comp_data in self.components.items():
            if code and ('BASIC' in code.upper() or 'basic' in code.lower()):
                if comp_data.get('value'):
                    actual_basic_pay = float(comp_data['value'])
                    total_earnings = actual_basic_pay
                    break

        # Calculate all components
        for code, comp_data in self.components.items():
            # Skip basic salary components (already handled)
            if code and ('BASIC' in code.upper() or 'basic' in code.lower()):
                continue

            value = comp_data.get('value', 0)
            calc_type = comp_data.get('type', 'fixed')

            if calc_type == 'fixed':
                calculated_value = float(value)
            else:  # percentage_of_basic
                calculated_value = (actual_basic_pay * float(value)) / 100

            # Need to determine if this is earning or deduction
            # Look up the component to get its type
            try:
                component = SalaryComponent.objects.get(code=code)
                if component.component_type == 'earning':
                    total_earnings += calculated_value
                else:
                    total_deductions += calculated_value
            except SalaryComponent.DoesNotExist:
                # If component not found, default to earning
                total_earnings += calculated_value

        self.total_earnings = total_earnings
        self.total_deductions = total_deductions
        self.net_salary = total_earnings - total_deductions

    def save(self, *args, **kwargs):
        # Calculate totals before saving
        self.calculate_totals()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.designation.title} - {self.academic_year} - Net: {self.net_salary}"

class Payroll(InstitutionAwareModel):
    STATUS_CHOICES = [('draft', 'Draft'), ('processed', 'Processed'), ('paid', 'Paid'), ('cancelled', 'Cancelled')]
    MODE_CHOICES = [('bank_transfer', 'Bank Transfer'), ('cheque', 'Cheque'), ('cash', 'Cash')]
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name='payrolls')
    salary_structure = models.ForeignKey(SalaryStructure, on_delete=models.PROTECT, related_name='payrolls')
    month = models.IntegerField()
    year = models.IntegerField()
    basic_pay = models.DecimalField(max_digits=12, decimal_places=2)
    earnings = models.JSONField(default=dict)
    total_earnings = models.DecimalField(max_digits=12, decimal_places=2)
    deductions = models.JSONField(default=dict)
    total_deductions = models.DecimalField(max_digits=12, decimal_places=2)
    leave_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_salary = models.DecimalField(max_digits=12, decimal_places=2)
    paid_days = models.IntegerField(default=30)
    unpaid_days = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    payment_date = models.DateField(null=True, blank=True)
    payment_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='bank_transfer')
    processed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='processed_payrolls')
    processed_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('employee', 'month', 'year')

    def __str__(self):
        return f"{self.employee.employee_id} - {self.month}/{self.year} - {self.net_salary}"

class Payslip(InstitutionAwareModel):
    payroll = models.OneToOneField(Payroll, on_delete=models.CASCADE, related_name='payslip')
    payslip_number = models.CharField(max_length=50, unique=True)
    generated_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.payslip_number

# Phase 2: Multi-Level Leave Approval
class LeaveApprovalChain(InstitutionAwareModel):
    STATUS_CHOICES = [('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected'), ('skipped', 'Skipped')]
    LEVEL_CHOICES = [(1, 'HOD'), (2, 'Principal'), (3, 'Vice Principal')]

    leave_application = models.ForeignKey(LeaveApplication, on_delete=models.CASCADE, related_name='approval_chain')
    level = models.IntegerField(choices=LEVEL_CHOICES)
    approver = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='leave_approvals')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    remarks = models.TextField(blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('leave_application', 'level')
        ordering = ['level']

    def __str__(self):
        return f"{self.leave_application} - Level {self.level} - {self.status}"

# Phase 3: Employee Document Management
class EmployeeDocument(InstitutionAwareModel):
    DOC_TYPE_CHOICES = [
        ('educational', 'Educational Certificate'),
        ('experience', 'Experience Certificate'),
        ('pan', 'PAN Card'),
        ('aadhar', 'Aadhar Card'),
        ('bank_proof', 'Bank Proof'),
        ('joining_letter', 'Joining Letter'),
        ('nd_a', 'NDA/Agreement'),
        ('other', 'Other')
    ]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='documents')
    document_type = models.CharField(max_length=50, choices=DOC_TYPE_CHOICES)
    file = models.FileField(upload_to='employee/documents/%Y/%m/')
    file_name = models.CharField(max_length=200, blank=True)
    file_size = models.IntegerField(default=0)  # in KB
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_employee_docs')
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.employee.employee_id} - {self.document_type}"

# Phase 4: Employee Exit & F&F Settlement
class EmployeeResignation(InstitutionAwareModel):
    STATUS_CHOICES = [('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected'), ('withdrawn', 'Withdrawn')]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='resignations')
    notice_date = models.DateField(help_text='Date when resignation was submitted')
    resignation_date = models.DateField(help_text='Last working day')
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='approved_resignations')
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee.employee_id} - Resignation - {self.resignation_date}"

class ClearanceCertificate(InstitutionAwareModel):
    RESOLUTION_CHOICES = [('cleared', 'Cleared'), ('pending', 'Pending'), ('hold', 'Hold')]
    DEPT_CHOICES = [('library', 'Library'), ('it', 'IT'), ('admin', 'Administration'), ('dept', 'Department'), ('accounts', 'Accounts'), ('hostel', 'Hostel')]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='clearances')
    department = models.CharField(max_length=50, choices=DEPT_CHOICES)
    status = models.CharField(max_length=20, choices=RESOLUTION_CHOICES, default='pending')
    remarks = models.TextField(blank=True)
    cleared_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='cleared_clearances')
    cleared_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.employee.employee_id} - {self.department} - {self.status}"

class FinalSettlement(InstitutionAwareModel):
    MODE_CHOICES = [('bank_transfer', 'Bank Transfer'), ('cheque', 'Cheque'), ('cash', 'Cash')]
    STATUS_CHOICES = [('pending', 'Pending'), ('processed', 'Processed'), ('paid', 'Paid')]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='settlements')
    settlement_date = models.DateField()
    total_payable = models.DecimalField(max_digits=12, decimal_places=2)
    deductions = models.JSONField(default=dict, blank=True)
    net_amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='bank_transfer')
    payment_reference = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='processed')
    processed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='processed_settlements')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.employee.employee_id} - Settlement - {self.net_amount}"

# Phase 5: Performance Management
class PerformanceCycle(InstitutionAwareModel):
    name = models.CharField(max_length=100)
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='performance_cycles')
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.academic_year}"

class PerformanceReview(InstitutionAwareModel):
    RATING_CHOICES = [(1, 'Poor'), (2, 'Below Average'), (3, 'Average'), (4, 'Good'), (5, 'Excellent')]
    STATUS_CHOICES = [('draft', 'Draft'), ('submitted', 'Submitted'), ('reviewed', 'Reviewed')]

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='performance_reviews')
    cycle = models.ForeignKey(PerformanceCycle, on_delete=models.CASCADE, related_name='reviews')
    reviewer = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='reviews_given')
    rating = models.IntegerField(choices=RATING_CHOICES)
    strengths = models.TextField(blank=True)
    areas_for_improvement = models.TextField(blank=True)
    comments = models.TextField(blank=True)
    goals_for_next_period = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('employee', 'cycle')

    def __str__(self):
        return f"{self.employee.employee_id} - {self.cycle.name} - Rating: {self.rating}"
