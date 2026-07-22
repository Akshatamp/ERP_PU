import random
import decimal
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import CustomUser
from academic.models import CourseSubject, Section, AcademicYear, FacultySubjectAllocation
from student.models import Student
from assignment.models import Assignment, AssignmentSubmission

class Command(BaseCommand):
    help = 'Seed assignments and submissions for all PUC sections'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding assignment data...")

        try:
            academic_year = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
            if not academic_year:
                self.stdout.write(self.style.ERROR("No academic year found"))
                return

            sections = Section.objects.filter(course_year__program__code='PCMB', course_year__year_number=1)
            if not sections.exists():
                self.stdout.write(self.style.ERROR("No sections found. Run seed_academic_data first."))
                return

            super_admin = CustomUser.objects.filter(role__name='super_admin').first()
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Prerequisite data missing: {e}"))
            return

        assignment_types = ['homework', 'lab', 'project', 'quiz']
        assignments_created = 0
        submissions_created = 0

        for section in sections:
            subjects = CourseSubject.objects.filter(course_year=section.course_year)
            students = list(Student.objects.filter(current_section=section))

            if not students:
                self.stdout.write(f"  No students in Section {section.name}, skipping")
                continue

            for subject in subjects:
                alloc = FacultySubjectAllocation.objects.filter(course_subject=subject, section=section).first()
                if not alloc:
                    continue
                faculty = alloc.faculty

                for atype in assignment_types:
                    title = f"{subject.subject.name} - {atype.capitalize()} {random.randint(1, 3)}"
                    due_date = timezone.now() + timedelta(days=random.randint(-5, 10))

                    assignment, created = Assignment.objects.get_or_create(
                        title=title,
                        course_subject=subject,
                        section=section,
                        defaults={
                            'description': f"Complete the {atype} for {subject.subject.name}. Section {section.name}.",
                            'faculty': faculty,
                            'academic_year': academic_year,
                            'assignment_type': atype,
                            'max_marks': random.choice([50, 100]),
                            'due_date': due_date,
                            'is_published': True,
                            'status': 'published'
                        }
                    )

                    if created:
                        assignments_created += 1
                        self.stdout.write(self.style.SUCCESS(f"  Created: {title} (Section {section.name})"))

                        random.shuffle(students)
                        for i, student in enumerate(students):
                            if i == len(students) - 1:
                                continue

                            status = 'submitted'
                            submitted_at = assignment.due_date - timedelta(hours=random.randint(1, 48))
                            if i >= len(students) - 3:
                                status = 'late'
                                submitted_at = assignment.due_date + timedelta(hours=random.randint(1, 48))

                            sub, sub_created = AssignmentSubmission.objects.get_or_create(
                                assignment=assignment,
                                student=student,
                                defaults={
                                    'submission_text': f"Submission from {student.student_id} for {title}",
                                    'status': status,
                                    'submitted_at': submitted_at
                                }
                            )

                            if sub_created:
                                submissions_created += 1

                                if i < 3:
                                    sub.marks = decimal.Decimal(random.randint(60, 100))
                                    sub.feedback = random.choice(["Well done!", "Good work!", "Needs improvement"])
                                    sub.status = 'evaluated'
                                    sub.evaluated_at = timezone.now()
                                    sub.evaluated_by = faculty
                                    sub.save()

        self.stdout.write(self.style.SUCCESS(f"Done. Created {assignments_created} assignments, {submissions_created} submissions."))
