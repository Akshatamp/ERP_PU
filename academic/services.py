"""
Shared academic services.

Seat-allocation helpers keep Year-1 (intake) section capacity in sync with
the admission cycle's total seats for a program.

Course-subject mirroring keeps Year 2's subject mapping identical to Year 1's
so programs never have to be mapped per-year: creating a Year-1 CourseSubject
automatically creates its Year-2 twin.
"""
from .models import CourseSubject, CourseYear, Section


YEAR2_NAME_TEMPLATE = '{short} - Year II'


def _get_or_create_year2(program, academic_year_id=None):
    """Return (year2, created) for the program's academic year, creating it when missing.

    When academic_year_id is omitted it falls back to the program's current
    (is_current=True) academic year, then any Year-1 row.
    """
    if academic_year_id is None:
        academic_year_id = (
            program.course_years.filter(
                year_number=1, is_current=True
            ).values_list('academic_year_id', flat=True).first()
            or program.course_years.filter(
                year_number=1
            ).values_list('academic_year_id', flat=True).first()
        )

    year2 = (
        CourseYear._base_manager.filter(
            program=program,
            year_number=2,
            academic_year_id=academic_year_id,
        ).first()
    )
    if year2:
        return year2, False
    program = program.__class__._base_manager.filter(pk=program.pk).first()
    year2 = CourseYear._base_manager.create(
        program=program,
        year_number=2,
        name=YEAR2_NAME_TEMPLATE.format(
            short=(program.short_name or program.code or '').strip() or 'Program'
        ),
        academic_year_id=academic_year_id,
        is_current=False,
        status='active',
        institution_id=program.institution_id,
    )
    return year2, True


def mirror_course_subject_to_year2(course_subject):
    """
    Keep Year 2 mapped like Year 1: for a Year-1 CourseSubject, ensure the
    program's Year-2 CourseYear exists and carries a twin CourseSubject for
    the same SubjectMaster (same elective/practical flags and weekly hours).

    Returns the Year-2 twin, or the original row when it is not a Year-1
    subject. Idempotent - existing twins are never modified (Year-2 rows are
    independently editable after creation).
    """
    if course_subject.course_year_id is None:
        return course_subject
    source_year = (
        CourseYear._base_manager.filter(pk=course_subject.course_year_id).first()
    )
    if not source_year or source_year.year_number != 1:
        return course_subject

    year2, _ = _get_or_create_year2(source_year.program, source_year.academic_year_id)

    twin, _ = CourseSubject._base_manager.get_or_create(
        course_year=year2,
        subject_id=course_subject.subject_id,
        defaults={
            'is_elective': course_subject.is_elective,
            'is_practical': course_subject.is_practical,
            'lecture_hours_per_week': course_subject.lecture_hours_per_week,
            'practical_hours_per_week': course_subject.practical_hours_per_week,
            'institution_id': course_subject.institution_id or year2.institution_id,
        },
    )
    return twin


def sync_year1_subjects_to_year2(year2):
    """
    Mirror ALL of the program's Year-1 subjects into the given Year-2 course
    year. Used when a Year-2 year is created after Year 1 was already mapped.
    Returns the number of twins created.
    """
    if year2 is None or year2.year_number != 2:
        return 0

    created = 0
    year1_subjects = CourseSubject._base_manager.filter(
        course_year__program_id=year2.program_id,
        course_year__year_number=1,
        course_year__academic_year_id=year2.academic_year_id,
    )
    for source in year1_subjects:
        _, was_created = CourseSubject._base_manager.get_or_create(
            course_year=year2,
            subject_id=source.subject_id,
            defaults={
                'is_elective': source.is_elective,
                'is_practical': source.is_practical,
                'lecture_hours_per_week': source.lecture_hours_per_week,
                'practical_hours_per_week': source.practical_hours_per_week,
                'institution_id': source.institution_id or year2.institution_id,
            },
        )
        if was_created:
            created += 1
    return created


def get_program_year1_seat_status(program, academic_year_id=None):
    """
    Return the Year-1 seat allocation status for a program.

    Returns a dict:
        {
            'cycle': <open AdmissionCycle or None>,   # most recent upcoming/active
            'limit': <cycle.total_seats or None>,
            'allocated': <int>,                        # sum of ACTIVE Year-1 section capacities
            'sections': [<Section>, ...],               # those active Year-1 sections
        }

    `cycle` is None when the program has no open (upcoming/active) admission
    cycle — callers use this to skip seat validation.

    Intake seats are scoped to one academic year: admission cycles are created
    per (program, academic year), so a previous year's Year-1 sections must not
    consume the current cycle's seats. Pass `academic_year_id` to restrict both
    the section allocation and the cycle lookup to that year; omit it to
    inspect the program as a whole.
    """
    from admissions.models import AdmissionCycle

    sections_qs = Section.objects.filter(
        course_year__program=program,
        course_year__year_number=1,
        is_active=True,
    )
    if academic_year_id is not None:
        sections_qs = sections_qs.filter(course_year__academic_year_id=academic_year_id)
    sections = list(sections_qs.select_related('course_year'))
    allocated = sum(section.capacity for section in sections)

    cycle_qs = AdmissionCycle.objects.filter(
        program=program,
        status__in=['upcoming', 'active'],
    )
    if academic_year_id is not None:
        cycle_qs = cycle_qs.filter(academic_year_id=academic_year_id)
    cycle = cycle_qs.order_by('-created_at').first()

    return {
        'cycle': cycle,
        'limit': cycle.total_seats if cycle else None,
        'allocated': allocated,
        'sections': sections,
    }
