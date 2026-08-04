from django.db import models
from django.utils import timezone
from institution.models import InstitutionAwareModel


class Enquiry(InstitutionAwareModel):
    COURSE_CHOICES = [
        ('science', 'Science'),
        ('commerce', 'Commerce'),
        ('arts', 'Arts'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('converted', 'Converted'),
    ]

    enquiry_no = models.CharField(max_length=50, unique=True, editable=False)
    date = models.DateField(auto_now_add=True)
    student_name = models.CharField(max_length=200)
    parent_name = models.CharField(max_length=200)
    contact_no_1 = models.CharField(max_length=15)
    contact_no_2 = models.CharField(max_length=15, blank=True, null=True)
    email_id = models.EmailField(blank=True, null=True)
    school_name = models.CharField(max_length=200)
    percentage = models.DecimalField(max_digits=5, decimal_places=2)
    puc_course = models.CharField(max_length=20, choices=COURSE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.enquiry_no} - {self.student_name}"

    def save(self, *args, **kwargs):
        if not self.enquiry_no:
            from django.db import IntegrityError, transaction
            import time

            # First, ensure institution is set (from InstitutionAwareModel)
            if not self.institution_id:
                from institution.models import get_current_institution, Institution
                institution = get_current_institution()
                if institution:
                    self.institution = institution
                else:
                    # Fallback: use the first available institution
                    first_institution = Institution.objects.first()
                    if first_institution:
                        self.institution = first_institution

            # Get institution short code or ID for uniqueness across institutions
            inst_code = getattr(self.institution, 'short_code', None) or f"INST{self.institution_id or 'X'}"

            max_attempts = 10
            last_exception = None

            for attempt in range(max_attempts):
                try:
                    # Generate enquiry number: ENQ-INST-YYYYMMDD-XXXX
                    today = timezone.now().date()
                    date_str = today.strftime('%Y%m%d')

                    # Use select_for_update to lock the row and filter by institution
                    with transaction.atomic():
                        last_enquiry = Enquiry.objects.filter(
                            enquiry_no__startswith=f'ENQ-{inst_code}-{date_str}',
                            institution=self.institution  # Filter by institution for separate sequences
                        ).select_for_update().order_by('-enquiry_no').first()

                        if last_enquiry:
                            last_num = int(last_enquiry.enquiry_no.split('-')[-1])
                            new_num = last_num + 1
                        else:
                            new_num = 1

                        self.enquiry_no = f'ENQ-{inst_code}-{date_str}-{new_num:04d}'
                        super().save(*args, **kwargs)
                        return  # Success, exit the retry loop

                except IntegrityError:
                    # Collision occurred, retry with a new number
                    last_exception = "enquiry_no collision detected"
                    continue
                except Exception as e:
                    # Any other error, re-raise
                    raise

            # If all sequential attempts fail, use timestamp-based fallback for guaranteed uniqueness
            today = timezone.now().date()
            date_str = today.strftime('%Y%m%d')
            timestamp_suffix = int(time.time() * 1000) % 1000000
            self.enquiry_no = f'ENQ-{inst_code}-{date_str}-{timestamp_suffix:06d}'

            # Try one more time with the timestamp-based number
            try:
                super().save(*args, **kwargs)
            except IntegrityError:
                raise IntegrityError(f"Failed to generate unique enquiry_no. Please try again.")

        # For existing enquiries (enquiry_no already set), just save normally
        super().save(*args, **kwargs)
