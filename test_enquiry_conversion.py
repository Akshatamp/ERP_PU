"""
Test script to verify enquiry to student conversion process
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from enquiry.models import Enquiry
from student.models import Student
from admissions.models import AdmissionApplication, AdmissionCycle
from academic.models import Program, AcademicYear
from accounts.models import CustomUser
from institution.models import Institution

def check_conversion():
    print("=== Enquiry to Student Conversion Test ===\n")
    
    # Check if there are any enquiries
    enquiries = Enquiry.objects.all()
    print(f"Total enquiries: {enquiries.count()}")
    
    converted_enquiries = enquiries.filter(status='converted')
    print(f"Converted enquiries: {converted_enquiries.count()}")
    
    # Check if there are any students
    students = Student.objects.all()
    print(f"Total students: {students.count()}")
    
    # Check admission applications
    applications = AdmissionApplication.objects.all()
    print(f"Total admission applications: {applications.count()}")
    
    enrolled_applications = applications.filter(status='enrolled')
    print(f"Enrolled applications: {enrolled_applications.count()}")
    
    # Check for students linked to applications
    students_with_apps = students.filter(admission_applications__isnull=False)
    print(f"Students with admission applications: {students_with_apps.count()}")
    
    # Check recent conversions
    print("\n=== Recent Converted Enquiries ===")
    for enquiry in converted_enquiries.order_by('-created_at')[:5]:
        print(f"Enquiry: {enquiry.enquiry_no} - {enquiry.student_name}")
        print(f"  Status: {enquiry.status}")
        print(f"  Email: {enquiry.email_id}")
        
        # Check if there's a corresponding application
        app = AdmissionApplication.objects.filter(
            email=enquiry.email_id,
            previous_school=enquiry.school_name,
            previous_percentage=enquiry.percentage
        ).first()
        
        if app:
            print(f"  Found application: {app.application_number}")
            print(f"  Application status: {app.status}")
            
            if app.student:
                print(f"  Linked student: {app.student.student_id}")
                print(f"  Student status: {app.student.status}")
                print(f"  Student is_active: {app.student.is_active}")
            else:
                print(f"  No student linked to application")
        else:
            print(f"  No application found")
        print()
    
    # Check for orphaned students (students without applications)
    print("\n=== Students without Applications ===")
    students_without_apps = students.filter(admission_applications__isnull=True)
    print(f"Count: {students_without_apps.count()}")
    for student in students_without_apps[:5]:
        print(f"Student: {student.student_id} - {student.user.full_name if student.user else 'N/A'}")
        print(f"  Status: {student.status}, is_active: {student.is_active}")
        print(f"  Created: {student.created_at}")
        print()

if __name__ == '__main__':
    check_conversion()