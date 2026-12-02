import random
from datetime import datetime, timedelta, time
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.timezone import make_aware
from django.contrib.auth.hashers import make_password
from accounts.models import CustomUser, Role
from academic.models import (
    Department, Program, CourseYear, Section, AcademicYear,
    CourseSubject, FacultySubjectAllocation
)
from timetable.models import Classroom, TimeSlot, TimetableEntry
from student.models import Student
from attendance.models import Attendance
from assignment.models import Assignment, AssignmentSubmission
from examination.models import ExamType, ExamSchedule, MarksEntry
from hr.models import Employee, Designation, LeaveType, LeaveBalance
from notification.models import Notification


class Command(BaseCommand):
    help = 'Seed faculty dashboard test data for faculty.sci@collegeerp.com'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding faculty dashboard test data...")

        today = timezone.now().date()
        today_day = today.strftime('%A').lower()

        try:
            dept = Department.objects.get(code='SCI')
            prog = Program.objects.get(code='PCMB')
            academic_year = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
            year1 = CourseYear.objects.get(program=prog, year_number=1, academic_year=academic_year)
            sec_a = Section.objects.get(course_year=year1, name='A')
            faculty_role = Role.objects.get(name='faculty')
            super_admin = CustomUser.objects.filter(role__name='super_admin').first()
            classrooms = list(Classroom.objects.all())
            slots = list(TimeSlot.objects.filter(break_type='none'))
            students = list(Student.objects.filter(current_section=sec_a))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Prerequisite data missing: {e}"))
            self.stdout.write(self.style.ERROR("Run seed scripts: roles, academic, students, timetable first"))
            return

        faculty, created = CustomUser.objects.get_or_create(
            email='faculty.sci@collegeerp.com',
            defaults={
                'username': 'faculty_sci',
                'first_name': 'Prof. Anita',
                'last_name': 'Sharma',
                'role': faculty_role,
                'password': make_password('Faculty@123'),
                'is_active': True,
                'is_verified': True,
                'is_staff': True
            }
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"Created faculty user: {faculty.email}"))
        else:
            self.stdout.write(self.style.WARNING(f"Found existing faculty user: {faculty.email}"))

        emp, emp_created = Employee.objects.get_or_create(
            user=faculty,
            defaults={
                'employee_id': 'EMP002',
                'department': dept,
                'designation': Designation.objects.filter(code='ASST_PROF').first(),
                'date_of_joining': timezone.now().date() - timedelta(days=365),
                'status': 'active',
                'created_by': super_admin
            }
        )
        if emp_created:
            self.stdout.write(self.style.SUCCESS(f"Created employee profile for {faculty.email}"))

        for lt in LeaveType.objects.all():
            LeaveBalance.objects.get_or_create(
                employee=emp,
                leave_type=lt,
                academic_year=academic_year,
                defaults={'total_days': lt.total_days, 'used_days': 0}
            )

        course_subjects = list(CourseSubject.objects.filter(course_year=year1))
        allocations_made = 0
        for cs in course_subjects[:4]:
            alloc, created = FacultySubjectAllocation.objects.get_or_create(
                course_subject=cs,
                faculty=faculty,
                section=sec_a,
                academic_year=academic_year,
                defaults={'allocated_by': super_admin}
            )
            if created:
                allocations_made += 1

        self.stdout.write(self.style.SUCCESS(f"Created {allocations_made} subject allocations for faculty"))

        existing_today = TimetableEntry.objects.filter(
            faculty=faculty, day=today_day, academic_year=academic_year
        ).count()

        if existing_today == 0:
            days_list = [today_day]
            for day in days_list:
                for i, cs in enumerate(course_subjects[:4]):
                    if i >= len(slots):
                        break
                    if TimetableEntry.objects.filter(day=day, time_slot=slots[i], section=sec_a, course_year=year1, faculty=faculty).exists():
                        continue
                    TimetableEntry.objects.create(
                        course_year=year1,
                        section=sec_a,
                        faculty=faculty,
                        course_subject=cs,
                        classroom=random.choice(classrooms),
                        day=day,
                        time_slot=slots[i],
                        academic_year=academic_year,
                        is_published=True,
                        created_by=super_admin
                    )
            self.stdout.write(self.style.SUCCESS(f"Created timetable entries for {today_day}"))
        else:
            self.stdout.write(self.style.WARNING(f"Found {existing_today} existing timetable entries for {today_day}"))

        pending_attendance_count = 0
        today_entries = TimetableEntry.objects.filter(
            faculty=faculty, day=today_day, academic_year=academic_year
        )
        for entry in today_entries:
            has_attendance = Attendance.objects.filter(
                faculty=faculty, course_subject=entry.course_subject,
                section=entry.section, date=today, time_slot=entry.time_slot
            ).exists()
            if not has_attendance:
                pending_attendance_count += 1

        self.stdout.write(self.style.SUCCESS(f"Pending attendance sessions today: {pending_attendance_count}"))

        ia2, _ = ExamType.objects.get_or_create(
            code='IA2',
            defaults={
                'name': 'Internal Assessment 2',
            }
        )

        pending_exam_count = 0
        for i, cs in enumerate(course_subjects[:2]):
            exam_date = today + timedelta(days=7 + i)
            schedule, created = ExamSchedule.objects.get_or_create(
                exam_type=ia2,
                course_year=year1,
                course_subject=cs,
                section=sec_a,
                academic_year=academic_year,
                defaults={
                    'exam_date': exam_date,
                    'start_time': time(10, 0),
                    'end_time': time(11, 0),
                    'max_marks': 30,
                    'pass_marks': 12,
                    'exam_duration_minutes': 60,
                    'classroom': random.choice(classrooms),
                    'status': 'scheduled',
                    'created_by': super_admin
                }
            )
            if created:
                pending_exam_count += 1
                self.stdout.write(self.style.SUCCESS(
                    f"Created pending exam: {cs.subject.name} on {exam_date}"
                ))

        self.stdout.write(self.style.SUCCESS(f"Created {pending_exam_count} pending exam schedules"))

        with_pending = 0
        for i, cs in enumerate(course_subjects[:2]):
            due_date = make_aware(datetime.combine(today - timedelta(days=1), time(23, 59)))
            assignment, created = Assignment.objects.get_or_create(
                title=f"{cs.subject.name} - Homework {i+1}",
                course_subject=cs,
                section=sec_a,
                defaults={
                    'description': f"Pending evaluation assignment for {cs.subject.name}",
                    'faculty': faculty,
                    'academic_year': academic_year,
                    'assignment_type': 'homework',
                    'max_marks': 100,
                    'due_date': due_date,
                    'is_published': True,
                    'status': 'published'
                }
            )
            if created:
                for student in students:
                    sub_time = due_date - timedelta(hours=random.randint(1, 24))
                    AssignmentSubmission.objects.get_or_create(
                        assignment=assignment,
                        student=student,
                        defaults={
                            'submission_text': f"Submission from {student.student_id}",
                            'status': 'submitted',
                            'submitted_at': sub_time
                        }
                    )
                with_pending += 1
                self.stdout.write(self.style.SUCCESS(
                    f"Created assignment with pending submissions: {assignment.title}"
                ))

        self.stdout.write(self.style.SUCCESS(f"Created {with_pending} assignments with pending submissions"))

        if not Notification.objects.filter(title='Faculty Meeting on NAAC Accreditation').exists():
            Notification.objects.create(
                title='Faculty Meeting on NAAC Accreditation',
                message='All faculty members are requested to attend the NAAC prep meeting today at 4 PM.',
                notification_type='general',
                priority='medium',
                sent_by=super_admin,
                is_global=False,
                target_roles=['faculty'],
                sent_at=timezone.now()
            )

        if not Notification.objects.filter(title='Assignment Evaluation Pending').exists():
            Notification.objects.create(
                title='Assignment Evaluation Pending',
                message='You have pending assignments to evaluate for your subjects.',
                notification_type='general',
                priority='high',
                sent_by=super_admin,
                is_global=False,
                target_roles=['faculty'],
                sent_at=timezone.now()
            )
            self.stdout.write(self.style.SUCCESS("Created faculty notifications"))

        self.stdout.write(self.style.SUCCESS("=" * 60))
        self.stdout.write(self.style.SUCCESS("Faculty dashboard seed complete!"))
        self.stdout.write(self.style.SUCCESS(f"Login with: faculty.sci@collegeerp.com / Faculty@123"))
        self.stdout.write(self.style.SUCCESS("=" * 60))
