from django.db import transaction, IntegrityError, connection
from django.core.exceptions import ValidationError
from django.utils import timezone
from student.models import Student, StudentSubjectRegistration
from academic.models import AcademicYear
import logging

logger = logging.getLogger(__name__)


def find_student_for_application(application):
    """Return the Student corresponding to this application, if any.

    Emails are no longer unique (siblings may share a parent's email), so a
    bare email lookup can match the wrong sibling. Resolution order:
    1. The application's already-linked student.
    2. A student whose user shares the email AND institution AND full name.
    Returns None when nothing matches unambiguously.
    """
    if application.student_id:
        return Student._base_manager.filter(pk=application.student_id).first()
    return Student._base_manager.filter(
        user__email__iexact=application.email,
        user__institution_id=application.institution_id,
        user__first_name__iexact=application.first_name,
        user__last_name__iexact=application.last_name,
    ).first()


def filter_students_for_course_subject(students_qs, course_subject, academic_year=None):
    """Restrict a student queryset to those actually enrolled in the subject.

    Core (non-elective) subjects are taken by the whole section/course year,
    so the queryset is returned unchanged. Elective subjects (e.g. language
    options) are only taken by students who chose them, so the queryset is
    filtered to:

    1. Students with a StudentSubjectRegistration for this course_subject
       (and academic year, when given).
    2. Legacy fallback: students with an approved ElectiveSelection for the
       same underlying subject (used before registrations were synced).
    """
    if not course_subject or not getattr(course_subject, 'is_elective', False):
        return students_qs

    eligible_ids = StudentSubjectRegistration.objects.filter(
        course_subject=course_subject,
        student__in=students_qs,
    )
    if academic_year:
        eligible_ids = eligible_ids.filter(academic_year=academic_year)

    eligible_ids = list(
        eligible_ids.values_list('student_id', flat=True)
    )

    if not eligible_ids:
        from enrollment.models import ElectiveSelection

        eligible_ids = list(
            ElectiveSelection.objects.filter(
                student__in=students_qs,
                is_approved=True,
                chosen_elective_subject__subject=course_subject.subject,
            ).values_list('student_id', flat=True)
        )

    return students_qs.filter(id__in=eligible_ids)


