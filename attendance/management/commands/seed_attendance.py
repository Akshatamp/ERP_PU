import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import CustomUser
from academic.models import CourseSubject, FacultySubjectAllocation, Section
from institution.models import Institution
from student.models import Student, StudentLeave, StudentSubjectRegistration
from timetable.models import TimeSlot

from attendance.models import Attendance, AttendanceRecord


# Per-student attendance profiles. ``late`` is not counted as present by the
# summary views, so the weights are tuned so the spread of students lands
# across the 75% defaulter threshold with a realistic bell curve.
PROFILE_WEIGHTS = {
    'excellent': 0.55,
    'good': 0.25,
    'average': 0.13,
    'poor': 0.07,
}

STATUS_PROFILES = {
    'excellent': [
        ('present', 0.93),
        ('absent', 0.01),
        ('leave', 0.02),
        ('medical_leave', 0.01),
        ('late', 0.03),
    ],
    'good': [
        ('present', 0.85),
        ('absent', 0.03),
        ('leave', 0.05),
        ('medical_leave', 0.02),
        ('late', 0.05),
    ],
    'average': [
        ('present', 0.72),
        ('absent', 0.09),
        ('leave', 0.10),
        ('medical_leave', 0.03),
        ('late', 0.06),
    ],
    'poor': [
        ('present', 0.58),
        ('absent', 0.20),
        ('leave', 0.12),
        ('medical_leave', 0.05),
        ('late', 0.05),
    ],
}

SESSION_STATUS_WEIGHTS = [
    ('approved', 0.60),
    ('submitted', 0.30),
    ('draft', 0.10),
]


