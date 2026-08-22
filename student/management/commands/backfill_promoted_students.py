from django.core.management.base import BaseCommand
from django.db import transaction

from academic.models import CourseSubject, Section, StudentAcademicRecord
from institution.models import set_allow_all
from student.models import Student
from student.services import (
    assign_section_for_year,
    carry_elective_to_year,
    register_student_subjects,
)


class Command(BaseCommand):
    help = (
        'Backfill academic setup for already-promoted students: ensures each '
        'student has an academic record, a section in their current year, core '
        'subject registrations for the current year, and the language elective '
        'carried forward from the previous year. Safe to re-run (idempotent).'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        # Management commands run without a request institution context
        set_allow_all(True)

        students = Student.objects.filter(is_active=True).select_related(
            'current_year', 'current_year__program', 'academic_year'
        )

        stats = {'sections': 0, 'subjects': 0, 'electives': 0, 'skipped': 0}

        for student in students:
            year = student.current_year
            if not year:
                stats['skipped'] += 1
                continue

            section_note = ''
            section = student.current_section
            if not section or section.course_year_id != year.id:
                if dry_run:
                    section_note = f'would assign section in {year.name}'
                else:
                    with transaction.atomic():
                        section = assign_section_for_year(student, year)
                stats['sections'] += 1
                section_note = section_note or f'section -> {section.name if section else "none available"}'

            # Core subject registrations for the current year
            core_subjects = CourseSubject.objects.filter(course_year=year, is_elective=False)
            missing_core = [
                cs for cs in core_subjects
                if not student.subject_registrations.filter(course_subject=cs).exists()
            ]

            elective = carry_elective_to_year(student, year)
            elective_missing = elective and not student.subject_registrations.filter(
                course_subject=elective
            ).exists()

            if dry_run:
                self.stdout.write(
                    f'{student.student_id}: {section_note}; '
                    f'{len(missing_core)} core subjects missing'
                    + (f'; elective {elective.subject.code} missing' if elective_missing else '')
                )
                if missing_core:
                    stats['subjects'] += len(missing_core)
                if elective_missing:
                    stats['electives'] += 1
                continue

            with transaction.atomic():
                if student.academic_year:
                    StudentAcademicRecord.objects.get_or_create(
                        student=student,
                        course_year=year,
                        defaults={
                            'academic_year': student.academic_year,
                            'institution': student.institution,
                        },
                    )
                register_student_subjects(student, elective_course_subject=elective)

            self.stdout.write(
                f'{student.student_id}: {section_note}; '
                f'registered {len(missing_core)} core subjects'
                + (f'; carried elective {elective.subject.code}' if elective_missing else '')
            )
            stats['subjects'] += len(missing_core)
            if elective_missing:
                stats['electives'] += 1

        if dry_run:
            self.stdout.write(self.style.WARNING(f"DRY RUN: {stats}"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Complete: {stats}"))
