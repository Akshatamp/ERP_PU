from django.db import models
from django.core.exceptions import ValidationError
from accounts.models import CustomUser
from academic.models import Department, Program, CourseYear, Section, AcademicYear, CourseSubject
from institution.models import InstitutionAwareModel

class ParentInfo(InstitutionAwareModel):
    father_name = models.CharField(max_length=200, blank=True)
    mother_name = models.CharField(max_length=200, blank=True)
    guardian_name = models.CharField(max_length=200, blank=True)
    father_occupation = models.CharField(max_length=100, blank=True)
    mother_occupation = models.CharField(max_length=100, blank=True)
    father_phone = models.CharField(max_length=20, blank=True)
    mother_phone = models.CharField(max_length=20, blank=True)
    guardian_phone = models.CharField(max_length=20, blank=True)
    father_email = models.EmailField(blank=True)
    annual_income = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Parent Info'
        verbose_name_plural = 'Parent Information'

    def __str__(self):
        return f"Parents of {getattr(self, 'student', 'N/A')}"

class Student(InstitutionAwareModel):
    ADMISSION_TYPE_CHOICES = [
        ('regular', 'Regular'),
        ('management', 'Management Quota'),
        ('migration', 'Migration'),
    ]
    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other')
    ]
    CATEGORY_CHOICES = [
        ('general', 'General'),
        ('obc', 'OBC'),
        ('sc', 'SC'),
        ('st', 'ST'),
        ('ews', 'EWS'),
        ('other', 'Other')
    ]
    STATUS_CHOICES = [
        ('admitted', 'Admitted'),
        ('enrolled', 'Enrolled'),
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('passed', 'Passed'),
        ('alumni', 'Alumni'),
        ('detained', 'Detained'),
        ('withdrawn', 'Withdrawn')
    ]

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='student_profile')
    student_id = models.CharField(max_length=30)
    roll_number = models.CharField(max_length=30, blank=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='students')
    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name='students')
    current_year = models.ForeignKey(CourseYear, on_delete=models.SET_NULL, null=True, related_name='students')
    current_section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    admission_date = models.DateField(null=True, blank=True)
    admission_type = models.CharField(max_length=20, choices=ADMISSION_TYPE_CHOICES)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    blood_group = models.CharField(max_length=10, blank=True)
    category = models.CharField(max_length=50, blank=True)
    nationality = models.CharField(max_length=50, default='Indian')
    religion = models.CharField(max_length=50, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    permanent_address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=200, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    photo = models.ImageField(upload_to='students/photos/', blank=True, null=True)
    parent_info = models.OneToOneField(ParentInfo, on_delete=models.SET_NULL, null=True, blank=True, related_name='student')
    admission_cycle = models.ForeignKey('admissions.AdmissionCycle', on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='admitted')
    is_active = models.BooleanField(default=True)
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.SET_NULL, null=True, related_name='students')
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_students')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['student_id']
        constraints = [
            models.UniqueConstraint(
                fields=['institution', 'student_id'],
                name='unique_institution_student_id'
            )
        ]

    def save(self, *args, **kwargs):
        if not self.roll_number and self.student_id:
            self.roll_number = self.student_id
        super().save(*args, **kwargs)

    def __str__(self):
        return self.student_id

class StudentAcademicRecord(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('detained', 'Detained')
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='academic_records')
    course_year = models.ForeignKey(CourseYear, on_delete=models.PROTECT, related_name='student_records')
    section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True)
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='student_records')
    total_marks = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    result_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_progress')
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('student', 'course_year')
        ordering = ['course_year__year_number']

    def __str__(self):
        return f"{self.student.student_id} - {self.course_year}"

