import random
from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from accounts.models import CustomUser, Role
from academic.models import Department, Program, CourseYear, Section, AcademicYear, CourseSubject
from student.models import Student, ParentInfo, StudentAcademicRecord, StudentSubjectRegistration, Document

class Command(BaseCommand):
    help = 'Seed 10 sample students for PUC Science Year 1'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding sample students...")

        # 1. Get required academic data
        try:
            dept = Department.objects.get(code='SCI')
            prog = Program.objects.get(code='PCMB')
            academic_year = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
            year1 = CourseYear.objects.get(program=prog, year_number=1, academic_year=academic_year)
            student_role = Role.objects.get(name='student')
            super_admin = CustomUser.objects.filter(role__name='super_admin').first()
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error fetching base data: {e}"))
            return

        # 2. Get sections A, B, C for Year 1
        sections = list(Section.objects.filter(course_year=year1))
        if not sections:
            self.stdout.write(self.style.WARNING("No sections found for Year 1. Creating sections A, B, C..."))
            sections = [
                Section.objects.get_or_create(course_year=year1, name='A')[0],
                Section.objects.get_or_create(course_year=year1, name='B')[0],
                Section.objects.get_or_create(course_year=year1, name='C')[0]
            ]

        # 3. Create 10 Students
        for i in range(1, 11):
            email = f"student{i}@example.com"
            username = f"student{i}"
            
            if Student.objects.filter(student_id=f"STU2025{i:03d}").exists():
                self.stdout.write(f"Student {i} already exists, skipping.")
                continue

            # Create User
            user = CustomUser.objects.create(
                email=email,
                username=username,
                first_name=f"First{i}",
                last_name=f"Last{i}",
                role=student_role,
                password=make_password('password123'),
                is_active=True,
                is_verified=True
            )

            # Create Parent Info
            parent = ParentInfo.objects.create(
                father_name=f"Father{i}",
                mother_name=f"Mother{i}",
                father_phone=f"987654321{i}",
                father_email=f"father{i}@example.com",
                address=f"Address for student {i}"
            )

            # Create Student Profile
            student = Student.objects.create(
                user=user,
                student_id=f"STU2025{i:03d}",
                roll_number=f"SCI2025{i:03d}",
                department=dept,
                program=prog,
                current_year=year1,
                current_section=random.choice(sections),
                admission_date=timezone.now().date(),
                admission_type='regular',
                date_of_birth=timezone.now().date() - timezone.timedelta(days=18*365),
                gender=random.choice(['male', 'female']),
                parent_info=parent,
                status='active',
                academic_year=academic_year,
                created_by=super_admin
            )

            # Create Academic Record
            StudentAcademicRecord.objects.create(
                student=student,
                course_year=year1,
                section=student.current_section,
                academic_year=academic_year,
                result_status='in_progress'
            )

            # Create Subject Registrations
            course_subjects = CourseSubject.objects.filter(course_year=year1)
            registrations = [
                StudentSubjectRegistration(
                    student=student,
                    course_subject=cs,
                    status='registered'
                ) for cs in course_subjects
            ]
            StudentSubjectRegistration.objects.bulk_create(registrations)

            # Upload dummy document for 2 students
            if i <= 2:
                Document.objects.create(
                    doc_for='student',
                    student=student,
                    document_type='sslc_marksheet',
                    file_name=f"marksheet_student_{i}.pdf",
                    file_size=150,
                    is_verified=False
                )

            self.stdout.write(self.style.SUCCESS(f"Successfully seeded student {student.student_id}"))

        self.stdout.write(self.style.SUCCESS("All students seeded successfully."))
