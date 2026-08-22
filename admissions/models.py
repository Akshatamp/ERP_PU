from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from academic.models import AcademicYear, Program, CourseSubject
from accounts.models import CustomUser
from institution.models import InstitutionAwareModel, Institution, get_current_institution
from student.models import Student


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
        constraints = [
            models.UniqueConstraint(
                fields=['institution', 'program', 'academic_year', 'name'],
                name='uniq_admissioncycle_inst_program_ay_name',
            ),
        ]

    def __str__(self):
        return f"{self.name} - {self.program.short_name}"

    @property
    def available_seats(self):
        # Count enrolled applications (these are linked to students)
        enrolled_count = self.applications.filter(status='enrolled').count()
        
        # Count students in this program/year who don't have an enrolled application
        # This handles students created before the admission_cycle field was added
        student_ids_with_apps = self.applications.filter(status='enrolled', student__isnull=False).values_list('student__id', flat=True)
        student_count = Student.objects.filter(
            program=self.program,
            academic_year=self.academic_year,
            status='enrolled'
        ).exclude(id__in=student_ids_with_apps).count()
        
        return max(0, self.total_seats - enrolled_count - student_count)

    def clean(self):
        if self.start_date > self.end_date:
            raise ValidationError("Start date cannot be after end date.")
        if self.reserved_seats > self.total_seats:
            raise ValidationError("Reserved seats cannot exceed total seats.")

        # Total seats cannot drop below the Year-1 section capacity already
        # allocated for this program (sections and cycle must stay in sync).
        from academic.services import get_program_year1_seat_status

        status = get_program_year1_seat_status(self.program)
        allocated = status['allocated']
        if allocated > 0 and self.total_seats < allocated:
            raise ValidationError(
                {
                    'total_seats': (
                        f"Total seats ({self.total_seats}) cannot be less than the "
                        f"Year-1 section capacity already allocated ({allocated}) "
                        f"for this program."
                    )
                }
            )

    def save(self, *args, **kwargs):
        if not self.institution_id:
            institution = get_current_institution()
            if institution:
                self.institution = institution
            elif Institution.objects.exists():
                self.institution = Institution.objects.first()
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
    student = models.ForeignKey(
        'student.Student',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='admission_applications'
    )
    first_name = models.CharField(max_length=150)
    middle_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    category = models.CharField(max_length=50)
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
    chosen_elective_subjects = models.ManyToManyField(
        CourseSubject,
        related_name='admission_applications',
        blank=True,
        help_text='Optional language electives chosen at admission'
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
        blank=True,
        related_name='created_applications'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Admission Application'
        verbose_name_plural = 'Admission Applications'
        ordering = ['-created_at']

    def clean(self):
        from django.core.exceptions import ValidationError
        # Validate previous_percentage is between 0 and 100
        if self.previous_percentage is not None:
            if self.previous_percentage < 0 or self.previous_percentage > 100:
                raise ValidationError({
                    'previous_percentage': 'Previous percentage must be between 0 and 100.'
                })

    def __str__(self):
        return f"{self.application_number} - {self.get_full_name()}"

    def get_full_name(self):
        parts = [self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        parts.append(self.last_name)
        return ' '.join(parts)

    def save(self, *args, **kwargs):
        # Ensure institution is set first (before full_clean, which requires it)
        if not self.institution_id:
            if self.admission_cycle_id:
                cycle_institution_id = AdmissionCycle._base_manager.filter(
                    pk=self.admission_cycle_id
                ).values_list('institution_id', flat=True).first()
                if cycle_institution_id:
                    self.institution_id = cycle_institution_id

            if not self.institution_id:
                institution = get_current_institution()
                if institution:
                    self.institution = institution
                elif Institution.objects.exists():
                    self.institution = Institution.objects.first()

        # Validate the model before saving (triggers clean() method)
        self.full_clean()

        if not self.application_number:
            from django.db import IntegrityError, transaction
            import time

            # Get institution short code or ID
            inst_code = getattr(self.institution, 'short_code', None) or f"INST{self.institution_id or 'X'}"

            max_attempts = 10
            for attempt in range(max_attempts):
                try:
                    self.application_number = self.generate_application_number(inst_code)
                    with transaction.atomic():
                        super().save(*args, **kwargs)
                        return  # Success
                except IntegrityError:
                    # Collision occurred, retry
                    continue
                except Exception as e:
                    # Any other error, re-raise
                    raise

            # Fallback: use timestamp-based number
            academic_year = self.admission_cycle.academic_year.year
            year_suffix = str(academic_year)[-4:]
            timestamp_suffix = int(time.time() * 1000) % 1000000
            self.application_number = f"APP-{inst_code}-{year_suffix}-{timestamp_suffix:06d}"

            # Try with timestamp-based number
            try:
                super().save(*args, **kwargs)
            except IntegrityError:
                raise IntegrityError("Failed to generate unique application_number. Please try again.")

        super().save(*args, **kwargs)

    def generate_application_number(self, inst_code=None):
        academic_year = self.admission_cycle.academic_year.year
        year_suffix = str(academic_year)[-4:]

        if inst_code:
            # New format with institution code: APP-INST-YYYY-XXXX
            prefix = f"APP-{inst_code}-{year_suffix}"
            count = AdmissionApplication.objects.filter(
                application_number__startswith=prefix,
                institution=self.institution
            ).count()
            sequence = count + 1
            return f"{prefix}-{sequence:04d}"
        else:
            # Legacy format (for backwards compatibility): APPYYYYXXXXXX
            count = AdmissionApplication.objects.filter(
                admission_cycle__academic_year__year=academic_year
            ).count()
            sequence = count + 1
            return f"APP{year_suffix}{sequence:06d}"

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
