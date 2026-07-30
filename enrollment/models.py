from django.db import models
from django.utils import timezone
from django.db.models import Count
from academic.models import AcademicYear, Program, CourseYear, CourseSubject
from student.models import Student
from accounts.models import CustomUser
from institution.models import InstitutionAwareModel


class EnrollmentSession(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('upcoming', 'Upcoming'),
        ('active', 'Active'),
        ('closed', 'Closed'),
    ]

    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='enrollment_sessions')
    program = models.ForeignKey(Program, on_delete=models.PROTECT, related_name='enrollment_sessions')
    course_year = models.ForeignKey(CourseYear, on_delete=models.PROTECT, related_name='enrollment_sessions')
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='upcoming')
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_enrollment_sessions')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ['academic_year', 'program', 'course_year']

    def __str__(self):
        return f"{self.program.short_name} - {self.course_year.name} ({self.academic_year.year})"

    @property
    def enrolled_count(self):
        return self.enrollments.filter(status='enrolled').count()

    @property
    def program_short_name(self):
        return self.program.short_name

    @property
    def year_name(self):
        return self.course_year.name

    @property
    def academic_year_name(self):
        return str(self.academic_year.year)

    @property
    def semester_name(self):
        return self.course_year.name


class CourseEnrollment(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('enrolled', 'Enrolled'),
        ('dropped', 'Dropped'),
        ('completed', 'Completed'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='course_enrollments')
    enrollment_session = models.ForeignKey(EnrollmentSession, on_delete=models.PROTECT, related_name='enrollments')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='enrolled')
    enrolled_at = models.DateTimeField(auto_now_add=True)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_enrollments')
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ['-enrolled_at']
        unique_together = ['student', 'enrollment_session']

    def __str__(self):
        return f"{self.student.student_id} - {self.enrollment_session}"

    @property
    def student_id(self):
        return self.student.student_id

    @property
    def student_name(self):
        return self.student.user.full_name if self.student.user else str(self.student)

    @property
    def session_name(self):
        return str(self.enrollment_session)

    @property
    def program_name(self):
        return self.enrollment_session.program.short_name

    @property
    def year_name(self):
        return self.enrollment_session.course_year.name

    @property
    def semester_name(self):
        return self.enrollment_session.course_year.name

    @property
    def status_display(self):
        return dict(self.STATUS_CHOICES).get(self.status, self.status)


class ElectiveSelection(InstitutionAwareModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='elective_selections')
    course_year = models.ForeignKey(CourseYear, on_delete=models.PROTECT, related_name='elective_selections')
    chosen_elective_subject = models.ForeignKey(CourseSubject, on_delete=models.PROTECT, related_name='elective_selections')
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_elective_selections')
    approved_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ['student', 'course_year']

    def __str__(self):
        return f"{self.student.student_id} - {self.chosen_elective_subject.subject.name}"


class EnrollmentFeePayment(InstitutionAwareModel):
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('partial', 'Partial'),
        ('paid', 'Paid'),
    ]

    enrollment = models.ForeignKey(CourseEnrollment, on_delete=models.CASCADE, related_name='fee_payments')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    receipt_number = models.CharField(max_length=50, unique=True, blank=True)
    payment_date = models.DateField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.enrollment.student.student_id} - {self.receipt_number}"


class EnrollmentDocument(InstitutionAwareModel):
    DOCUMENT_TYPE_CHOICES = [
        ('sslc_marksheet', 'SSLC / 10th Marksheet'),
        ('transfer_certificate', 'Transfer Certificate'),
        ('conduct_certificate', 'Conduct Certificate'),
        ('caste_certificate', 'Caste Certificate'),
        ('income_certificate', 'Income Certificate'),
        ('aadhar_card', 'Aadhar Card'),
        ('migration_certificate', 'Migration Certificate'),
        ('study_certificate', 'Study Certificate'),
        ('other', 'Other Document'),
    ]

    enrollment = models.ForeignKey(CourseEnrollment, on_delete=models.CASCADE, related_name='documents')
    document_type = models.CharField(max_length=50, choices=DOCUMENT_TYPE_CHOICES)
    file = models.FileField(upload_to='enrollment/documents/%Y/%m/')
    file_name = models.CharField(max_length=200, blank=True)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_enrollment_documents')
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.enrollment.student.student_id} - {self.get_document_type_display()}"