class Command(BaseCommand):
    help = (
        'Seed attendance sessions for every section that has students, '
        'across all institutions'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--keep-existing',
            action='store_true',
            help='Do not delete existing attendance sessions before seeding.',
        )
        parser.add_argument(
            '--sessions',
            type=int,
            default=20,
            help='Attendance sessions to create per section (default: 20).',
        )
        parser.add_argument(
            '--days',
            type=int,
            default=30,
            help='Number of weekdays to spread sessions over (default: 30).',
        )
        parser.add_argument(
            '--seed',
            type=int,
            default=None,
            help='Seed for the random generator so runs are reproducible.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Report what would be created without writing anything.',
        )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def build_weekdays(self, count):
        """The last ``count`` weekdays (Mon-Fri) up to and including today."""
        today = timezone.localdate()
        days = []
        cursor = today
        while len(days) < count:
            if cursor.weekday() < 5:
                days.append(cursor)
            cursor -= timedelta(days=1)
        days.reverse()
        return days

    def resolve_faculty(self, section, course_subject, academic_year):
        """Best faculty for a session, degrading gracefully.

        Sections are not guaranteed to have a FacultySubjectAllocation for
        every subject, so fall back to any allocation on the section, then to
        any faculty in the section's institution.
        """
        allocation = FacultySubjectAllocation.objects.filter(
            section=section,
            course_subject=course_subject,
            academic_year=academic_year,
            is_active=True,
        ).select_related('faculty').first()
        if allocation:
            return allocation.faculty

        allocation = FacultySubjectAllocation.objects.filter(
            section=section,
            academic_year=academic_year,
            is_active=True,
        ).select_related('faculty').first()
        if allocation:
            return allocation.faculty

        faculty = CustomUser.objects.filter(
            role__name='faculty',
            institution=section.institution,
            is_active=True,
        ).first()
        if faculty:
            return faculty

        return CustomUser.objects.filter(role__name='faculty', is_active=True).first()

    def resolve_approver(self, institution):
        """An approver in the same institution as the session being approved."""
        for role_name in ('hod', 'principal', 'super_admin', 'admin_staff'):
            approver = CustomUser.objects.filter(
                role__name=role_name,
                institution=institution,
                is_active=True,
            ).first()
            if approver:
                return approver
        return None

    def resolve_slots(self, institution):
        slots = list(
            TimeSlot.objects.filter(
                institution=institution,
                break_type='none',
                is_active=True,
            ).order_by('start_time')
        )
        if slots:
            return slots
        return list(
            TimeSlot.objects.filter(institution=institution, is_active=True).order_by(
                'start_time'
            )
        )

    def collect_approved_leaves(self, students):
        """{student_id: [(from_date, to_date, leave_type), ...]} for approved leaves."""
        leaves = {}
        for leave in StudentLeave.objects.filter(
            student__in=students, status='approved'
        ):
            leaves.setdefault(leave.student_id, []).append(
                (leave.from_date, leave.to_date, leave.leave_type)
            )
        return leaves

    # ------------------------------------------------------------------
    # main
    # ------------------------------------------------------------------
    def handle(self, *args, **options):
        if options['seed'] is not None:
            random.seed(options['seed'])

        sessions_per_section = max(1, options['sessions'])
        weekday_count = max(1, options['days'])
        dry_run = options['dry_run']

        self.stdout.write("Seeding attendance data...")

        sections = list(
            Section.objects.filter(students__isnull=False)
            .distinct()
            .select_related('institution', 'course_year', 'course_year__academic_year')
            .order_by('institution_id', 'course_year_id', 'name')
        )
        if not sections:
            self.stdout.write(
                self.style.ERROR("No sections with students found. Run seed_students first.")
            )
            return

        total_students = sum(
            Student.objects.filter(current_section=section).count()
            for section in sections
        )
        self.stdout.write(
            f"Found {total_students} students across {len(sections)} sections "
            f"in {Section.objects.filter(pk__in=[s.pk for s in sections]).values('institution_id').distinct().count()} institutions."
        )

        # Warn about students whose own institution disagrees with their
        # section's. AttendanceRecord is institution-scoped, so records for
        # them land in the section's institution and stay invisible to a
        # login scoped to the student's own institution.
        for section in sections:
            mismatched = Student.objects.filter(current_section=section).exclude(
                institution_id=section.institution_id
            )
            for student in mismatched:
                self.stdout.write(
                    self.style.WARNING(
                        f"{student.student_id} belongs to institution "
                        f"{student.institution_id} but section {section.pk} belongs to "
                        f"institution {section.institution_id}. Their attendance will be "
                        f"recorded under institution {section.institution_id}. "
                        f"Run fix_student_institution to correct the source data."
                    )
                )

        if not options['keep_existing']:
            existing_sessions = Attendance.objects.count()
            existing_records = AttendanceRecord.objects.count()
            if dry_run:
                self.stdout.write(
                    f"[dry-run] Would delete {existing_sessions} sessions and "
                    f"{existing_records} records."
                )
            else:
                with transaction.atomic():
                    Attendance.objects.all().delete()
                    AttendanceRecord.objects.all().delete()
                self.stdout.write(
                    f"Deleted {existing_sessions} existing sessions and "
                    f"{existing_records} existing records."
                )
        else:
            self.stdout.write(
                self.style.WARNING(
                    "--keep-existing set: skipping deletion of existing attendance."
                )
            )

        weekdays = self.build_weekdays(weekday_count)
        self.stdout.write(
            f"Spreading {sessions_per_section} sessions per section across "
            f"{weekday_count} weekdays ({weekdays[0]} to {weekdays[-1]})."
        )

        created_sessions = 0
        created_records = 0
        covered_students = set()

        for section in sections:
            course_year = section.course_year
            academic_year = course_year.academic_year
            institution = section.institution

            students = list(
                Student.objects.filter(current_section=section).order_by('pk')
            )
            if not students:
                continue

            subjects = list(
                CourseSubject.objects.filter(
                    course_year=course_year, institution=institution
                ).select_related('subject').order_by('pk')
            )
            if not subjects:
                self.stdout.write(
                    self.style.WARNING(
                        f"Section {section.pk} ({section.name}) has no course subjects. "
                        f"Skipping."
                    )
                )
                continue

            slots = self.resolve_slots(institution)
            if not slots:
                self.stdout.write(
                    self.style.WARNING(
                        f"Section {section.pk} ({section.name}) has no time slots. "
                        f"Run seed_timetable first - sessions will be created without a slot."
                    )
                )

            approver = self.resolve_approver(institution)

            # Faculty and approvers are resolved once per (section, subject).
            faculty_map = {
                subject.pk: self.resolve_faculty(section, subject, academic_year)
                for subject in subjects
            }
            missing_faculty = [
                subject.subject.name
                for subject in subjects
                if faculty_map[subject.pk] is None
            ]
            if missing_faculty:
                self.stdout.write(
                    self.style.WARNING(
                        f"Section {section.pk} ({section.name}) has no faculty for: "
                        f"{', '.join(missing_faculty)}. Run seed_timetable first - "
                        f"those sessions will have no faculty."
                    )
                )

            # Limit each student to the subjects they are registered for in
            # this course year; fall back to all section subjects when a
            # student has no registrations at all.
            registrations = {}
            for student in students:
                registered = set(
                    StudentSubjectRegistration.objects.filter(
                        student=student,
                        course_subject__course_year=course_year,
                    ).values_list('course_subject_id', flat=True)
                )
                registrations[student.pk] = registered or {
                    subject.pk for subject in subjects
                }

            profiles = {
                student.pk: random.choices(
                    list(PROFILE_WEIGHTS), weights=list(PROFILE_WEIGHTS.values())
                )[0]
                for student in students
            }
            approved_leaves = self.collect_approved_leaves(students)

            section_sessions = 0
            section_records = 0

            for _ in range(sessions_per_section):
                date = random.choice(weekdays)
                subject = random.choice(subjects)

                # The DB enforces unique (section, date, course_subject).
                if Attendance.objects.filter(
                    section=section, date=date, course_subject=subject
                ).exists():
                    continue

                faculty = faculty_map[subject.pk]
                slot = random.choice(slots) if slots else None
                session_status = random.choices(
                    [status for status, _ in SESSION_STATUS_WEIGHTS],
                    weights=[weight for _, weight in SESSION_STATUS_WEIGHTS],
                )[0]

                now = timezone.now()
                submitted_at = (
                    now if session_status in ('submitted', 'approved') else None
                )
                approved_by = approver if session_status == 'approved' else None
                approved_at = now if session_status == 'approved' else None

                if dry_run:
                    covered_students.update(
                        s.pk
                        for s in students
                        if subject.pk in registrations[s.pk]
                    )
                    section_sessions += 1
                    section_records += sum(
                        1
                        for s in students
                        if subject.pk in registrations[s.pk]
                    )
                    continue

                attendance = Attendance.objects.create(
                    institution=institution,
                    faculty=faculty,
                    course_subject=subject,
                    section=section,
                    date=date,
                    time_slot=slot,
                    academic_year=academic_year,
                    status=session_status,
                    submitted_at=submitted_at,
                    approved_by=approved_by,
                    approved_at=approved_at,
                )

                rows = []
                for student in students:
                    if subject.pk not in registrations[student.pk]:
                        continue

                    status = None
                    for from_date, to_date, leave_type in approved_leaves.get(
                        student.pk, []
                    ):
                        if from_date <= date <= to_date:
                            status = (
                                'medical_leave'
                                if leave_type in ('sick', 'medical')
                                else 'leave'
                            )
                            break

                    if status is None:
                        weights = STATUS_PROFILES[profiles[student.pk]]
                        status = random.choices(
                            [value for value, _ in weights],
                            weights=[weight for _, weight in weights],
                        )[0]

                    rows.append(
                        AttendanceRecord(
                            institution=institution,
                            attendance=attendance,
                            student=student,
                            status=status,
                            remarks='',
                        )
                    )

                AttendanceRecord.objects.bulk_create(rows)
                section_sessions += 1
                section_records += len(rows)
                covered_students.update(
                    s.pk for s in students if subject.pk in registrations[s.pk]
                )

            created_sessions += section_sessions
            created_records += section_records
            self.stdout.write(
                self.style.SUCCESS(
                    f"Section {section.pk} ({section.name}, "
                    f"Year {course_year.year_number}, {institution.short_name}): "
                    f"{len(students)} students, {section_sessions} sessions, "
                    f"{section_records} records."
                )
            )

        prefix = "[dry-run] Would create" if dry_run else "Created"
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefix} {created_sessions} attendance sessions and "
                f"{created_records} attendance records covering "
                f"{len(covered_students)}/{total_students} students."
            )
        )

        if len(covered_students) < total_students:
            missing = total_students - len(covered_students)
            self.stdout.write(
                self.style.WARNING(
                    f"{missing} student(s) received no records - they have no "
                    f"course subjects registered for their section's course year."
                )
            )

        self.stdout.write(self.style.SUCCESS("All attendance data seeded successfully."))