def get_registered_subjects(profile):
    """
    Merge the student's registered subjects (published timetable for their
    section + approved elective + StudentSubjectRegistration rows) into a
    de-duplicated list - the same merge the /student/my-subjects/ endpoint
    returns. Shared by MySubjectsListView and the attendance summary so a
    student's subject list looks identical everywhere.

    Returns a list of dicts:
    {id, course_subject, subject_code, subject_name, is_elective, status}
    """
    from academic.models import CourseSubject
    from timetable.models import TimetableEntry

    subjects = []
    subject_ids = set()

    # Timetable contributions (non-elective, published, AY-scoped)
    if profile.current_section:
        te_qs = TimetableEntry.objects.filter(
            section=profile.current_section,
            is_published=True,
            course_subject__is_elective=False,
        )
        academic_year = profile.academic_year or AcademicYear.objects.filter(is_current=True).first()
        if academic_year:
            te_qs = te_qs.filter(academic_year=academic_year)
        subject_ids.update(te_qs.values_list('course_subject_id', flat=True).distinct())

    # Add elective selections
    elective = profile.elective_selections.filter(
        is_approved=True
    ).select_related('chosen_elective_subject__subject').first()
    if elective:
        subject_ids.add(elective.chosen_elective_subject_id)

    # Always merge in the student's registrations: the section
    # timetable may be missing or only partially published, in which
    # case an exclusive either/or would hide subjects the student is
    # genuinely registered for. Promoted students accumulate
    # registrations across years - pick ONE CourseSubject per distinct
    # Subject, preferring the student's current course year.
    from datetime import date as _date

    current_year_id = profile.current_year_id
    chosen = {}  # subject_id -> (priority tuple, course_subject_id)
    registrations = StudentSubjectRegistration.objects.filter(
        student=profile
    ).select_related('course_subject', 'academic_year')
    for reg in registrations:
        cs = reg.course_subject
        if cs is None:
            continue
        is_current = bool(current_year_id) and cs.course_year_id == current_year_id
        ay_start = reg.academic_year.start_date if reg.academic_year else _date.min
        candidate = ((1 if is_current else 0, ay_start, reg.id), cs.id)
        existing = chosen.get(cs.subject_id)
        if existing is None or candidate[0] > existing[0]:
            chosen[cs.subject_id] = candidate
    subject_ids.update(cs_id for _, cs_id in chosen.values())

    course_subjects = CourseSubject.objects.filter(
        id__in=subject_ids
    ).select_related('subject').order_by('subject__code')

    seen_subject_ids = set()
    for cs in course_subjects:
        # Final guard: the timetable and the registration dedupe can
        # contribute different CourseSubject rows for the SAME Subject
        # (e.g. a Year-1 timetable entry alongside a Year-2 twin
        # registration) - render each Subject only once
        if cs.subject_id in seen_subject_ids:
            continue
        if cs.is_elective and (not elective or elective.chosen_elective_subject_id != cs.id):
            continue
        seen_subject_ids.add(cs.subject_id)
        subjects.append({
            'id': cs.id,
            'course_subject': cs.id,
            'subject_id': cs.subject_id,
            'subject_code': cs.subject.code,
            'subject_name': cs.subject.name,
            'is_elective': cs.is_elective,
            'status': 'approved' if cs.is_elective else 'registered',
        })

    return subjects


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
        # (bypasses InstitutionAwareManager so uniqueness is checked per institution,
        # avoiding sequence clashes across different institutions sharing a prefix)
        from institution.models import get_current_institution
        institution = get_current_institution()
        existing_sequences = []
        with connection.cursor() as cursor:
            if institution is not None:
                cursor.execute('''
                    SELECT student_id
                    FROM student_student
                    WHERE student_id LIKE %s
                    AND institution_id = %s
                ''', [f'{prefix}%', institution.id])
            else:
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
                # Reuse an existing account only when it belongs to THIS
                # institution and has no student profile yet (e.g. pre-created
                # by an admin). Emails are no longer globally unique - a shared
                # parent email must produce separate accounts per sibling; the
                # name+email resolver in find_student_for_application handles
                # genuine re-enrollments before this is ever called.
                existing_user = CustomUser.objects.filter(
                    email__iexact=application.email,
                    institution=application.institution,
                    student_profile__isnull=True,
                ).first()

                if not existing_user:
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

                    if application.phone:
                        user_data['phone'] = application.phone

                    # Generate initial password from date of birth (DDMMYYYY),
                    # matching the convention used for admin-created students,
                    # so converted students can log in immediately.
                    if application.date_of_birth:
                        user_data['password'] = application.date_of_birth.strftime('%d%m%Y')

                    user = CustomUser.objects.create_user(**user_data)
                else:
                    user = existing_user
                    if application.phone and not user.phone:
                        user.phone = application.phone
                        user.save(update_fields=['phone'])

                # Get program and course year from admission cycle or application preferences
                admission_cycle_to_use = admission_cycle or application.admission_cycle
                program = admission_cycle_to_use.program if admission_cycle_to_use else application.program_preference_1

                # Find appropriate course year for the program (Year 1 for new
                # students), preferring the admission cycle's own academic year
                # so each session's intake maps to its own Year-1 row.
                from academic.models import CourseYear
                course_year = None
                if (
                    admission_cycle_to_use
                    and admission_cycle_to_use.academic_year_id
                ):
                    course_year = CourseYear.objects.filter(
                        program=program,
                        year_number=1,
                        academic_year=admission_cycle_to_use.academic_year,
                    ).first()
                if course_year is None:
                    course_year = CourseYear.objects.filter(
                        program=program, year_number=1
                    ).first()
                if not course_year:
                    raise ValidationError(
                        "The selected program has no Year 1 course year configured; "
                        "cannot enroll the student."
                    )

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

    # Core (non-elective) subjects of the course year. The lookup includes
    # the student's academic year so the DB's (student, course_subject,
    # academic_year) unique constraint can dedupe; rows with a NULL academic
    # year from older flows are adopted rather than twinned.
    core_subjects = CourseSubject.objects.filter(
        course_year=student.current_year,
        is_elective=False
    )
    for course_subject in core_subjects:
        existing = StudentSubjectRegistration._base_manager.filter(
            student=student,
            course_subject=course_subject,
            academic_year=student.academic_year,
        ).first()
        if existing:
            continue
        null_ay = None
        if student.academic_year:
            null_ay = StudentSubjectRegistration._base_manager.filter(
                student=student,
                course_subject=course_subject,
                academic_year__isnull=True,
            ).first()
        if null_ay:
            null_ay.academic_year = student.academic_year
            null_ay.save(update_fields=['academic_year'])
        else:
            StudentSubjectRegistration.objects.create(
                student=student,
                course_subject=course_subject,
                academic_year=student.academic_year,
                status='registered',
                institution=student.institution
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
        existing_elective = StudentSubjectRegistration._base_manager.filter(
            student=student,
            course_subject=elective,
            academic_year=student.academic_year,
        ).first()
        if not existing_elective:
            null_ay = None
            if student.academic_year:
                null_ay = StudentSubjectRegistration._base_manager.filter(
                    student=student,
                    course_subject=elective,
                    academic_year__isnull=True,
                ).first()
            if null_ay:
                null_ay.academic_year = student.academic_year
                null_ay.save(update_fields=['academic_year'])
            else:
                StudentSubjectRegistration.objects.create(
                    student=student,
                    course_subject=elective,
                    academic_year=student.academic_year,
                    status='registered',
                    institution=student.institution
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


def mirror_sections_to_year(from_year, to_year):
    """
    Create in ``to_year`` the sections that exist in ``from_year`` but are
    missing there, copying name, capacity and class teacher. Idempotent -
    existing sections are left untouched.
    """
    from academic.models import Section

    if not from_year or not to_year or not from_year.id or not to_year.id:
        return []

    created = []
    source_sections = Section._base_manager.filter(course_year=from_year).order_by('name')
    for src in source_sections:
        section, was_created = Section._base_manager.get_or_create(
            course_year=to_year,
            name=src.name,
            defaults={
                'capacity': src.capacity,
                'class_teacher_id': src.class_teacher_id,
                'is_active': True,
                'institution_id': to_year.institution_id or src.institution_id,
            },
        )
        if was_created:
            created.append(section)
    return created


def assign_section_for_year(student, course_year=None, preferred_name=None):
    """
    Assign the student to a section of the given course year.

    When ``preferred_name`` is given (promotion flow: the section name the
    student had in the previous year), the same-named section in the target
    year is used regardless of capacity - creating it (plus the rest of the
    source year's sections) via mirror_sections_to_year when missing.

    Without a preferred name, falls back to the first section with free
    capacity; if none has room the section is cleared so the manual
    assignment command can pick the student up.
    """
    from academic.models import Section

    target_year = course_year or student.current_year
    if not target_year:
        return None

    if preferred_name:
        section = Section._base_manager.filter(
            course_year=target_year, name=preferred_name
        ).first()
        if section is None:
            # Section missing in the target year - mirror the previous year's
            # sections, then retry by name. Determine the source year from the
            # student's current section first, falling back to the program's
            # year before the target year.
            source_year_id = None
            if student.current_section_id:
                source_year_id = Section._base_manager.filter(
                    pk=student.current_section_id
                ).values_list('course_year_id', flat=True).first()
            if source_year_id is None:
                source_year_id = type(target_year)._base_manager.filter(
                    program_id=target_year.program_id,
                    year_number=target_year.year_number - 1,
                ).values_list('id', flat=True).first()
            if source_year_id is not None:
                source_year = type(target_year)._base_manager.filter(pk=source_year_id).first()
                if source_year is not None:
                    mirror_sections_to_year(source_year, target_year)
                    section = Section._base_manager.filter(
                        course_year=target_year, name=preferred_name
                    ).first()
        if section is not None:
            student.current_section = section
            student.save(update_fields=['current_section'])
            return section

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


def carry_subjects_to_year(student, from_year, new_academic_year, to_year=None):
    """
    Register the student for the same subjects they had in ``from_year`` under
    ``new_academic_year`` - Year 2 keeps Year 1's subject mapping, so no
    per-year course-subject setup is required after promotion.

    When Year-2 twins of the Year-1 CourseSubjects exist (mirrored
    automatically by the Course Subjects page), the TWIN rows are registered
    so marks/timetable/My-Subjects align with the student's new current year.
    Falls back to the Year-1 rows otherwise. Carries the year's CORE subjects
    plus the student's single approved language elective (every elective row
    was previously carried, polluting the profile with languages the student
    never chose). Existing registration rows with a NULL academic_year are
    ADOPTED (their academic_year is set) instead of creating duplicates.
    Idempotent.
    """
    from academic.models import CourseSubject
    from enrollment.models import ElectiveSelection
    from student.models import StudentSubjectRegistration

    if not from_year or not new_academic_year:
        return {'registered': 0, 'elective': None}

    to_year = to_year or student.current_year

    def _resolve_twin(course_subject):
        """Prefer the same SubjectMaster mapped on the student's new year."""
        if not to_year or course_subject.course_year_id == to_year.id:
            return course_subject
        return (
            CourseSubject._base_manager.filter(
                course_year=to_year,
                subject_id=course_subject.subject_id,
            ).first()
            or course_subject
        )

    # Core subjects only; the chosen elective is resolved below
    source_subjects = list(
        CourseSubject._base_manager.filter(
            course_year=from_year, is_elective=False
        ).order_by('id')
    )

    # Carry ONLY the student's approved language elective: the same elective
    # CourseSubject row if it lives on from_year; otherwise the same language
    # offered as an elective on from_year
    source_elective = None
    approved = (
        ElectiveSelection._base_manager.filter(student=student, is_approved=True)
        .select_related('chosen_elective_subject__subject')
        .order_by('-approved_at', '-id')
        .first()
    )
    if approved and approved.chosen_elective_subject:
        chosen = approved.chosen_elective_subject
        if chosen.course_year_id == from_year.id:
            source_elective = chosen
        else:
            source_elective = CourseSubject._base_manager.filter(
                course_year=from_year,
                subject_id=chosen.subject_id,
                is_elective=True,
            ).first()

    if source_elective:
        source_subjects.append(source_elective)

    # Resolve the rows to register (Year-2 twins where available)
    subjects = [_resolve_twin(cs) for cs in source_subjects]
    elective = _resolve_twin(source_elective) if source_elective else None

    registered = 0
    for course_subject in subjects:
        # Prefer an existing row for this subject with a NULL academic year:
        # adopt it instead of creating a twin (older flows created rows
        # without an academic year, which could never be matched by the
        # (student, course_subject, academic_year) unique constraint)
        existing_null_ay = StudentSubjectRegistration._base_manager.filter(
            student=student,
            course_subject=course_subject,
            academic_year__isnull=True,
        ).first()

        if existing_null_ay:
            if existing_null_ay.academic_year_id != new_academic_year.id:
                existing_null_ay.academic_year = new_academic_year
                existing_null_ay.save(update_fields=['academic_year'])
                registered += 1
            continue

        _, created = StudentSubjectRegistration._base_manager.get_or_create(
            student=student,
            course_subject=course_subject,
            academic_year=new_academic_year,
            defaults={
                'status': 'registered',
                'institution_id': student.institution_id,
            },
        )
        if created:
            registered += 1

    # Ensure an approved ElectiveSelection on the TO year pointing at the
    # to-year elective row - My-Subjects and elective filters match the
    # selection's course_year against the student's current year
    if elective and to_year is not None:
        selection, _ = ElectiveSelection.objects.get_or_create(
            student=student,
            course_year=to_year,
            defaults={
                'chosen_elective_subject': elective,
                'is_approved': True,
                'approved_at': timezone.now(),
                'institution_id': student.institution_id,
            },
        )
        if not selection.is_approved:
            selection.is_approved = True
            selection.approved_at = timezone.now()
            selection.save(update_fields=['is_approved', 'approved_at'])

    return {'registered': registered, 'elective': elective}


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