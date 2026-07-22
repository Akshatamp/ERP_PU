import random
from datetime import timedelta, time
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import CustomUser, Role
from academic.models import CourseSubject, Section, AcademicYear, CourseYear
from student.models import Student
from timetable.models import Classroom
from examination.models import ExamType, ExamSchedule, HallTicket, MarksEntry

class Command(BaseCommand):
    help = 'Seed exam types, schedules, hall tickets, and marks for PUC Science Year 1 Section A'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding examination data...")

        # 1. Create Exam Types
        ia1, _ = ExamType.objects.get_or_create(code='IA1', defaults={'name': 'Internal Assessment 1', 'max_marks': 30, 'pass_marks': 12, 'exam_duration_minutes': 60})
        ia2, _ = ExamType.objects.get_or_create(code='IA2', defaults={'name': 'Internal Assessment 2', 'max_marks': 30, 'pass_marks': 12, 'exam_duration_minutes': 60})
        midsem, _ = ExamType.objects.get_or_create(code='MIDSEM', defaults={'name': 'Mid Semester Examination', 'max_marks': 50, 'pass_marks': 20, 'exam_duration_minutes': 120})
        endsem, _ = ExamType.objects.get_or_create(code='ENDSEM', defaults={'name': 'End Semester Examination', 'max_marks': 100, 'pass_marks': 40, 'exam_duration_minutes': 180})

        # 2. Get required data
        try:
            secA = Section.objects.get(course_year__program__code='PCMB', course_year__year_number=1, name='A')
            year1 = secA.course_year
            subjects = list(CourseSubject.objects.filter(course_year=year1)[:2]) # Take 2 subjects
            academic_year = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
            students = list(Student.objects.filter(current_section=secA))
            classrooms = list(Classroom.objects.all())
            super_admin = CustomUser.objects.filter(role__name='super_admin').first()
            hod = CustomUser.objects.filter(role__name='hod', headed_department__code='SCI').first()
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Prerequisite data missing: {e}"))
            return

        if not students:
            self.stdout.write(self.style.ERROR("No students found. Run seed_students first."))
            return

        # 3. Create Exam Schedules for IA1 (Past)
        past_date = timezone.now().date() - timedelta(days=30)
        schedules = []
        for i, subject in enumerate(subjects):
            schedule, created = ExamSchedule.objects.get_or_create(
                exam_type=ia1,
                course_year=year1,
                course_subject=subject,
                section=secA,
                academic_year=academic_year,
                defaults={
                    'exam_date': past_date + timedelta(days=i),
                    'start_time': time(10, 0),
                    'end_time': time(11, 0),
                    'classroom': random.choice(classrooms),
                    'status': 'completed',
                    'created_by': super_admin
                }
            )
            schedules.append(schedule)
            self.stdout.write(self.style.SUCCESS(f"Created/found schedule for {subject.subject.name}"))

        # 4. Generate Hall Tickets
        for schedule in schedules:
            for student in students:
                ht_number = f"HT-{academic_year.start_date.year}-{student.id:06d}-{schedule.id}"
                HallTicket.objects.get_or_create(
                    student=student,
                    exam_schedule=schedule,
                    defaults={
                        'hall_ticket_number': ht_number,
                        'seat_number': f"S-{random.randint(1, 60)}",
                        'classroom': schedule.classroom
                    }
                )
        self.stdout.write(self.style.SUCCESS("Hall tickets generated."))

        # 5. Create MarksEntry (Entered -> Verified -> Approved)
        for schedule in schedules:
            for student in students:
                marks_val = random.randint(15, 30) # Pass marks is 12
                entry, created = MarksEntry.objects.get_or_create(
                    exam_schedule=schedule,
                    student=student,
                    defaults={
                        'marks_obtained': marks_val,
                        'is_absent': False,
                        'status': 'entered',
                        'entered_by': super_admin
                    }
                )
                
                # Move to Approved
                entry.status = 'approved'
                entry.verified_by = hod
                entry.verified_at = timezone.now()
                entry.approved_by = super_admin
                entry.approved_at = timezone.now()
                entry.save()
        
        self.stdout.write(self.style.SUCCESS("Marks entered and approved for all students."))
        self.stdout.write(self.style.SUCCESS("All examination data seeded successfully."))
