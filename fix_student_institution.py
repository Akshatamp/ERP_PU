import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from student.models import Student
from institution.models import Institution, set_current_institution, set_allow_all
from admissions.models import AdmissionApplication

# Set allow all to bypass institution filtering
set_allow_all(True)

# Get the first institution (Impulse PU Science College)
institution = Institution.objects.first()
print(f"Using institution: {institution.name} (ID: {institution.id})")

# Get all students without institution (using raw query to bypass manager)
from django.db import connection
with connection.cursor() as cursor:
    cursor.execute("SELECT COUNT(*) FROM student_student")
    total_raw = cursor.fetchone()[0]
    print(f"Total students in database (raw): {total_raw}")

# Get all students without institution
students_without_inst = Student.objects.filter(institution__isnull=True)
print(f"Found {students_without_inst.count()} students without institution")

# Update them
count = students_without_inst.update(institution=institution)
print(f"Updated {count} students with institution")

# Also update students in wrong institution (Mahesh PUC -> Impulse PUC)
wrong_institution = Institution.objects.filter(short_name='Mahesh PUC').first()
if wrong_institution:
    students_wrong_inst = Student.objects.filter(institution=wrong_institution)
    print(f"Found {students_wrong_inst.count()} students in wrong institution ({wrong_institution.name})")
    count_wrong = students_wrong_inst.update(institution=institution)
    print(f"Updated {count_wrong} students to correct institution")

# Verify
total_students = Student.objects.count()
print(f"Total students in database: {total_students}")

# List all students with details
print("\nAll students:")
for student in Student.objects.all():
    print(f"  {student.student_id} - {student.user.get_full_name()} - Institution: {student.institution.short_name if student.institution else 'None'} - Status: {student.status} - Active: {student.is_active}")

# Check admission applications
print("\n\nAdmission Applications:")
enrolled_apps = AdmissionApplication.objects.filter(status='enrolled')
print(f"Total enrolled applications: {enrolled_apps.count()}")
for app in enrolled_apps:
    has_student = app.student is not None
    print(f"  {app.application_number} - {app.get_full_name()} - Email: {app.email} - Has student: {has_student} - Student ID: {app.student.student_id if app.student else 'None'}")

# Link students to applications based on email
print("\n\nLinking students to applications...")
linked_count = 0
for app in enrolled_apps:
    if not app.student:
        # Find student by email
        student = Student.objects.filter(user__email=app.email).first()
        if student:
            app.student = student
            app.save()
            linked_count += 1
            print(f"  Linked {app.application_number} to student {student.student_id}")
        else:
            print(f"  WARNING: No student found for application {app.application_number} with email {app.email}")

print(f"\nTotal applications linked: {linked_count}")
