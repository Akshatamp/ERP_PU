from django.core.management.base import BaseCommand
from django.db.models import Q

from assignment.views import student_assignment_scope
from student.models import Student


class Command(BaseCommand):
    """Print, per student, which published assignments are visible and why.

    Run on the production host after deploying the assignment scoping fix to
    confirm previously hidden assignments now surface, e.g.:

        python manage.py audit_student_assignments
        python manage.py audit_student_assignments --username vinayakpatil6578
    """

    help = 'Audit which assignments each student can see via my-assignments.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--username',
            help='Only audit the student whose login username matches.',
        )

    def handle(self, *args, **options):
        from assignment.models import Assignment
        from enrollment.models import ElectiveSelection
        from student.models import StudentSubjectRegistration

        students = Student.objects.filter(is_active=True).select_related(
            'current_year', 'current_section', 'user'
        ).order_by('student_id')
        username = options.get('username')
        if username:
            students = students.filter(user__username=username)
            if not students.exists():
                self.stderr.write(f'No active student with username {username!r}.')
                return

        for student in students:
            year, section = student_assignment_scope(student)

            registered = set(
                StudentSubjectRegistration.objects.filter(
                    student=student,
                    course_subject__is_elective=True,
                ).values_list('course_subject_id', flat=True)
            )
            registered.update(
                ElectiveSelection.objects.filter(
                    student=student,
                    is_approved=True,
                    chosen_elective_subject__is_elective=True,
                ).values_list('chosen_elective_subject_id', flat=True)
            )

            elective_condition = Q(course_subject__is_elective=False)
            if registered:
                elective_condition |= Q(course_subject_id__in=registered)

            qs = Assignment.objects.filter(is_published=True).filter(elective_condition)
            if year and section:
                qs = qs.filter(
                    course_subject__course_year=year,
                ).filter(
                    Q(section=section) | Q(section__isnull=True),
                )
            elif year:
                qs = qs.filter(course_subject__course_year=year)
            elif section:
                qs = qs.filter(
                    Q(section=section) | Q(section__isnull=True),
                )
            else:
                qs = qs.filter(section__isnull=True)

            ids = sorted(qs.values_list('id', flat=True))
            self.stdout.write(
                f"{student.student_id:12} {student.user.username:20} "
                f"cy={getattr(year, 'id', None)} sec={getattr(section, 'id', None)} "
                f"-> assignments {ids}"
            )