class StudentSubjectRegistration(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('registered', 'Registered'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('withdrew', 'Withdrew')
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='subject_registrations')
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.CASCADE, related_name='student_registrations')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='subject_registrations', null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='registered')
    registered_at = models.DateTimeField(auto_now_add=True)

    # Carry-forward tracking
    is_carry_forward = models.BooleanField(default=False, help_text="Whether this is a failed subject from previous year")
    original_registration = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                              related_name='carry_forwards', help_text="Original failed registration")
    carry_forward_reason = models.CharField(max_length=50, blank=True,
                                           help_text="Reason for carry-forward (e.g., 'Failed', 'Withdrew')")

    class Meta:
        # Update unique constraint to be nullable-safe
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'course_subject', 'academic_year'],
                name='unique_student_subject_year',
                condition=models.Q(academic_year__isnull=False)
            )
        ]
        indexes = [
            models.Index(fields=['student', 'academic_year', 'status']),
            models.Index(fields=['student', 'status']),
        ]

    def __str__(self):
        year_info = f" ({self.academic_year.year})" if self.academic_year else ""
        carry_info = " [Carry Forward]" if self.is_carry_forward else ""
        return f"{self.student.student_id} - {self.course_subject}{year_info}{carry_info}"

class Document(InstitutionAwareModel):
    DOC_FOR_CHOICES = [
        ('student', 'Student'),
        ('employee', 'Employee')
    ]

    STUDENT_DOC_TYPES = [
        ('sslc_marksheet', 'SSLC / 10th Marksheet'),
        ('study_certificate', 'Study Certificate'),
        ('conduct_certificate', 'Conduct Certificate'),
        ('aadhar_card', 'Aadhar Card'),
        ('passport_photo', 'Passport Photo'),
        ('transfer_certificate', 'Transfer Certificate'),
        ('income_certificate', 'Income Certificate'),
        ('caste_certificate', 'Caste Certificate'),
        ('migration_certificate', 'Migration Certificate'),
        ('other', 'Other')
    ]

    EMPLOYEE_DOC_TYPES = [
        ('educational_certificate', 'Educational Certificate'),
        ('experience_certificate', 'Experience Certificate'),
        ('pan_card', 'PAN Card'),
        ('aadhar_card', 'Aadhar Card'),
        ('bank_details', 'Bank Details'),
        ('salary_slip_previous', 'Previous Salary Slip'),
        ('other', 'Other')
    ]

    doc_for = models.CharField(max_length=20, choices=DOC_FOR_CHOICES)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, null=True, blank=True, related_name='documents')
    employee = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True, blank=True, related_name='documents')
    document_type = models.CharField(max_length=50)
    file = models.FileField(upload_to='documents/%Y/%m/')
    file_name = models.CharField(max_length=200, blank=True)
    file_size = models.IntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_documents')
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.doc_for} - {self.document_type}"

class StudentLeave(InstitutionAwareModel):
    LEAVE_TYPE_CHOICES = [
        ('sick', 'Sick Leave'),
        ('personal', 'Personal Leave'),
        ('emergency', 'Emergency Leave'),
        ('medical', 'Medical Leave'),
        ('other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='leaves')
    leave_type = models.CharField(max_length=20, choices=LEAVE_TYPE_CHOICES)
    from_date = models.DateField()
    to_date = models.DateField()
    total_days = models.DecimalField(max_digits=4, decimal_places=1, editable=False)
    reason = models.TextField()
    document = models.FileField(upload_to='student/leaves/', blank=True, null=True)
    contact_number = models.CharField(max_length=20, blank=True)
    address_during_leave = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    rejection_reason = models.TextField(blank=True)
    approved_by = models.ForeignKey(CustomUser, null=True, blank=True, on_delete=models.SET_NULL)
    approved_at = models.DateTimeField(null=True, blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-applied_at']

    def clean(self):
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValidationError("To date must be on or after from date")

    def save(self, *args, **kwargs):
        if self.from_date and self.to_date:
            self.total_days = (self.to_date - self.from_date).days + 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.student_id} - {self.leave_type} - {self.from_date} to {self.to_date}"
