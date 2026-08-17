"""
Student Services Module

Contains business logic services for student-related operations,
including enrollment conversion from admission applications.
"""

import logging
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from student.models import (
    Student, ParentInfo, StudentAcademicRecord, StudentSubjectRegistration
)
from accounts.models import CustomUser, Role
from academic.models import Department, Program, CourseYear, AcademicYear, Section, CourseSubject
from enrollment.models import ElectiveSelection

logger = logging.getLogger(__name__)


def ensure_student_academic_setup(student):
    """
    Idempotently ensure a student's academic setup is complete:

    1. A StudentAcademicRecord for their current course year (if an academic
       year can be resolved from the student or their course year).
    2. Registration for English (mandatory) + program-specific core subjects.

    Program-specific subjects are determined by common subject name patterns:
    - PCMB/Science: Physics, Chemistry, Mathematics, Biology
    - Commerce: Accountancy, Business Studies, Economics
    - Arts: History, Political Science, Sociology, etc.

    For a more robust solution, add a subject_group/stream field to CourseSubject.

    Shared by all enrollment paths (admission conversion, manual creation,
    import, bulk enrollment) so every enrolled student is set up identically
    regardless of how they were created.

    Raises:
        ValidationError: If the student has no current year assigned, so that
            enrollment never silently produces a student without subjects.
    """
    if not student.current_year:
        raise ValidationError(
            f"Student {student.student_id} has no current year assigned. "
            "Please assign a course year before enrolling."
        )

    academic_year = student.academic_year or student.current_year.academic_year
    if academic_year:
        StudentAcademicRecord.objects.get_or_create(
            student=student,
            course_year=student.current_year,
            defaults={
                'section': student.current_section,
                'academic_year': academic_year,
                'result_status': 'in_progress',
                'institution_id': student.institution_id,
            }
        )

    # Define core subject patterns for different programs
    # These are the subjects that should be registered based on the student's program
    program_core_subjects = {
        # Science/PCMB programs
        'PCMB': ['Physics', 'Chemistry', 'Mathematics', 'Biology'],
        'PCMC': ['Physics', 'Chemistry', 'Mathematics', 'Computer Science'],
        'PCB': ['Physics', 'Chemistry', 'Biology'],

        # Commerce programs
        'CEBA': ['Accountancy', 'Business Studies', 'Economics', 'Computer Science'],
        'CEBA': ['Accountancy', 'Business Studies', 'Economics', 'Basic Maths'],
        'HEPS': ['History', 'Economics', 'Political Science', 'Sociology'],
        'HEPP': ['History', 'Economics', 'Political Science', 'Psychology'],

        # Common subjects for all programs
        'COMMON': ['English']
    }

    # Determine which subjects to register based on student's program
    program_code = student.program.short_name.upper()
    subjects_to_register = set(program_core_subjects.get('COMMON', []))

    # Add program-specific subjects
    for prog_pattern, subject_names in program_core_subjects.items():
        if prog_pattern == 'COMMON':
            continue
        if prog_pattern in program_code or program_code in prog_pattern:
            subjects_to_register.update(subject_names)
            break

    # Get existing registrations
    existing_ids = set(
        StudentSubjectRegistration.objects.filter(student=student)
        .values_list('course_subject_id', flat=True)
    )

    # Register missing subjects
    for subject_name in subjects_to_register:
        course_subject = CourseSubject.objects.filter(
            course_year=student.current_year,
            is_elective=False,
            subject__name=subject_name
        ).first()

        if course_subject and course_subject.id not in existing_ids:
            StudentSubjectRegistration.objects.create(
                student=student,
                course_subject=course_subject,
                status='registered',
                institution_id=student.institution_id,
            )
            existing_ids.add(course_subject.id)


