"""
Debug script to test enquiry conversion with detailed error logging
"""
import os
import django
import traceback

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from enquiry.models import Enquiry
from admissions.models import AdmissionCycle, AdmissionApplication
from academic.models import Program, AcademicYear
from accounts.models import CustomUser
from institution.models import Institution, get_current_institution

def debug_conversion():
    print("=== Debug Enquiry Conversion ===\n")
    
    # Check institution setup
    try:
        institution = get_current_institution()
        print(f"Current institution: {institution.name if institution else 'None'}")
        if not institution:
            institution = Institution.objects.first()
            print(f"Fallback institution: {institution.name if institution else 'None'}")
    except Exception as e:
        print(f"Error getting institution: {e}")
        traceback.print_exc()
    
    # Check admission cycles
    cycles = AdmissionCycle.objects.all()
    print(f"\nAdmission cycles: {cycles.count()}")
    for cycle in cycles:
        print(f"  - {cycle.name} (ID: {cycle.id}, Program: {cycle.program.short_name})")
    
    # Check programs
    programs = Program.objects.all()
    print(f"\nPrograms: {programs.count()}")
    for program in programs:
        print(f"  - {program.name} ({program.short_name}) - ID: {program.id}")
    
    # Check academic years
    academic_years = AcademicYear.objects.all()
    print(f"\nAcademic years: {academic_years.count()}")
    for year in academic_years:
        print(f"  - {year.year} - ID: {year.id}")
    
    # Check enquiries
    enquiries = Enquiry.objects.all()
    print(f"\nEnquiries: {enquiries.count()}")
    for enquiry in enquiries:
        print(f"  - {enquiry.enquiry_no}: {enquiry.student_name}")
        print(f"    Email: {enquiry.email_id or 'EMPTY'}")
        print(f"    Status: {enquiry.status}")
        
        # Try to convert this enquiry
        if enquiry.status != 'converted':
            print(f"\n  === Attempting to convert enquiry {enquiry.id} ===")
            try:
                # Find a valid admission cycle and program
                if cycles.exists() and programs.exists():
                    cycle = cycles.first()
                    program = programs.first()
                    
                    print(f"  Using cycle: {cycle.name} (ID: {cycle.id})")
                    print(f"  Using program: {program.name} (ID: {program.id})")
                    
                    # Test the serializer validation
                    from enquiry.serializers import ConvertEnquiryToApplicationSerializer
                    test_data = {
                        'admission_cycle': cycle.id,
                        'program_preference_1': program.id,
                        'date_of_birth': '2005-01-01',
                        'gender': 'male',
                        'category': 'general',
                        'previous_board': 'state',
                        'previous_qualification': '10th'
                    }
                    
                    print(f"  Test data: {test_data}")
                    serializer = ConvertEnquiryToApplicationSerializer(data=test_data)
                    if serializer.is_valid():
                        print(f"  Serializer validation: PASSED")
                    else:
                        print(f"  Serializer validation: FAILED")
                        print(f"  Errors: {serializer.errors}")
                else:
                    print(f"  Cannot test - no admission cycles or programs available")
                    
            except Exception as e:
                print(f"  Error during conversion test: {e}")
                traceback.print_exc()

if __name__ == '__main__':
    debug_conversion()