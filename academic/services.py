"""
Shared academic services.

Seat-allocation helpers keep Year-1 (intake) section capacity in sync with
the admission cycle's total seats for a program.
"""
from .models import Section


def get_program_year1_seat_status(program):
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
    """
    from admissions.models import AdmissionCycle

    sections = list(
        Section.objects.filter(
            course_year__program=program,
            course_year__year_number=1,
            is_active=True,
        ).select_related('course_year')
    )
    allocated = sum(section.capacity for section in sections)

    cycle = (
        AdmissionCycle.objects.filter(
            program=program,
            status__in=['upcoming', 'active'],
        )
        .order_by('-created_at')
        .first()
    )

    return {
        'cycle': cycle,
        'limit': cycle.total_seats if cycle else None,
        'allocated': allocated,
        'sections': sections,
    }
