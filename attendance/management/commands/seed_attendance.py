import random
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import CustomUser, Role
from academic.models import CourseSubject, Section, AcademicYear, FacultySubjectAllocation
from student.models import Student
from timetable.models import TimeSlot
from attendance.models import Attendance, AttendanceRecord

class Command(BaseCommand):
    help = 'Seed 15 sample attendance sessions for PUC Year I Section A'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding attendance data...")

        try:
            secA = Section.objects.get(course_year__program__code='PCMB', course_year__year_number=1, name='A')
            course_subjects = list(CourseSubject.objects.filter(course_year=secA.course_year))
            academic_year = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
            students = list(Student.objects.filter(current_section=secA))
            slots = list(TimeSlot.objects.filter(break_type='none'))
            hod = CustomUser.objects.filter(role__name='hod', headed_department__code='SCI').first()
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Prerequisite data missing: {e}"))
            return

        if not students:
            self.stdout.write(self.style.ERROR("No students found in Section A. Run seed_students first."))
            return

        today = timezone.now().date()
        statuses = ['present', 'absent', 'leave', 'late']
        weights = [0.70, 0.15, 0.10, 0.05]

        for i in range(15):
            date = today - timedelta(days=random.randint(1, 21))
            subject = random.choice(course_subjects)
            slot = random.choice(slots)

            try:
                alloc = FacultySubjectAllocation.objects.get(course_subject=subject, section=secA, academic_year=academic_year)
                faculty = alloc.faculty
            except FacultySubjectAllocation.DoesNotExist:
                faculty = CustomUser.objects.filter(role__name='faculty').first()
                if not faculty:
                     self.stdout.write(self.style.ERROR("No faculty found. Run seed_timetable first."))
                     return

            if Attendance.objects.filter(faculty=faculty, course_subject=subject, section=secA, date=date, time_slot=slot).exists():
                continue

            session_status = 'submitted' if i < 10 else 'approved'

            attendance = Attendance.objects.create(
                faculty=faculty,
                course_subject=subject,
                section=secA,
                date=date,
                time_slot=slot,
                academic_year=academic_year,
                status=session_status,
                submitted_at=timezone.now() if session_status in ['submitted', 'approved'] else None,
                approved_by=hod if session_status == 'approved' else None,
                approved_at=timezone.now() if session_status == 'approved' else None
            )

            records = []
            for student in students:
                status = random.choices(statuses, weights=weights)[0]
                records.append(
                    AttendanceRecord(
                        attendance=attendance,
                        student=student,
                        status=status,
                        remarks=f"Sample remark for {student.student_id}" if status != 'present' else ""
                    )
                )
            AttendanceRecord.objects.bulk_create(records)

            self.stdout.write(self.style.SUCCESS(f"Successfully seeded session for {subject.subject.name} on {date}"))

        self.stdout.write(self.style.SUCCESS("All attendance data seeded successfully."))
