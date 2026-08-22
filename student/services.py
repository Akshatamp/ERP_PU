from django.db import transaction, IntegrityError, connection
from django.core.exceptions import ValidationError
from django.utils import timezone
from student.models import Student, StudentSubjectRegistration
from academic.models import AcademicYear
import logging

logger = logging.getLogger(__name__)


class EnrollmentService:
    """Service for handling student enrollment operations"""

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
        year_suffix = str(academic_year.year)[-2:]
        program_code = program.short_name[:3].upper().strip()
        prefix = f"{program_code}{year_suffix}"

        # Use raw SQL to get all existing student_ids with this prefix
        # (bypasses InstitutionAwareManager so uniqueness is checked across institutions)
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

    def convert_application_to_student(self, application, admission_cycle=None):
        """Convert an admission application to a student record"""
        from admissions.models import AdmissionApplication
        from accounts.models import CustomUser, Role
        from django.contrib.auth import get_user_model

        try:
            with transaction.atomic():
                # Check if user already exists (case-insensitive email match;
                # CustomUser.email is globally unique and DBs like SQLite/MySQL
                # compare ASCII case-insensitively, so an exact lookup could
                # miss the row and crash on create_user with IntegrityError)
                existing_user = CustomUser.objects.filter(email__iexact=application.email).first()

                if existing_user:
                    # User exists, create or link student record
                    user = existing_user
                else:
                    # Get the student role from the database
                    student_role = Role.objects.filter(name='student').first()
                    if not student_role:
                        # Create student role if it doesn't exist
                        student_role = Role.objects.create(
                            name='student',
                            display_name='Student',
                            hierarchy_level=8
                        )

                    # Generate username from email
                    username = application.email.split('@')[0]
                    # Ensure username is unique
                    base_username = username
                    counter = 1
                    while CustomUser.objects.filter(username=username).exists():
                        username = f"{base_username}{counter}"
                        counter += 1

                    # Create user account
                    user_data = {
                        'email': application.email,
                        'first_name': application.first_name,
                        'last_name': application.last_name,
                        'username': username,
                        'role': student_role,
                        'institution': application.institution
                    }

                    # Generate initial password from date of birth (DDMMYYYY),
                    # matching the convention used for admin-created students,
                    # so converted students can log in immediately.
                    if application.date_of_birth:
                        user_data['password'] = application.date_of_birth.strftime('%d%m%Y')

                    user = CustomUser.objects.create_user(**user_data)

                # Get program and course year from admission cycle or application preferences
                admission_cycle_to_use = admission_cycle or application.admission_cycle
                program = admission_cycle_to_use.program if admission_cycle_to_use else application.program_preference_1

                # Find appropriate course year for the program (Year 1 for new students)
                from academic.models import CourseYear
                course_year = CourseYear.objects.filter(
                    program=program,
                    year_number=1
                ).first()

                # Get academic year from admission cycle
                academic_year = admission_cycle_to_use.academic_year if admission_cycle_to_use else None

                # Check if student already exists for this user. Use
                # _base_manager: the institution-scoped manager cannot see a
                # student that belongs to a different institution, which would
                # previously cause an IntegrityError on user_id below.
                existing_student = Student._base_manager.filter(user=user).first()
                if existing_student:
                    if existing_student.institution_id != application.institution_id:
                        raise ValidationError(
                            "A student record for this email already exists in "
                            "another institution. Please use a different email "
                            "or remove the existing record first."
                        )
                    # Update existing student if needed
                    existing_student.program = program
                    existing_student.current_year = course_year
                    existing_student.academic_year = academic_year
                    existing_student.admission_cycle = admission_cycle_to_use
                    # Enrolling via admissions means the student is enrolled,
                    # not merely admitted (matches the enrollment module's flow)
                    existing_student.status = 'enrolled'
                    if not existing_student.admission_date:
                        existing_student.admission_date = application.created_at.date() if application.created_at else timezone.localdate()
                    existing_student.save()

                    ensure_student_academic_setup(existing_student)
                    register_application_subjects(existing_student, application)
                    return existing_student

                # Create student record
                if not (program and academic_year):
                    # Cannot generate a proper ID without program/academic year
                    # (ValidationError is imported at module level)
                    raise ValidationError(
                        "Program and academic year are required to generate a student_id for enrollment"
                    )

                student_kwargs = dict(
                    user=user,
                    department=program.department if program else None,
                    program=program,
                    current_year=course_year,
                    admission_type='regular',
                    date_of_birth=application.date_of_birth,
                    gender=application.gender,
                    phone=application.phone,
                    address=application.previous_school if application.previous_school else 'N/A',
                    status='enrolled',
                    academic_year=academic_year,
                    admission_cycle=admission_cycle_to_use,
                    admission_date=application.created_at.date() if application.created_at else timezone.localdate(),
                    institution=application.institution
                )

                student_id = self.generate_student_id(program, academic_year)
                try:
                    # Savepoint so a student_id collision doesn't poison the outer transaction
                    with transaction.atomic():
                        student = Student.objects.create(student_id=student_id, **student_kwargs)
                except IntegrityError:
                    # student_id collision - retry with the next available sequence
                    student_id = self.generate_student_id(program, academic_year)
                    with transaction.atomic():
                        student = Student.objects.create(student_id=student_id, **student_kwargs)

                logger.info(f"Created student {student.student_id} from application {application.application_number}")

                # Ensure section is assigned to the student
                ensure_student_academic_setup(student)
                register_application_subjects(student, application)

                return student

        except Exception as e:
            logger.error(f"Error converting application to student: {str(e)}")
            raise


