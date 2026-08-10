from admissions.models import AdmissionCycle
from student.models import Student

cycle = AdmissionCycle.objects.first()
print(f'Total seats: {cycle.total_seats}')
print(f'Enrolled applications: {cycle.applications.filter(status="enrolled").count()}')
print(f'Students in program/year: {Student.objects.filter(program=cycle.program, academic_year=cycle.academic_year, status="enrolled").count()}')
print(f'Available seats: {cycle.available_seats}')

# Check which students have enrolled applications
student_ids_with_apps = cycle.applications.filter(status='enrolled').values_list('student__id', flat=True)
print(f'Students with enrolled applications: {len(student_ids_with_apps)}')

# List all students in program/year
students = Student.objects.filter(program=cycle.program, academic_year=cycle.academic_year, status='enrolled')
print(f'\nAll students in program/year:')
for s in students:
    has_app = s.id in student_ids_with_apps
    print(f'  {s.student_id} - {s.user.get_full_name()} - Has app: {has_app}')
