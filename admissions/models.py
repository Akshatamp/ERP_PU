from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from academic.models import AcademicYear, Program
from accounts.models import CustomUser
from institution.models import InstitutionAwareModel


class AdmissionCycle(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('upcoming', 'Upcoming'),
        ('active', 'Active'),
        ('closed', 'Closed'),
    ]

    name = models.CharField(max_length=200)
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name='admission_cycles'
    )
    program = models.ForeignKey(
        Program,
        on_delete=models.PROTECT,
        related_name='admission_cycles'
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='upcoming')
    total_seats = models.IntegerField(default=60)
    reserved_seats = models.IntegerField(default=0)
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_admission_cycles'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Admission Cycle'
        verbose_name_plural = 'Admission Cycles'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} - {self.program.short_name}"

    @property
    def available_seats(self):
        enrolled_count = self.applications.filter(status='enrolled').count()
        return max(0, self.total_seats - enrolled_count)

    def clean(self):
        if self.start_date > self.end_date:
            raise ValidationError("Start date cannot be after end date.")
        if self.reserved_seats > self.total_seats:
            raise ValidationError("Reserved seats cannot exceed total seats.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class AdmissionApplication(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('applied', 'Applied'),
        ('shortlisted', 'Shortlisted'),
        ('waitlisted', 'Waitlisted'),
        ('offered', 'Offered'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
        ('enrolled', 'Enrolled'),
    ]

    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ]

    CATEGORY_CHOICES = [
        ('general', 'General'),
        ('obc', 'OBC'),
        ('sc', 'SC'),
        ('st', 'ST'),
        ('ews', 'EWS'),
        ('other', 'Other'),
    ]

    BOARD_CHOICES = [
        ('state', 'State Board'),
        ('cbse', 'CBSE'),
        ('icse', 'ICSE'),
        ('other', 'Other'),
    ]

    application_number = models.CharField(max_length=50, unique=True, editable=False)
    admission_cycle = models.ForeignKey(
        AdmissionCycle,
        on_delete=models.PROTECT,
        related_name='applications'
    )
    first_name = models.CharField(max_length=150)
    middle_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    program_preference_1 = models.ForeignKey(
        Program,
        on_delete=models.PROTECT,
        related_name='applications_preference_1'
    )
    program_preference_2 = models.ForeignKey(
        Program,
        on_delete=models.PROTECT,
        related_name='applications_preference_2',
        null=True,
        blank=True
    )
    previous_school = models.CharField(max_length=200, blank=True)
    previous_board = models.CharField(max_length=20, choices=BOARD_CHOICES, blank=True)
    previous_qualification = models.CharField(max_length=200, blank=True)
    previous_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    sslc_marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='applied')
    merit_score = models.DecimalField(max_digits=10, decimal_places=4, null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_applications'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Admission Application'
        verbose_name_plural = 'Admission Applications'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.application_number} - {self.get_full_name()}"

    def get_full_name(self):
        parts = [self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        parts.append(self.last_name)
        return ' '.join(parts)

    def save(self, *args, **kwargs):
        if not self.application_number:
            self.application_number = self.generate_application_number()
        super().save(*args, **kwargs)

    def generate_application_number(self):
        from institution.models import set_allow_all, get_current_institution, _context
        from django.db import connection

        academic_year = self.admission_cycle.academic_year.year
        year_suffix = str(academic_year)[-4:]

        # Temporarily bypass institution filter to get global count
        original_institution = get_current_institution()
        original_allow_all = getattr(_context, 'allow_all', False)
        _context.allow_all = True
        try:
            # Get the highest sequence number for this year across all institutions
            # Use raw SQL to bypass any ORM filtering
            with connection.cursor() as cursor:
                cursor.execute('''
                    SELECT application_number
                    FROM admissions_admissionapplication
                    WHERE id IN (
                        SELECT aa.id
                        FROM admissions_admissionapplication aa
                        JOIN admissions_admissioncycle ac ON aa.admission_cycle_id = ac.id
                        JOIN academic_academicyear ay ON ac.academic_year_id = ay.id
                        WHERE ay.year = %s
                        ORDER BY aa.id DESC
                        LIMIT 1
                    )
                ''', [academic_year])
                result = cursor.fetchone()

            if result and result[0]:
                # Extract sequence from existing application number
                # Format: APP2027000001 -> sequence is 000001
                existing_sequence = int(result[0][-6:])
                sequence = existing_sequence + 1
            else:
                sequence = 1

            return f"APP{year_suffix}{sequence:06d}"
        finally:
            # Restore institution context and reset allow_all
            _context.allow_all = original_allow_all

    @property
    def full_name(self):
        return self.get_full_name()


class AdmissionDocument(InstitutionAwareModel):
    DOCUMENT_TYPE_CHOICES = [
        ('photo', 'Recent Photograph'),
        ('signature', 'Signature'),
        ('sslc_marksheet', 'SSLC / 10th Marksheet'),
        ('study_certificate', 'Study Certificate'),
        ('conduct_certificate', 'Conduct Certificate'),
        ('transfer_certificate', 'Transfer Certificate'),
        ('caste_certificate', 'Caste Certificate'),
        ('income_certificate', 'Income Certificate'),
        ('aadhar_card', 'Aadhar Card'),
        ('migration_certificate', 'Migration Certificate'),
        ('other', 'Other Document'),
    ]

    application = models.ForeignKey(
        AdmissionApplication,
        on_delete=models.CASCADE,
        related_name='documents'
    )
    document_type = models.CharField(max_length=50, choices=DOCUMENT_TYPE_CHOICES)
    file = models.FileField(upload_to='admissions/documents/%Y/%m/')
    file_name = models.CharField(max_length=200, blank=True)
    file_size = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_admission_documents'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Admission Document'
        verbose_name_plural = 'Admission Documents'
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.get_document_type_display()} - {self.application.application_number}"


class MeritList(InstitutionAwareModel):
    admission_cycle = models.ForeignKey(
        AdmissionCycle,
        on_delete=models.CASCADE,
        related_name='merit_lists'
    )
    application = models.OneToOneField(
        AdmissionApplication,
        on_delete=models.CASCADE,
        related_name='merit_entry'
    )
    rank = models.IntegerField()
    category_rank = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Merit List'
        verbose_name_plural = 'Merit Lists'
        ordering = ['rank']
        unique_together = ('admission_cycle', 'rank')

    def __str__(self):
        return f"Rank {self.rank} - {self.application.application_number}"
