"""Link a Student profile to the user's own account (ak@gmail.com, id 31).

The account is a student-role login with no student_profile, so every
page that resolves the student via request.user.student_profile 400s
("No student profile is linked to this account"): fees, attendance,
assignments, leaves, my-subjects. Clone the academic setup from the
sibling account's profile (user 'ak' -> Student pk 43) so the sections,
year and subject registrations match what the user set up.
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.db import transaction

from accounts.models import CustomUser
from student.models import Student, StudentSubjectRegistration

target = CustomUser.objects.get(username="ak@gmail.com")
source = CustomUser.objects.get(username="ak").student_profile

try:
    existing = target.student_profile
    print("already linked:", existing.pk)
except Exception:
    existing = None

if existing is None:
    with transaction.atomic():
        new_id = "PCM270002"
        assert not Student.objects.filter(
            institution=source.institution, student_id=new_id
        ).exists(), f"{new_id} already taken"
        prof = Student.objects.create(
            user=target,
            student_id=new_id,
            department=source.department,
            program=source.program,
            current_year=source.current_year,
            current_section=source.current_section,
            academic_year=source.academic_year,
            institution=source.institution,
            admission_type=source.admission_type,
            date_of_birth=source.date_of_birth,
            gender=source.gender,
            status="active",
            is_active=True,
        )
        regs = [
            StudentSubjectRegistration(
                student=prof,
                course_subject=r.course_subject,
                academic_year=r.academic_year,
                institution=source.institution,
            )
            for r in StudentSubjectRegistration.objects.filter(student=source)
        ]
        StudentSubjectRegistration.objects.bulk_create(regs)
        print(f"created Student pk={prof.pk} reg={prof.student_id}")
        print(f"section={prof.current_section_id} year={prof.current_year_id} "
              f"ay={prof.academic_year_id} inst={prof.institution_id}")
        print(f"registrations copied: {len(regs)}")
