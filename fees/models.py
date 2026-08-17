from django.db import models
from accounts.models import CustomUser
from academic.models import AcademicYear, Program
from student.models import Student
from institution.models import InstitutionAwareModel

class FeeComponent(InstitutionAwareModel):
    TYPE_CHOICES = [
        ('mandatory', 'Mandatory'),
        ('optional', 'Optional'),
        ('refundable', 'Refundable')
    ]

    name = models.CharField(max_length=100)
    code = models.CharField(max_length=30)  # Removed unique=True - now unique per institution
    fee_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='mandatory')
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['institution', 'code'], name='unique_fee_component_code_per_institution')
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"

class FeeStructure(InstitutionAwareModel):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='fee_structures')
    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name='fee_structures')
    year_number = models.IntegerField()
    fee_component = models.ForeignKey(FeeComponent, on_delete=models.PROTECT, related_name='fee_structures')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    due_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_fee_structures')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('academic_year', 'program', 'year_number', 'fee_component')

    def __str__(self):
        return f"{self.academic_year} - {self.program.code} - {self.year_label} - {self.fee_component.code}"

    @property
    def year_label(self):
        """Return formatted year label like 'Year I' or 'Year II'"""
        year_labels = {
            1: 'Year I',
            2: 'Year II',
            3: 'Year III',
            4: 'Year IV',
            5: 'Year V',
            6: 'Year VI'
        }
        return year_labels.get(self.year_number, f'Year {self.year_number}')

class FeeAssignment(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('partially_paid', 'Partially Paid'),
        ('paid', 'Paid'),
        ('waived', 'Waived'),
        ('refunded', 'Refunded')
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='fee_assignments')
    fee_structure = models.ForeignKey(FeeStructure, on_delete=models.PROTECT, related_name='assignments')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    original_amount = models.DecimalField(max_digits=12, decimal_places=2)
    concession_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    concession_reason = models.CharField(max_length=200, blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    assigned_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='assigned_fees')
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'fee_structure')

    def __str__(self):
        return f"{self.student.student_id} - {self.fee_structure.fee_component.code}"

    @property
    def paid_amount(self):
        total_paid = self.payments.filter(status='successful').aggregate(total=models.Sum('amount_paid'))['total'] or 0
        # Use get_model to avoid circular import issues
        from django.apps import apps
        FeeRefund = apps.get_model('fees', 'FeeRefund')
        total_refunded = FeeRefund.objects.filter(
            fee_payment__fee_assignment=self,
            status__in=['approved', 'processed']
        ).aggregate(total=models.Sum('refund_amount'))['total'] or 0
        return total_paid - total_refunded

    @property
    def remaining_balance(self):
        return self.amount - self.paid_amount

class FeePayment(InstitutionAwareModel):
    MODE_CHOICES = [
        ('cash', 'Cash'),
        ('cheque', 'Cheque'),
        ('online', 'Online'),
        ('dd', 'Demand Draft'),
        ('upi', 'UPI'),
        ('bank_transfer', 'Bank Transfer')
    ]
    STATUS_CHOICES = [
        ('successful', 'Successful'),
        ('failed', 'Failed'),
        ('pending', 'Pending'),
        ('refunded', 'Refunded')
    ]

    receipt_number = models.CharField(max_length=50)
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='fee_payments')
    fee_assignment = models.ForeignKey(FeeAssignment, on_delete=models.PROTECT, related_name='payments')
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2)
    payment_date = models.DateTimeField(auto_now_add=True)
    payment_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='online')
    transaction_id = models.CharField(max_length=200, blank=True)
    bank_name = models.CharField(max_length=100, blank=True)
    cheque_dd_number = models.CharField(max_length=50, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='successful')
    collected_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='collected_fees')
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.receipt_number

class Scholarship(InstitutionAwareModel):
    TYPE_CHOICES = [
        ('government', 'Government'),
        ('institutional', 'Institutional'),
        ('private', 'Private')
    ]

    name = models.CharField(max_length=200)
    code = models.CharField(max_length=30)  # Removed unique=True - now unique per institution
    scholarship_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='government')
    description = models.TextField(blank=True)
    concession_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    fixed_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    max_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    eligibility_criteria = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_till = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['institution', 'code'], name='unique_scholarship_code_per_institution')
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"

class StudentScholarship(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('applied', 'Applied'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('disbursed', 'Disbursed')
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='scholarships')
    scholarship = models.ForeignKey(Scholarship, on_delete=models.PROTECT, related_name='student_scholarships')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='student_scholarships')
    concession_amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='applied')
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_scholarships')
    approved_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'scholarship', 'academic_year')

    def __str__(self):
        return f"{self.student.student_id} - {self.scholarship.code}"

class FeeRefund(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('requested', 'Requested'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('processed', 'Processed')
    ]
    MODE_CHOICES = [
        ('bank_transfer', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('cash', 'Cash')
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='fee_refunds')
    fee_payment = models.ForeignKey(FeePayment, on_delete=models.PROTECT, related_name='refunds')
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='requested')
    refund_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default='bank_transfer')
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.student.student_id} - Refund {self.refund_amount}"
