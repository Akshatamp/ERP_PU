from rest_framework import serializers
from django.core.exceptions import ValidationError
from .models import AlumniProfile, AlumniRegistrationRequest


def validate_student_not_already_alumni(student):
    """
    Validate that student is not already registered as alumni.
    """
    if AlumniProfile.objects.filter(student=student, institution=student.institution).exists():
        raise ValidationError("This student is already registered as an alumni.")


def validate_no_pending_registration(student):
    """
    Validate that student does not have a pending registration request.
    """
    if AlumniRegistrationRequest.objects.filter(
        student=student, 
        status='pending',
        institution=student.institution
    ).exists():
        raise ValidationError("A pending registration request already exists for this student.")


def validate_registration_eligibility(student):
    """
    Validate that student is eligible for alumni registration.
    """
    # Check if student has passed status
    if hasattr(student, 'status') and student.status not in ['passed', 'alumni']:
        raise ValidationError("Only students with 'passed' or 'alumni' status can register as alumni.")
    
    validate_student_not_already_alumni(student)
    validate_no_pending_registration(student)


def validate_alumni_profile_update(user, data):
    """
    Validate alumni profile update permissions.
    """
    if not hasattr(user, 'alumni_profile'):
        raise ValidationError("User does not have an alumni profile.")
    
    if user.alumni_profile.status != 'approved':
        raise ValidationError("Only approved alumni can update their profile.")


def validate_job_posting(alumni):
    """
    Validate that alumni can post jobs.
    """
    if alumni.status != 'approved':
        raise ValidationError("Only approved alumni can post jobs.")


def validate_mentorship_request(mentor, requester_email):
    """
    Validate mentorship request.
    """
    if not mentor.is_active:
        raise ValidationError("This mentor is not currently accepting requests.")
    
    # Check if requester already has a pending request
    from .models import MentorshipRequest
    if MentorshipRequest.objects.filter(
        mentor=mentor,
        requester_email=requester_email,
        status='pending'
    ).exists():
        raise ValidationError("You already have a pending request with this mentor.")