def register_application_subjects(student, application):
    """
    Register the student for the core subjects of their course year and
    auto-approve the elective language chosen in the admission application.

    Creates the academic record for the entry year. Idempotent: safe to
    call multiple times (existing records are left untouched).
    """
    elective = None
    if student.current_year:
        elective = application.chosen_elective_subjects.filter(
            course_year=student.current_year
        ).first()

    register_student_subjects(student, elective_course_subject=elective)


def register_student_subjects(student, elective_course_subject=None):
    """
    Register the student for the core subjects of their course year and
    (optionally) auto-approve the given elective language.

    Creates the academic record for the course year. Used by admission
    conversion, student creation and bulk import. Idempotent: safe to
    call multiple times (existing records are left untouched).
    """
    from academic.models import CourseSubject
    from student.models import StudentAcademicRecord
    from enrollment.models import ElectiveSelection

    if not student.current_year:
        return

    # Academic record for the course year
    if student.academic_year:
        StudentAcademicRecord.objects.get_or_create(
            student=student,
            course_year=student.current_year,
            defaults={'academic_year': student.academic_year, 'institution': student.institution}
        )

    # Core (non-elective) subjects of the course year
    core_subjects = CourseSubject.objects.filter(
        course_year=student.current_year,
        is_elective=False
    )
    for course_subject in core_subjects:
        StudentSubjectRegistration.objects.get_or_create(
            student=student,
            course_subject=course_subject,
            defaults={'status': 'registered', 'institution': student.institution}
        )

    # Elective language (only if it belongs to the student's course year)
    elective = elective_course_subject
    if elective is not None and elective.course_year_id != student.current_year_id:
        elective = None

    if elective:
        selection, _ = ElectiveSelection.objects.get_or_create(
            student=student,
            course_year=student.current_year,
            defaults={
                'chosen_elective_subject': elective,
                'is_approved': True,
                'approved_at': timezone.now(),
                'institution': student.institution
            }
        )
        if not selection.is_approved:
            selection.is_approved = True
            selection.approved_at = timezone.now()
            selection.save()
        StudentSubjectRegistration.objects.get_or_create(
            student=student,
            course_subject=elective,
            defaults={'status': 'registered', 'institution': student.institution}
        )


def ensure_student_academic_setup(student):
    """
    Ensure student has proper academic year and section setup.
    Called during student creation and promotion.
    """
    from academic.models import AcademicYear, Section

    if not student.academic_year:
        # Set to current academic year
        current_academic_year = AcademicYear.objects.filter(is_current=True).first()
        if current_academic_year:
            student.academic_year = current_academic_year
            student.save()

    if not student.current_section and student.current_year:
        # Try to assign to a section
        available_sections = Section.objects.filter(
            course_year=student.current_year,
            institution=student.institution
        ).first()

        if available_sections:
            student.current_section = available_sections
            student.save()

    return student


def assign_section_for_year(student, course_year=None):
    """
    Assign the student to the first active section of the given course year
    that still has free capacity (mirrors assign_sections_to_students logic).

    Clears current_section when the year has no section with capacity so the
    student can be picked up by the manual assignment command instead of
    silently staying in a section belonging to their previous year.
    """
    from academic.models import Section

    target_year = course_year or student.current_year
    if not target_year:
        return None

    for section in Section.objects.filter(course_year=target_year, is_active=True).order_by('name'):
        current_count = Student.objects.filter(
            current_section=section,
            is_active=True
        ).count()
        if current_count < section.capacity:
            student.current_section = section
            student.save(update_fields=['current_section'])
            return section

    student.current_section = None
    student.save(update_fields=['current_section'])
    return None