class EnrollmentService:
    """
    Service for handling enrollment operations.

    Main functionality:
    - Convert AdmissionApplication to Student record
    - Create User account for enrolled students
    - Handle parent information creation
    """

    @transaction.atomic
    def convert_application_to_student(self, application, admission_cycle=None):
        """
        Convert an accepted admission application into a Student record.

        This method:
        1. Creates a CustomUser with role='student'
        2. Creates a Student record linked to the user
        3. Optionally creates ParentInfo
        4. Generates student_id and initial credentials

        Args:
            application: AdmissionApplication instance with status='accepted' or 'enrolled'
            admission_cycle: Optional AdmissionCycle instance to link to the student

        Returns:
            Student: The created Student instance

        Raises:
            ValidationError: If application is not in valid state
            Exception: If enrollment fails
        """
        if application.status not in ['accepted', 'enrolled']:
            raise ValidationError(
                f"Cannot enroll application with status '{application.status}'. "
                "Only 'accepted' or 'enrolled' applications can be enrolled."
            )

        try:
            # 1. Get or determine the program, department, academic year
            program = application.program_preference_1

            if not program:
                raise ValidationError(
                    "Application must have a program preference before enrollment. "
                    "Please select a program preference for this application."
                )

            department = program.department

            if not department:
                raise ValidationError(
                    f"Program '{program.name}' is not assigned to a department. "
                    "Please contact administration to fix this program configuration."
                )

            if not application.admission_cycle:
                raise ValidationError(
                    "Application is not linked to an admission cycle. "
                    "Please contact administration to resolve this issue."
                )

            academic_year = application.admission_cycle.academic_year

            if not academic_year:
                raise ValidationError(
                    f"Admission cycle '{application.admission_cycle.name}' is not linked to an academic year. "
                    "Please contact administration to fix this admission cycle configuration."
                )

            # 2. Check if user with this email already exists (bypass institution filter using raw SQL)
            from institution.models import get_current_institution
            from django.db import connection
            current_institution = get_current_institution()

            if not current_institution:
                raise ValidationError(
                    "No institution is currently configured in the system. "
                    "Please contact technical support to set up the institution."
                )

            # 2.5. Validate required application fields
            required_fields = {
                'first_name': 'First Name',
                'last_name': 'Last Name',
                'email': 'Email Address',
                'phone': 'Phone Number',
                'date_of_birth': 'Date of Birth',
                'gender': 'Gender'
            }

            missing_fields = []
            for field, label in required_fields.items():
                if not getattr(application, field, None):
                    missing_fields.append(label)

            if missing_fields:
                raise ValidationError(
                    f"Application is missing required fields: {', '.join(missing_fields)}. "
                    "Please complete the application profile before enrollment."
                )

            with connection.cursor() as cursor:
                cursor.execute('''
                    SELECT id, email, username, institution_id
                    FROM accounts_customuser
                    WHERE email = %s
                ''', [application.email])
                user_result = cursor.fetchone()

            if user_result:
                user_id, user_email, user_username, user_institution_id = user_result
                # Get the institution name for error message
                with connection.cursor() as cursor2:
                    cursor2.execute('SELECT short_name FROM institution_institution WHERE id = %s', [user_institution_id])
                    inst_result = cursor2.fetchone()
                    inst_name = inst_result[0] if inst_result else 'without institution'

                # User exists - check if they already have a student record in current institution
                with connection.cursor() as cursor3:
                    cursor3.execute('''
                        SELECT s.student_id, s.department_id
                        FROM student_student s
                        JOIN academic_department d ON s.department_id = d.id
                        WHERE s.user_id = %s AND d.institution_id = %s
                    ''', [user_id, current_institution.id if current_institution else None])
                    student_result = cursor3.fetchone()

                if student_result:
                    student_id, dept_id = student_result
                    raise ValidationError(
                        f"A student record already exists for {user_email} "
                        f"in this institution. Student ID: {student_id}"
                    )
                else:
                    # User exists but from different institution or not a student
                    from django.core.exceptions import ValidationError as DjangoValidationError
                    raise DjangoValidationError(
                        f"A user with email {user_email} already exists "
                        f"in institution {inst_name}. "
                        f"Please use a different email or contact support."
                    )

            # 3. Generate student_id
            student_id = self.generate_student_id(program, academic_year)

            # 4. Generate username and password
            username = self.generate_username(application)
            password = self.generate_password(application.date_of_birth)

            # 5. Get or create student role
            try:
                student_role = Role.objects.get(name='student')
            except Role.DoesNotExist:
                raise ValidationError(
                    "System configuration error: 'student' role not found in the system. "
                    "Please contact technical support to set up the student role."
                )

            # 6. Create User account
            user = CustomUser.objects.create_user(
                email=application.email,
                username=username,
                first_name=application.first_name,
                last_name=application.last_name,
                role=student_role,
                phone=application.phone,
                password=password,
                is_active=True,
                is_verified=True,
                institution=current_institution
            )

            # 6. Get the first semester of the program
            first_year = CourseYear.objects.filter(
                program=program,
                year_number=1
            ).first()

            if not first_year:
                raise ValidationError(
                    f"No Year 1 course year found for program {program.code}. "
                    "Please create a course year before enrolling students."
                )

            # 6.5. Get an available section for the student (first section with capacity)
            default_section = None
            if first_year:
                # Find the first active section with available capacity
                sections = Section.objects.filter(
                    course_year=first_year,
                    is_active=True
                ).order_by('name')

                for section in sections:
                    # Count current students in this section
                    current_count = Student.objects.filter(
                        current_section=section,
                        is_active=True
                    ).count()
                    if current_count < section.capacity:
                        default_section = section
                        break

                if not default_section:
                    # No section with available capacity - show error instead of assigning to full section
                    if sections.exists():
                        section_names = ', '.join([f"{s.name} (capacity: {s.capacity})" for s in sections])
                        raise ValidationError(
                            f"All sections for {program.code} Year 1 are at capacity. "
                            f"Available sections: {section_names}. "
                            f"Please increase section capacity or create a new section before enrolling more students."
                        )
                    else:
                        raise ValidationError(
                            f"No active sections found for {program.code} Year 1. "
                            f"Please create a section before enrolling students."
                        )

            # 7. Create Student record
            student = Student.objects.create(
                user=user,
                student_id=student_id,
                department=department,
                program=program,
                current_year=first_year,
                current_section=default_section,  # Now assigning section during enrollment
                admission_date=timezone.now().date(),
                admission_type='regular',
                date_of_birth=application.date_of_birth,
                roll_number=student_id,  # same as student_id
                gender=application.gender,
                category=application.category,
                phone=application.phone,
                status='enrolled',  # Changed from 'admitted' to 'enrolled'
                is_active=True,
                academic_year=academic_year,
                admission_cycle=admission_cycle or application.admission_cycle,
                created_by=application.created_by,
                institution=current_institution
            )

            # 8. Create ParentInfo (minimal data from application)
            parent_info = ParentInfo.objects.create(
                address='',  # Can be filled later
            )
            student.parent_info = parent_info
            student.save()

            # 8.25. Ensure academic record and core subject registrations exist
            ensure_student_academic_setup(student)

            # 8.5. Register the elective languages chosen at admission
            chosen_electives = application.chosen_elective_subjects.all()
            for chosen_elective in chosen_electives:
                if chosen_elective and chosen_elective.is_elective:
                    course_year = chosen_elective.course_year
                    ElectiveSelection.objects.get_or_create(
                        student=student,
                        course_year=course_year,
                        defaults={
                            'chosen_elective_subject': chosen_elective,
                            'is_approved': True,
                            'approved_by': application.created_by,
                            'approved_at': timezone.now(),
                            'institution_id': student.institution_id,
                        }
                    )
                    StudentSubjectRegistration.objects.get_or_create(
                        student=student,
                        course_subject=chosen_elective,
                        defaults={'status': 'registered', 'institution_id': student.institution_id}
                    )

            logger.info(
                f"Successfully enrolled application {application.application_number} "
                f"as student {student_id}"
            )

            return student

        except Exception as e:
            logger.error(f"Failed to enroll application {application.application_number}: {str(e)}")
            raise

    def generate_student_id(self, program, academic_year):
        """
        Generate a unique student_id.

        Format: {program_short_name}{year_last_2_digits}{sequence:04d}
        Example: BCA260001 for BCA program, 2026, first student

        Args:
            program: Program instance
            academic_year: AcademicYear instance

        Returns:
            str: Generated student_id
        """
        from django.db import connection

        year_suffix = str(academic_year.year)[-2:]
        program_code = program.short_name[:3].upper().strip()
        prefix = f"{program_code}{year_suffix}"

        # Use raw SQL to get all existing student_ids with this prefix across all institutions
        existing_sequences = []
        with connection.cursor() as cursor:
            cursor.execute('''
                SELECT student_id
                FROM student_student
                WHERE student_id LIKE %s
            ''', [f'{prefix}%'])
            results = cursor.fetchall()

        for result in results:
            student_id = result[0]
            # Extract the sequence number (last 4 digits)
            try:
                sequence = int(student_id[-4:])
                existing_sequences.append(sequence)
            except (ValueError, IndexError):
                continue

        # Find the next available sequence
        sequence = 1
        while sequence in existing_sequences:
            sequence += 1
            # Safety check to prevent infinite loop
            if sequence > 10000:
                raise ValidationError("Unable to generate unique student_id after many attempts")

        return f"{prefix}{sequence:04d}"

    def generate_username(self, application):
        """
        Generate a unique username from applicant details.

        Format: {first_name}.{last_name}{sequence}
        If duplicate, appends a number.

        Args:
            application: AdmissionApplication instance

        Returns:
            str: Generated username
        """
        base_username = f"{application.first_name.lower()}.{application.last_name.lower()}"

        # Make it username-safe
        base_username = base_username.replace(' ', '').replace('-', '')[:30]

        username = base_username
        counter = 1

        # Ensure uniqueness
        while CustomUser.objects.filter(username=username).exists():
            username = f"{base_username}{counter}"
            counter += 1
            if len(username) > 150:
                # Fallback to application number if too long
                username = f"app_{application.application_number}"
                break

        return username

    def generate_password(self, date_of_birth):
        """
        Generate initial password from date of birth.

        Format: DDMMYYYY

        Args:
            date_of_birth: datetime.date instance or string in YYYY-MM-DD format

        Returns:
            str: Generated password in DDMMYYYY format
        """
        from datetime import datetime

        if isinstance(date_of_birth, str):
            # Parse string date (format: YYYY-MM-DD)
            date_obj = datetime.strptime(date_of_birth, '%Y-%m-%d').date()
        else:
            date_obj = date_of_birth

        return date_obj.strftime('%d%m%Y')


