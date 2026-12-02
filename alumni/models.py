from django.db import models
from django.core.validators import RegexValidator
from accounts.models import CustomUser
from student.models import Student
from event.models import Event
from institution.models import InstitutionAwareModel
import random
import string


def generate_alumni_id():
    """Generate a unique alumni ID."""
    year = str(random.randint(2020, 2030))
    random_str = ''.join(random.choices(string.digits, k=5))
    return f'HAEGL-ALU-{year}-{random_str}'


class AlumniProfile(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('suspended', 'Suspended'),
    ]
    
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='alumni_profile')
    student = models.OneToOneField(
        Student,
        on_delete=models.SET_NULL,
        related_name='alumni_profile',
        null=True,
        blank=True,
    )
    submitted_department = models.CharField(max_length=150, blank=True)
    submitted_program = models.CharField(max_length=150, blank=True)
    submitted_student_id = models.CharField(max_length=50, blank=True)
    academic_year = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    alumni_id = models.CharField(max_length=50, unique=True, default=generate_alumni_id)
    
    # Professional Information
    current_company = models.CharField(max_length=200, blank=True)
    designation = models.CharField(max_length=200, blank=True)
    industry = models.CharField(max_length=100, blank=True)
    
    # Location
    current_city = models.CharField(max_length=100, blank=True)
    current_state = models.CharField(max_length=100, blank=True)
    current_country = models.CharField(max_length=100, blank=True)
    
    # Social Profiles
    linkedin_url = models.URLField(blank=True)
    github_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)
    
    # Profile
    bio = models.TextField(blank=True)
    profile_photo = models.ImageField(upload_to='alumni/photos/', blank=True, null=True)
    
    # Status & Approval
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, 
                                   related_name='approved_alumni', blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, 
                                   related_name='rejected_alumni', blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    # Privacy
    is_profile_public = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['institution', 'status']),
            models.Index(fields=['institution', 'student']),
        ]
    
    def __str__(self):
        return f"{self.alumni_id} - {self.user.get_full_name()}"


class AlumniRegistrationRequest(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    
    student = models.ForeignKey(
        Student,
        on_delete=models.SET_NULL,
        related_name='registration_requests',
        null=True,
        blank=True,
    )
    applicant_user = models.OneToOneField(
        CustomUser,
        on_delete=models.SET_NULL,
        related_name='alumni_registration_request',
        null=True,
        blank=True,
    )
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    submitted_student_id = models.CharField(max_length=50, blank=True)
    submitted_department = models.CharField(max_length=150, blank=True)
    submitted_program = models.CharField(max_length=150, blank=True)
    academic_year = models.CharField(max_length=20, blank=True)
    applicant_photo = models.ImageField(
        upload_to='alumni/registration_photos/',
        blank=True,
        null=True,
    )
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    
    # Professional Information
    current_company = models.CharField(max_length=200, blank=True)
    designation = models.CharField(max_length=200, blank=True)
    current_city = models.CharField(max_length=100, blank=True)
    
    # Social Profiles
    linkedin_url = models.URLField(blank=True)
    github_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, 
                                   related_name='reviewed_registrations', blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-submitted_at']
        indexes = [
            models.Index(fields=['institution', 'status']),
            models.Index(fields=['institution', 'student']),
        ]
    
    def __str__(self):
        applicant_name = f'{self.first_name} {self.last_name}'.strip()
        identifier = applicant_name or (
            self.student.student_id if self.student_id else self.email
        )
        return f"Registration Request - {identifier}"


class AlumniEventRegistration(InstitutionAwareModel):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='alumni_registrations')
    alumni = models.ForeignKey(AlumniProfile, on_delete=models.CASCADE, related_name='event_registrations')
    registered_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, default='registered')
    
    class Meta:
        unique_together = ('event', 'alumni')
        ordering = ['-registered_at']
        indexes = [
            models.Index(fields=['institution', 'event']),
            models.Index(fields=['institution', 'alumni']),
        ]
    
    def __str__(self):
        return f"{self.alumni.alumni_id} - {self.event.title}"


class AlumniJob(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    
    posted_by = models.ForeignKey(AlumniProfile, on_delete=models.CASCADE, related_name='posted_jobs')
    title = models.CharField(max_length=200)
    company = models.CharField(max_length=200)
    location = models.CharField(max_length=200)
    employment_type = models.CharField(max_length=50)
    experience = models.CharField(max_length=100, blank=True)
    description = models.TextField()
    skills = models.TextField(blank=True)
    application_url = models.URLField(blank=True)
    application_deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, 
                                   related_name='approved_jobs', blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['institution', 'status']),
            models.Index(fields=['institution', 'posted_by']),
        ]
    
    def __str__(self):
        return f"{self.title} at {self.company}"


class AlumniMentor(InstitutionAwareModel):
    alumni = models.OneToOneField(AlumniProfile, on_delete=models.CASCADE, related_name='mentor_profile')
    company = models.CharField(max_length=200)
    designation = models.CharField(max_length=200)
    experience = models.CharField(max_length=100)
    skills = models.TextField(blank=True)
    mentorship_areas = models.TextField(blank=True)
    availability = models.CharField(max_length=100, blank=True)
    mode = models.CharField(max_length=50, blank=True)  # online, in-person, both
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['institution', 'is_active']),
        ]
    
    def __str__(self):
        return f"Mentor: {self.alumni.user.get_full_name()}"


class MentorshipRequest(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]
    
    mentor = models.ForeignKey(AlumniMentor, on_delete=models.CASCADE, related_name='mentorship_requests')
    requester_name = models.CharField(max_length=200)
    requester_email = models.EmailField()
    requester_type = models.CharField(max_length=20)  # student, alumni
    message = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['institution', 'status']),
            models.Index(fields=['institution', 'mentor']),
        ]
    
    def __str__(self):
        return f"Mentorship Request - {self.requester_name}"


class AlumniAnnouncement(InstitutionAwareModel):
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='alumni/announcements/', blank=True, null=True)
    target_audience = models.CharField(max_length=100)  # all, specific_batch, specific_course, specific_department
    target_value = models.CharField(max_length=100, blank=True)  # batch year, course code, dept code
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, 
                                   related_name='alumni_announcements', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['institution', 'is_active']),
        ]
    
    def __str__(self):
        return self.title