def carry_elective_to_year(student, to_year):
    """
    Resolve the elective CourseSubject in ``to_year`` that continues the
    student's approved language elective from an earlier course year.

    Returns None when the student has no approved elective or the language is
    not offered as an elective in the new year.
    """
    from academic.models import CourseSubject
    from enrollment.models import ElectiveSelection

    approved = (
        ElectiveSelection.objects.filter(student=student, is_approved=True)
        .exclude(course_year=to_year)
        .select_related('chosen_elective_subject__subject')
        .order_by('-approved_at', '-id')
        .first()
    )
    if not approved or not approved.chosen_elective_subject:
        return None

    return CourseSubject.objects.filter(
        course_year=to_year,
        subject=approved.chosen_elective_subject.subject,
        is_elective=True,
    ).first()


class CarryForwardService:
    """Service for handling automatic carry-forward of failed subjects"""

    @staticmethod
    def get_failed_subjects_for_student(student):
        """
        Get all failed/withdrawn subjects for a student that haven't been carried forward yet
        """
        return StudentSubjectRegistration.objects.filter(
            student=student,
            status__in=['failed', 'withdrew'],
            is_carry_forward=False
        ).select_related('course_subject__subject', 'academic_year')

    @staticmethod
    def has_already_registered(student, course_subject, academic_year):
        """Check if student is already registered for this subject in the given academic year"""
        return StudentSubjectRegistration.objects.filter(
            student=student,
            course_subject=course_subject,
            academic_year=academic_year
        ).exists()

    @staticmethod
    def carry_forward_subject(student, failed_registration, new_academic_year):
        """
        Carry forward a single failed subject to a new academic year
        """
        try:
            with transaction.atomic():
                # Check if already registered in the new academic year
                if CarryForwardService.has_already_registered(
                    student,
                    failed_registration.course_subject,
                    new_academic_year
                ):
                    logger.info(
                        f"Student {student.student_id} already registered for "
                        f"{failed_registration.course_subject.subject.name} in {new_academic_year.year}"
                    )
                    return None, "already_registered"

                # Create carry-forward registration
                carry_forward = StudentSubjectRegistration.objects.create(
                    student=student,
                    course_subject=failed_registration.course_subject,
                    academic_year=new_academic_year,
                    status='registered',
                    is_carry_forward=True,
                    original_registration=failed_registration,
                    carry_forward_reason=failed_registration.status
                )

                logger.info(
                    f"Carried forward {failed_registration.course_subject.subject.name} "
                    f"for student {student.student_id} to {new_academic_year.year}"
                )
                return carry_forward, "success"

        except Exception as e:
            logger.error(f"Error carrying forward subject for {student.student_id}: {str(e)}")
            return None, f"error: {str(e)}"

    @staticmethod
    def carry_forward_all_failed_subjects(student, new_academic_year=None, dry_run=False):
        """
        Carry forward all failed subjects for a student to a new academic year

        Args:
            student: The student object
            new_academic_year: Target academic year (defaults to student's current academic year)
            dry_run: If True, simulate without making changes

        Returns:
            dict with results: {'carried_forward': int, 'skipped': int, 'failed': int, 'details': list}
        """
        if new_academic_year is None:
            new_academic_year = student.academic_year

        if not new_academic_year:
            return {'error': 'No academic year specified and student has no current academic year'}

        failed_subjects = CarryForwardService.get_failed_subjects_for_student(student)

        results = {
            'carried_forward': 0,
            'skipped': 0,
            'failed': 0,
            'details': []
        }

        for failed_reg in failed_subjects:
            subject_name = failed_reg.course_subject.subject.name
            failed_year = failed_reg.academic_year.year if failed_reg.academic_year else 'Unknown'

            # Check if already registered
            if CarryForwardService.has_already_registered(
                student, failed_reg.course_subject, new_academic_year
            ):
                results['skipped'] += 1
                results['details'].append({
                    'subject': subject_name,
                    'status': 'skipped',
                    'reason': 'already_registered',
                    'failed_in_year': failed_year
                })
                continue

            if dry_run:
                results['carried_forward'] += 1
                results['details'].append({
                    'subject': subject_name,
                    'status': 'would_carry_forward',
                    'failed_in_year': failed_year
                })
                continue

            # Perform carry forward
            carry_forward, status = CarryForwardService.carry_forward_subject(
                student, failed_reg, new_academic_year
            )

            if status == 'success':
                results['carried_forward'] += 1
                results['details'].append({
                    'subject': subject_name,
                    'status': 'carried_forward',
                    'failed_in_year': failed_year
                })
            elif status == 'already_registered':
                results['skipped'] += 1
                results['details'].append({
                    'subject': subject_name,
                    'status': 'skipped',
                    'reason': 'already_registered',
                    'failed_in_year': failed_year
                })
            else:
                results['failed'] += 1
                results['details'].append({
                    'subject': subject_name,
                    'status': 'failed',
                    'reason': status,
                    'failed_in_year': failed_year
                })

        return results

    @staticmethod
    def process_all_students(new_academic_year=None, dry_run=False):
        """
        Process all students with failed subjects and carry them forward to the new academic year

        Args:
            new_academic_year: Target academic year (defaults to current active academic year)
            dry_run: If True, simulate without making changes

        Returns:
            dict with aggregate results
        """
        if new_academic_year is None:
            new_academic_year = AcademicYear.objects.filter(is_current=True).first()

        if not new_academic_year:
            return {'error': 'No current academic year found'}

        # Get all students with failed subjects
        students_with_failures = Student.objects.filter(
            subject_registrations__status__in=['failed', 'withdrew'],
            subject_registrations__is_carry_forward=False
        ).distinct()

        aggregate_results = {
            'academic_year': new_academic_year.year,
            'total_students': students_with_failures.count(),
            'total_carried_forward': 0,
            'total_skipped': 0,
            'total_failed': 0,
            'student_results': []
        }

        for student in students_with_failures:
            student_result = CarryForwardService.carry_forward_all_failed_subjects(
                student, new_academic_year, dry_run
            )

            aggregate_results['total_carried_forward'] += student_result.get('carried_forward', 0)
            aggregate_results['total_skipped'] += student_result.get('skipped', 0)
            aggregate_results['total_failed'] += student_result.get('failed', 0)

            aggregate_results['student_results'].append({
                'student_id': student.student_id,
                'student_name': student.user.get_full_name(),
                **student_result
            })

        return aggregate_results