class StudentDataService:
    """
    Service for handling student data operations.
    """

    def get_student_academic_summary(self, student_id):
        """
        Get academic summary for a student.

        Args:
            student_id: Student ID string

        Returns:
            dict: Academic summary including current semester, GPA, etc.
        """
        try:
            student = Student.objects.select_related(
                'user', 'department', 'program', 'current_year', 'academic_year'
            ).get(student_id=student_id)

            return {
                'student_id': student.student_id,
                'name': student.user.get_full_name(),
                'program': f"{student.program.short_name} - {student.program.name}",
                'department': student.department.name,
                'current_year': student.current_year.name if student.current_year else None,
                'academic_year': student.academic_year.year if student.academic_year else None,
                'status': student.status,
                'admission_type': student.get_admission_type_display(),
            }
        except Student.DoesNotExist:
            return None


class DocumentService:
    """
    Service for handling student document operations.
    """

    def verify_required_documents(self, student):
        """
        Check if all required documents are present and verified for a student.

        Args:
            student: Student instance

        Returns:
            dict: Document verification status
        """
        from student.models import Document

        required_doc_types = [
            'sslc_marksheet',
            'aadhar_card',
            'passport_photo',
            'transfer_certificate'
        ]

        documents = Document.objects.filter(student=student, is_verified=True)
        verified_types = set(documents.values_list('document_type', flat=True))

        missing = [dt for dt in required_doc_types if dt not in verified_types]

        return {
            'all_verified': len(missing) == 0,
            'verified_count': len(verified_types),
            'missing_count': len(missing),
            'missing_types': missing
        }
