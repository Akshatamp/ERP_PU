from django.utils import timezone
from django.db import transaction
from .models import AlumniProfile, AlumniRegistrationRequest
from accounts.models import CustomUser, Role
from student.models import Student
from audit.utils import create_audit_log
from institution.models import Institution, get_current_institution
from academic.models import normalize_year_label
from django.utils.crypto import get_random_string
from django.utils.text import slugify


def normalize_academic_year(value):
    """Normalize an academic year label (e.g. ``2025-26`` -> ``2025-2026``)."""
    value = (value or '').strip()
    return normalize_year_label(value) or ''


def student_academic_year(student):
    """Return the academic year label stored against a student, if any."""
    if student is None:
        return ''
    if student.academic_year_id:
        return student.academic_year.year
    if (
        student.current_year_id
        and student.current_year
        and student.current_year.academic_year_id
    ):
        return student.current_year.academic_year.year
    return ''


class AlumniService:
    """Service class for alumni-related business logic."""
    
    @staticmethod
    def verify_student(student_id, date_of_birth):
        """
        Verify a student by student_id and date_of_birth.
        Returns student data if valid, None otherwise.
        """
        student_id = student_id.strip()
        if not student_id:
            return None

        try:
            student = Student.objects.get(
                student_id__iexact=student_id,
                date_of_birth=date_of_birth,
            )
            return {
                'id': student.id,
                'student_id': student.student_id,
                'name': student.user.get_full_name(),
                'email': student.user.email,
                'course': student.program.name,
                'department': student.department.name,
                'batch': f"{student.current_year.academic_year.year if student.current_year else 'N/A'}",
                'admission_year': student.admission_date.year if student.admission_date else 'N/A',
            }
        except Student.DoesNotExist:
            return None
    
    @staticmethod
    def create_registration_request(student, data):
        """
        Create an alumni registration request.
        """
        # Check if registration already exists for this student in the same institution
        if AlumniRegistrationRequest.objects.filter(
            student=student, 
            status='pending',
            institution=student.institution
        ).exists():
            raise ValueError("A pending registration request already exists for this student.")
        
        # Check if student is already an alumni in the same institution
        if AlumniProfile.objects.filter(
            student=student,
            institution=student.institution
        ).exists():
            raise ValueError("This student is already registered as an alumni.")
        
        return AlumniRegistrationRequest.objects.create(
            student=student,
            institution=student.institution,  # Set institution from student
            academic_year=student_academic_year(student),
            email=data.get('email', student.user.email),
            phone=data.get('phone', student.phone),
            current_company=data.get('current_company', ''),
            designation=data.get('designation', ''),
            current_city=data.get('current_city', ''),
            linkedin_url=data.get('linkedin_url', ''),
            github_url=data.get('github_url', ''),
            portfolio_url=data.get('portfolio_url', ''),
        )

    @staticmethod
    @transaction.atomic
    def create_applicant_registration(data):
        """Create a pending application and a disabled account without a Student."""
        institution = data.get('institution')
        if institution is None:
            # The public registration form asks the applicant to pick their
            # institution. Never guess: a wrong guess silently routes the
            # application to another institution and it disappears from the
            # institution admin's registration list.
            raise ValueError('Please select your institution to continue.')

        email = data['email'].strip()
        if AlumniRegistrationRequest._base_manager.filter(
            institution=institution,
            email__iexact=email,
            status='pending',
        ).exists():
            raise ValueError('A pending alumni registration already exists for this email.')

        alumni_role, _ = Role.objects.get_or_create(
            name='alumni',
            defaults={
                'display_name': 'Alumni',
                'description': 'Alumni of the institution',
                'hierarchy_level': 6,
            },
        )

        if CustomUser.objects.filter(
            institution=institution,
            role=alumni_role,
            email__iexact=email,
        ).exists():
            raise ValueError('An alumni account already exists for this email. Please contact the alumni office.')

        name_part = slugify(data['first_name']).replace('-', '') or 'user'
        username = f'alumni.{name_part}{get_random_string(4, allowed_chars="0123456789")}'
        while CustomUser.objects.filter(username=username).exists():
            username = f'alumni.{name_part}{get_random_string(4, allowed_chars="0123456789")}'

        date_of_birth = data['date_of_birth']
        user = CustomUser.objects.create_user(
            email=email,
            username=username,
            first_name=data['first_name'].strip(),
            last_name=data['last_name'].strip(),
            role=alumni_role,
            password=date_of_birth.strftime('%d%m%Y'),
            phone=data.get('phone', '').strip(),
            institution=institution,
            is_active=False,
            is_verified=False,
        )

        registration = AlumniRegistrationRequest.objects.create(
            institution=institution,
            applicant_user=user,
            first_name=user.first_name,
            last_name=user.last_name,
            date_of_birth=data['date_of_birth'],
            submitted_student_id=data.get('submitted_student_id', '').strip(),
            submitted_department=data.get('department', '').strip(),
            submitted_program=data.get('program', '').strip(),
            academic_year=normalize_academic_year(data.get('academic_year')),
            applicant_photo=data.get('applicant_photo'),
            email=email,
            phone=data.get('phone', '').strip(),
            current_company=data.get('current_company', '').strip(),
            designation=data.get('designation', '').strip(),
            current_city=data.get('current_city', '').strip(),
            linkedin_url=data.get('linkedin_url', '').strip(),
            github_url=data.get('github_url', '').strip(),
            portfolio_url=data.get('portfolio_url', '').strip(),
        )
        return registration

    @staticmethod
    @transaction.atomic
    def import_approved_alumni(request, data, institution):
        """Create an approved alumni profile and active account from an import row.

        Imports bypass the public application workflow: the row has already been
        reviewed by an alumni admin, so the account is enabled immediately. The
        date of birth is still used as the initial password, matching the public
        registration form.
        """
        email = data['email'].strip()
        date_of_birth = data['date_of_birth']

        alumni_role, _ = Role.objects.get_or_create(
            name='alumni',
            defaults={
                'display_name': 'Alumni',
                'description': 'Alumni of the institution',
                'hierarchy_level': 6,
            },
        )

        if CustomUser._base_manager.filter(
            institution=institution,
            role=alumni_role,
            email__iexact=email,
        ).exists():
            raise ValueError('An alumni account already exists for this email.')

        if AlumniRegistrationRequest._base_manager.filter(
            institution=institution,
            email__iexact=email,
            status='pending',
        ).exists():
            raise ValueError('A pending alumni registration already exists for this email.')

        submitted_student_id = data.get('submitted_student_id', '').strip()
        student = None
        if submitted_student_id:
            student = Student._base_manager.filter(
                institution=institution,
                student_id__iexact=submitted_student_id,
                date_of_birth=date_of_birth,
            ).first()
            if student and AlumniProfile._base_manager.filter(student=student).exists():
                raise ValueError('This student is already registered as an alumni.')

        name_part = slugify(data['first_name']).replace('-', '') or 'user'
        username = f'alumni.{name_part}{get_random_string(4, allowed_chars="0123456789")}'
        while CustomUser._base_manager.filter(username=username).exists():
            username = f'alumni.{name_part}{get_random_string(4, allowed_chars="0123456789")}'

        user = CustomUser.objects.create_user(
            email=email,
            username=username,
            first_name=data['first_name'].strip(),
            last_name=data['last_name'].strip(),
            role=alumni_role,
            password=date_of_birth.strftime('%d%m%Y'),
            phone=data.get('phone', '').strip(),
            institution=institution,
            is_active=True,
            is_verified=True,
        )

        alumni_profile = AlumniProfile.objects.create(
            institution=institution,
            user=user,
            student=student,
            submitted_student_id=student.student_id if student else submitted_student_id,
            date_of_birth=date_of_birth,
            submitted_department=data.get('department', '').strip(),
            submitted_program=data.get('program', '').strip(),
            academic_year=(
                normalize_academic_year(data.get('academic_year'))
                or student_academic_year(student)
            ),
            current_company=data.get('current_company', '').strip(),
            designation=data.get('designation', '').strip(),
            current_city=data.get('current_city', '').strip(),
            linkedin_url=data.get('linkedin_url', '').strip(),
            github_url=data.get('github_url', '').strip(),
            portfolio_url=data.get('portfolio_url', '').strip(),
            status='approved',
            approved_by=request.user,
            approved_at=timezone.now(),
        )

        if student:
            student.status = 'alumni'
            student.save(update_fields=['status'])

        create_audit_log(
            user=request.user,
            action='ALUMNI_IMPORTED',
            module='alumni',
            description=f'Imported approved alumni {email}',
            request=request,
            new_value={
                'alumni_id': alumni_profile.alumni_id,
                'email': email,
                'student_id': student.student_id if student else None,
            },
        )

        return alumni_profile

    @staticmethod
    @transaction.atomic
    def approve_registration(request, registration_id):
        """
        Approve an alumni registration request.
        """
        try:
            registration = AlumniRegistrationRequest.objects.get(
                id=registration_id,
                status__in=['pending', 'rejected'],
            )
        except AlumniRegistrationRequest.DoesNotExist:
            raise ValueError("Registration request not found or already processed.")
        
        # Get or create alumni role
        alumni_role, _ = Role.objects.get_or_create(
            name='alumni',
            defaults={
                'display_name': 'Alumni',
                'description': 'Alumni of the institution',
                'hierarchy_level': 6
            }
        )
        
        student = registration.student
        if student:
            user = student.user
            student.status = 'alumni'
            student.save()
        else:
            user = registration.applicant_user
            if user is None:
                raise ValueError("The applicant account is missing; this registration cannot be approved.")

        user.role = alumni_role
        user.is_active = True
        user.is_verified = True
        user.institution = registration.institution
        user.save(update_fields=['role', 'is_active', 'is_verified', 'institution'])

        # Create alumni profile
        alumni_profile = AlumniProfile.objects.create(
            institution=registration.institution,
            user=user,
            student=student,
            date_of_birth=registration.date_of_birth,
            submitted_department=registration.submitted_department,
            submitted_program=registration.submitted_program,
            academic_year=(
                normalize_academic_year(registration.academic_year)
                or student_academic_year(student)
            ),
            profile_photo=registration.applicant_photo,
            current_company=registration.current_company,
            designation=registration.designation,
            current_city=registration.current_city,
            linkedin_url=registration.linkedin_url,
            github_url=registration.github_url,
            portfolio_url=registration.portfolio_url,
            status='approved',
            approved_by=request.user,
            approved_at=timezone.now(),
        )
        
        # Update registration status
        registration.status = 'approved'
        registration.reviewed_by = request.user
        registration.reviewed_at = timezone.now()
        registration.save()
        
        # Log audit
        create_audit_log(
            user=request.user,
            action='ALUMNI_APPROVED',
            module='alumni',
            description=f'Approved alumni registration for {registration.email}',
            request=request,
            new_value={
                'student_id': student.student_id if student else None,
                'email': registration.email,
                'alumni_id': alumni_profile.alumni_id,
            }
        )
        
        return alumni_profile
    
    @staticmethod
    def reject_registration(request, registration_id, rejection_reason):
        """
        Reject an alumni registration request.
        """
        try:
            registration = AlumniRegistrationRequest.objects.get(id=registration_id, status='pending')
        except AlumniRegistrationRequest.DoesNotExist:
            raise ValueError("Registration request not found or already processed.")
        
        registration.status = 'rejected'
        registration.reviewed_by = request.user
        registration.reviewed_at = timezone.now()
        registration.rejection_reason = rejection_reason
        registration.save()
        
        # Log audit
        create_audit_log(
            user=request.user,
            action='ALUMNI_REJECTED',
            module='alumni',
            description=f'Rejected alumni registration for {registration.email}',
            request=request,
            new_value={
                'student_id': registration.student.student_id if registration.student_id else None,
                'email': registration.email,
                'reason': rejection_reason,
            }
        )
        
        return registration
    
    @staticmethod
    def suspend_alumni(request, alumni_id, reason):
        """
        Suspend an alumni profile.
        """
        try:
            alumni = AlumniProfile.objects.get(alumni_id=alumni_id, status='approved')
        except AlumniProfile.DoesNotExist:
            raise ValueError("Alumni not found or not in approved status.")
        
        alumni.status = 'suspended'
        alumni.save()
        
        # Log audit
        create_audit_log(
            user=request.user,
            action='ALUMNI_SUSPENDED',
            module='alumni',
            description=f'Suspended alumni {alumni.alumni_id}',
            request=request,
            new_value={'alumni_id': alumni.alumni_id, 'reason': reason}
        )
        
        return alumni
    
    @staticmethod
    def restore_alumni(request, alumni_id):
        """
        Restore a suspended alumni profile.
        """
        try:
            alumni = AlumniProfile.objects.get(alumni_id=alumni_id, status='suspended')
        except AlumniProfile.DoesNotExist:
            raise ValueError("Alumni not found or not in suspended status.")
        
        alumni.status = 'approved'
        alumni.save()
        
        # Log audit
        create_audit_log(
            user=request.user,
            action='ALUMNI_RESTORED',
            module='alumni',
            description=f'Restored alumni {alumni.alumni_id}',
            request=request,
            new_value={'alumni_id': alumni.alumni_id}
        )
        
        return alumni
