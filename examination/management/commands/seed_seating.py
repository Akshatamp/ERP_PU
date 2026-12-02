from django.core.management.base import BaseCommand
from accounts.models import CustomUser
from academic.models import AcademicYear, Department, Program, Section
from examination.models import ExamSchedule, ExamType, SeatingArrangement
from timetable.models import Classroom
from student.models import Student
import random


class Command(BaseCommand):
    help = 'Seed test seating arrangements data'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding test seating arrangements...")

        # Get required data
        ay = AcademicYear.objects.filter(is_current=True).first()
        if not ay:
            ay = AcademicYear.objects.first()

        if not ay:
            self.stdout.write(self.style.ERROR('No academic year found. Please create one first.'))
            return

        # Get classrooms
        classrooms = list(Classroom.objects.all())
        if not classrooms:
            self.stdout.write(self.style.WARNING('No classrooms found. Please create classrooms first.'))
            return

        # Get departments and programs
        departments = list(Department.objects.all())
        if not departments:
            self.stdout.write(self.style.WARNING('No departments found. Please create departments first.'))
            return

        programs = list(Program.objects.filter(is_active=True))
        if not programs:
            self.stdout.write(self.style.WARNING('No programs found. Please create programs first.'))
            return

        # Get exam schedules
        exam_schedules = list(ExamSchedule.objects.filter(
            academic_year=ay
        ).select_related('course_subject__subject', 'section', 'classroom'))

        if not exam_schedules:
            self.stdout.write(self.style.WARNING('No exam schedules found. Creating sample exam schedules...'))

            # Create some sample exam schedules
            from academic.models import AcademicYear, CourseSubject, CourseYear, SubjectMaster

            # Get or create required data
            dept = departments[0]
            prog = programs[0]

            # Get or create course year
            course_year, _ = CourseYear.objects.get_or_create(
                program=prog,
                year_number=1,
                academic_year=AcademicYear.objects.filter(is_current=True).first()
                    or AcademicYear.objects.first(),
                defaults={'name': 'Year I'}
            )

            # Get or create subject
            subject, _ = SubjectMaster.objects.get_or_create(
                code='CHE101',
                defaults={
                    'name': 'Chemistry I',
                    'subject_type': 'theory',
                }
            )

            # Get or create course subject
            course_subject, _ = CourseSubject.objects.get_or_create(
                course_year=course_year,
                subject=subject,
            )

            # Get or create section
            section, _ = Section.objects.get_or_create(
                course_year=course_year,
                name='A',
                defaults={'capacity': 60}
            )

            # Get exam type
            exam_type = ExamType.objects.first()
            if not exam_type:
                exam_type = ExamType.objects.create(
                    name='Internal Assessment 1',
                    code='IA1',
                )

            # Get classroom
            classroom = classrooms[0]

            # Create exam schedule
            from datetime import datetime, timedelta
            exam_date = datetime.now().date() + timedelta(days=30)

            exam_schedule = ExamSchedule.objects.create(
                academic_year=ay,
                exam_type=exam_type,
                course_year=course_year,
                course_subject=course_subject,
                section=section,
                exam_date=exam_date,
                start_time='10:00',
                end_time='12:00',
                max_marks=50,
                pass_marks=25,
                exam_duration_minutes=120,
                classroom=classroom,
                status='published',
                created_by=CustomUser.objects.filter(role__name='super_admin').first()
            )

            exam_schedules = [exam_schedule]
            self.stdout.write(f"Created sample exam schedule: {exam_schedule.course_subject.subject.name}")

        created_count = 0

        # Create seating arrangements for each exam schedule
        for schedule in exam_schedules:
            if not schedule.section:
                self.stdout.write(f"  Skipping {schedule.course_subject.subject.name if schedule.course_subject else 'Subject'} - No section assigned")
                continue

            # Get students in this section
            students = list(Student.objects.filter(
                current_section=schedule.section,
                status='active'
            ))

            if not students:
                self.stdout.write(f"  No active students found in section {schedule.section.name}")
                continue

            # Assign classroom (use schedule's classroom or pick random)
            classroom = schedule.classroom if schedule.classroom else random.choice(classrooms)

            # Check if seating arrangements already exist
            existing_count = SeatingArrangement.objects.filter(
                exam_schedule=schedule
            ).count()

            if existing_count > 0:
                self.stdout.write(f"  Seating arrangements already exist for {schedule.course_subject.subject.name if schedule.course_subject else 'Subject'} ({existing_count} students)")
                continue

            # Create seating arrangements for each student
            seat_numbers = list(range(1, classroom.capacity + 1))
            random.shuffle(seat_numbers)

            for student in students:
                if seat_numbers:
                    seat_num = seat_numbers.pop()

                    # Check if already exists
                    if SeatingArrangement.objects.filter(
                        exam_schedule=schedule,
                        student=student
                    ).exists():
                        continue

                    SeatingArrangement.objects.create(
                        exam_schedule=schedule,
                        student=student,
                        classroom=classroom,
                        seat_number=str(seat_num)
                    )
                    created_count += 1

            self.stdout.write(f"  Created seating arrangements for {len(students)} students in {classroom.room_number} for {schedule.course_subject.subject.name if schedule.course_subject else 'Subject'}")

        if created_count == 0:
            self.stdout.write(self.style.WARNING('No new seating arrangements created (they may already exist).'))
        else:
            self.stdout.write(self.style.SUCCESS(f'Created {created_count} seating arrangements!'))
