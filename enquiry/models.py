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
            # Generate enquiry number: ENQ-YYYYMMDD-XXXX
            today = timezone.now().date()
            date_str = today.strftime('%Y%m%d')
            last_enquiry = Enquiry.objects.filter(
                enquiry_no__startswith=f'ENQ-{date_str}'
            ).order_by('-enquiry_no').first()
            
            if last_enquiry:
                last_num = int(last_enquiry.enquiry_no.split('-')[-1])
                new_num = last_num + 1
            else:
                new_num = 1
            
            self.enquiry_no = f'ENQ-{date_str}-{new_num:04d}'
        
        super().save(*args, **kwargs)