def process_carry_forward_for_student_promotion(student, new_academic_year=None):
    """
    Convenience function to process carry-forward during student promotion.

    This is designed to be called when students are promoted from one year to the next.
    It automatically carries forward any failed subjects to the new academic year.

    Args:
        student: The student object being promoted
        new_academic_year: Target academic year (defaults to current active academic year)

    Returns:
        dict: Results of the carry-forward operation

    Example:
        # When promoting a student from 1st year to 2nd year
        student.current_year = second_year
        student.save()

        # Automatically carry forward failed subjects
        results = process_carry_forward_for_student_promotion(student)
        print(f"Carried forward {results['carried_forward']} subjects")
    """
    return CarryForwardService.carry_forward_all_failed_subjects(
        student=student,
        new_academic_year=new_academic_year,
        dry_run=False
    )


def bulk_carry_forward_for_promoted_students(students, new_academic_year=None):
    """
    Process carry-forward for multiple students being promoted.

    Args:
        students: QuerySet or list of Student objects
        new_academic_year: Target academic year (defaults to current active academic year)

    Returns:
        dict: Aggregate results for all students

    Example:
        # When promoting a batch of students
        promoted_students = Student.objects.filter(current_year__name='1st Year')
        results = bulk_carry_forward_for_promoted_students(promoted_students)
    """
    if new_academic_year is None:
        new_academic_year = AcademicYear.objects.filter(is_current=True).first()

    if not new_academic_year:
        return {'error': 'No current academic year found and none specified'}

    aggregate_results = {
        'academic_year': new_academic_year.year,
        'total_students': 0,
        'total_carried_forward': 0,
        'total_skipped': 0,
        'total_failed': 0,
        'student_results': []
    }

    for student in students:
        student_result = CarryForwardService.carry_forward_all_failed_subjects(
            student, new_academic_year, dry_run=False
        )

        aggregate_results['total_students'] += 1
        aggregate_results['total_carried_forward'] += student_result.get('carried_forward', 0)
        aggregate_results['total_skipped'] += student_result.get('skipped', 0)
        aggregate_results['total_failed'] += student_result.get('failed', 0)

        aggregate_results['student_results'].append({
            'student_id': student.student_id,
            'student_name': student.user.get_full_name(),
            **student_result
        })

    return aggregate_results