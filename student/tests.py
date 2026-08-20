from django.test import TestCase
from datetime import time
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject, FacultySubjectAllocation
)
from student.models import Student, StudentSubjectRegistration
from timetable.models import Classroom, TimeSlot, TimetableEntry
from enrollment.models import ElectiveSelection


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class MySubjectsTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.faculty = CustomUser.objects.create(
            username='fac', email='fac@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro', last_name='F'
        )
        self.student_user = CustomUser.objects.create(
            username='stud', email='stud@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Dent'
        )
        self.no_timetable_user = CustomUser.objects.create(
            username='stud2', email='stud2@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Two'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.department.hod = self.super_admin
        self.department.save()
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year,
            is_current=True
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        physics_master = SubjectMaster.objects.create(code='PHY', name='Physics')
        math_master = SubjectMaster.objects.create(code='MATH', name='Mathematics')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        hindi_master = SubjectMaster.objects.create(code='HIN', name='Hindi')

        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.physics = CourseSubject.objects.create(
            course_year=self.course_year, subject=physics_master, is_elective=False
        )
        self.math = CourseSubject.objects.create(
            course_year=self.course_year, subject=math_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )
        self.hindi = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )

        self.student = Student.objects.create(
            user=self.student_user, student_id='TC1001', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )
        self.no_timetable_student = Student.objects.create(
            user=self.no_timetable_user, student_id='TC1002', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-02', gender='male', institution=self.institution
        )

        for cs in [self.english, self.physics, self.math]:
            StudentSubjectRegistration.objects.create(
                student=self.student, course_subject=cs, institution=self.institution
            )

        self.classroom = Classroom.objects.create(room_number='A1', institution=self.institution)
        self.slot1 = TimeSlot.objects.create(
            slot_number=1, start_time=time(9, 0), end_time=time(9, 50), institution=self.institution
        )
        self.slot2 = TimeSlot.objects.create(
            slot_number=2, start_time=time(9, 50), end_time=time(10, 40), institution=self.institution
        )
        self.slot3 = TimeSlot.objects.create(
            slot_number=3, start_time=time(10, 40), end_time=time(11, 30), institution=self.institution
        )

        for cs in [self.english, self.physics, self.math, self.kannada, self.hindi]:
            FacultySubjectAllocation.objects.create(
                course_subject=cs, faculty=self.faculty, section=self.section,
                academic_year=self.academic_year, allocated_by=self.super_admin,
                institution=self.institution
            )

        self._entry(self.english, self.slot1)
        self._entry(self.math, self.slot2)

    def _entry(self, cs, slot, day='monday'):
        return TimetableEntry.objects.create(
            course_year=self.course_year,
            section=self.section,
            faculty=self.faculty,
            course_subject=cs,
            classroom=self.classroom,
            day=day,
            time_slot=slot,
            academic_year=self.academic_year,
            is_published=True,
            created_by=self.super_admin,
            institution=self.institution
        )

    def test_my_subjects_returns_section_timetable_and_approved_elective(self):
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)
        codes = {s['subject_code'] for s in response.data}
        self.assertIn('ENG', codes)
        self.assertIn('MATH', codes)
        self.assertIn('KAN', codes)
        self.assertNotIn('PHY', codes)
        self.assertNotIn('HIN', codes)

    def test_my_subjects_excludes_unapproved_elective(self):
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=False,
            institution=self.institution
        )
        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)
        codes = {s['subject_code'] for s in response.data}
        self.assertNotIn('KAN', codes)
        self.assertIn('ENG', codes)

    def test_my_subjects_empty_when_section_has_no_published_timetable(self):
        ElectiveSelection.objects.create(
            student=self.no_timetable_student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        TimetableEntry.objects.all().delete()
        client = auth_client(self.no_timetable_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)
        # Approved elective still appears even without a published timetable
        codes = {s['subject_code'] for s in response.data}
        self.assertEqual(codes, {'KAN'})

    def test_student_timetable_uses_section_timetable_and_approved_elective(self):
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        # Parallel elective slot: both Kannada and Hindi share the same slot
        self._entry(self.kannada, self.slot3)
        self._entry(self.hindi, self.slot3)

        client = auth_client(self.student_user)
        response = client.get('/api/timetable/timetable/by-section/', {
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        subjects = [e['subject'] for e in response.data['monday']]
        self.assertIn('English', subjects)
        self.assertIn('Mathematics', subjects)
        self.assertIn('Kannada', subjects)
        self.assertNotIn('Hindi', subjects)
        self.assertNotIn('Physics', subjects)


def _make_students_xlsx(rows):
    import io
    from openpyxl import Workbook
    headers = [
        "First Name", "Last Name", "Email", "Student ID", "Roll Number",
        "Department Code", "Program Code", "Academic Year", "Year Number",
        "Section Name", "Elective Subject Code", "Date of Birth", "Gender", "Admission Type",
        "Admission Date", "Category", "Nationality", "Religion", "Blood Group",
        "Phone", "Address", "Permanent Address", "Emergency Contact Name",
        "Emergency Contact Phone", "Father Name", "Mother Name", "Father Phone",
        "Mother Phone", "Father Email",
    ]
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    buf.name = 'students.xlsx'
    return buf


class StudentImportTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Import College', short_name='IC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.admin_staff_role = Role.objects.create(name='admin_staff', hierarchy_level=2)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@import.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.academic_year = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )

    def test_template_download(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/students/import/template/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    def test_preview_reports_row_errors_without_saving(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            ["John", "Doe", "john@import.com", "", "", "NOPE", "PCMB", "2025-26", 1, "A", "KAN",
             "2005-06-15", "male", "regular", "", "general", "Indian", "", "", "", "", "", "", "",
             "", "", "", "", ""],
        ])
        response = client.post('/api/student/students/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['total'], 1)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn("Department 'NOPE' not found", response.data['errors'][0]['message'])
        self.assertEqual(Student.objects.filter(institution=self.institution).count(), 0)

    def test_import_creates_students_with_generated_ids(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            ["John", "Doe", "john@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "KAN",
             "2005-06-15", "male", "regular", "", "general", "Indian", "", "", "9876543210",
             "Addr", "", "", "", "", "", "", "", ""],
            ["Jane", "Doe", "jane@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "KAN",
             "2005-06-16", "female", "regular", "", "general", "Indian", "", "", "", "", "", "",
             "", "", "", "", "", ""],
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 2, response.data)
        self.assertEqual(response.data['errors'], [], response.data)
        students = Student.objects.filter(institution=self.institution)
        self.assertEqual(students.count(), 2)
        self.assertNotEqual(students[0].student_id, students[1].student_id)

    def test_import_skips_duplicate_email_within_file(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            ["John", "Doe", "john@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "KAN",
             "2005-06-15", "male", "regular", "", "general", "Indian", "", "", "", "", "", "", "",
             "", "", "", "", ""],
            ["Johnny", "Doe", "john@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "KAN",
             "2005-06-15", "male", "regular", "", "general", "Indian", "", "", "", "", "", "", "",
             "", "", "", "", ""],
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn('Duplicate email', response.data['errors'][0]['message'])

    def test_import_requires_admin_staff(self):
        admin_staff = CustomUser.objects.create(
            username='staff', email='staff@import.com', role=self.admin_staff_role,
            institution=self.institution, first_name='Staff', last_name='One'
        )
        client = auth_client(admin_staff)
        buf = _make_students_xlsx([
            ["John", "Doe", "john@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "KAN",
             "2005-06-15", "male", "regular", "", "general", "Indian", "", "", "", "", "", "", "",
             "", "", "", "", ""],
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)


    def test_import_registers_core_and_elective_subjects(self):
        from student.models import StudentAcademicRecord
        from enrollment.models import ElectiveSelection

        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            ["John", "Doe", "john@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "KAN",
             "2005-06-15", "male", "regular", "", "general", "Indian", "", "", "", "", "", "", "",
             "", "", "", "", ""],
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)

        student = Student.objects.get(institution=self.institution)
        registered = set(student.subject_registrations.values_list('course_subject_id', flat=True))
        self.assertEqual(registered, {self.english.id, self.kannada.id})

        selection = ElectiveSelection.objects.get(student=student)
        self.assertEqual(selection.chosen_elective_subject, self.kannada)
        self.assertTrue(selection.is_approved)

        self.assertTrue(
            StudentAcademicRecord.objects.filter(
                student=student, course_year=self.course_year
            ).exists()
        )

    def test_import_rejects_unknown_elective_code(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            ["John", "Doe", "john@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "FRE",
             "2005-06-15", "male", "regular", "", "general", "Indian", "", "", "", "", "", "", "",
             "", "", "", "", ""],
        ])
        response = client.post('/api/student/students/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0)
        self.assertIn(
            "Elective subject 'FRE' not found",
            response.data['errors'][0]['message']
        )
        self.assertEqual(Student.objects.filter(institution=self.institution).count(), 0)


class StudentListLanguageFilterTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )

        def make_student(username, email, sid):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Stu', last_name='Dent'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                academic_year=self.academic_year, admission_type='regular',
                date_of_birth='2008-01-01', gender='female', institution=self.institution
            )

        self.kannada_student = make_student('kannada_user', 'kannada@test.com', 'TC9001')
        StudentSubjectRegistration.objects.create(
            student=self.kannada_student, course_subject=self.kannada, institution=self.institution
        )
        self.no_language_student = make_student('no_lang_user', 'nolang@test.com', 'TC9002')

    def test_language_filter_returns_only_matching_students(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/students/', {'language': 'KAN'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['id'] for item in response.data['results']]
        self.assertIn(self.kannada_student.id, ids)
        self.assertNotIn(self.no_language_student.id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/students/', {'language': 'ENG'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['id'] for item in response.data['results']]
        self.assertNotIn(self.kannada_student.id, ids)


class EnrollmentServiceStudentIdTests(TestCase):
    """Converting an application must generate a proper student_id
    ({PROGRAM}{YY}{seq}) instead of reusing the application number."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='BCA', name='Computer Applications', short_name='BCA')
        self.program = Program.objects.create(
            department=self.department, code='BCA', name='BCA', short_name='BCA'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )

        from admissions.models import AdmissionCycle, AdmissionApplication

        self.admission_cycle = AdmissionCycle.objects.create(
            name='BCA 2026', academic_year=self.academic_year, program=self.program,
            start_date='2026-05-01', end_date='2026-07-31', status='active',
            institution=self.institution, created_by=self.super_admin
        )
        self.application = AdmissionApplication.objects.create(
            admission_cycle=self.admission_cycle,
            first_name='App', last_name='licant',
            email='applicant@test.com', phone='9999999999',
            date_of_birth='2008-01-01', gender='female', category='general',
            program_preference_1=self.program, status='enrolled',
            institution=self.institution
        )

    def test_convert_generates_distinct_student_id(self):
        from student.services import EnrollmentService

        student = EnrollmentService().convert_application_to_student(self.application)

        self.assertNotEqual(student.student_id, self.application.application_number)
        # Year suffix is the last 2 chars of the academic year string ('2026-27' -> '27')
        self.assertTrue(student.student_id.startswith('BCA27'),
                        f"unexpected student_id: {student.student_id}")
        # Roll number follows the student_id, not the application number
        self.assertEqual(student.roll_number, student.student_id)

    def test_convert_two_applications_generates_unique_ids(self):
        from student.services import EnrollmentService
        from admissions.models import AdmissionApplication

        second = AdmissionApplication.objects.create(
            admission_cycle=self.admission_cycle,
            first_name='Second', last_name='licant',
            email='second@test.com', phone='8888888888',
            date_of_birth='2008-02-01', gender='male', category='general',
            program_preference_1=self.program, status='enrolled',
            institution=self.institution
        )

        first_student = EnrollmentService().convert_application_to_student(self.application)
        second_student = EnrollmentService().convert_application_to_student(second)

        self.assertNotEqual(first_student.student_id, second_student.student_id)
        self.assertEqual(first_student.student_id, 'BCA270001')
        self.assertEqual(second_student.student_id, 'BCA270002')


class YearScopedFeeStatusTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Fee College', short_name='FC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@fee.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        self.year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II', academic_year=self.academic_year
        )

        from fees.models import FeeComponent, FeeStructure, FeeAssignment

        self.tuition = FeeComponent.objects.create(name='Tuition Fee', code='TUT')
        self.fs_year1 = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=self.tuition, amount=50000
        )
        self.fs_year2 = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=2,
            fee_component=self.tuition, amount=50000
        )

        def make_student(username, email, sid, course_year):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Fee', last_name='Test'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=course_year,
                academic_year=self.academic_year, admission_type='regular',
                date_of_birth='2008-01-01', gender='female', institution=self.institution
            )

        # Promoted student: Year-1 fees paid, no Year-2 assignments yet
        self.promoted_student = make_student('promoted', 'promoted@fee.com', 'FC2001', self.year2)
        FeeAssignment.objects.create(
            student=self.promoted_student, fee_structure=self.fs_year1,
            amount=50000, original_amount=50000, status='paid',
            institution=self.institution
        )

        # Student with pending Year-2 fees on top of paid Year-1 fees
        self.pending_student = make_student('pending', 'pending@fee.com', 'FC2002', self.year2)
        FeeAssignment.objects.create(
            student=self.pending_student, fee_structure=self.fs_year1,
            amount=50000, original_amount=50000, status='paid',
            institution=self.institution
        )
        FeeAssignment.objects.create(
            student=self.pending_student, fee_structure=self.fs_year2,
            amount=50000, original_amount=50000, status='pending',
            institution=self.institution
        )

    def _get_student_entry(self, response, student):
        results = response.data['results'] if isinstance(response.data, dict) else response.data
        return next(item for item in results if item['id'] == student.id)

    def test_year2_student_without_year2_fees_shows_not_assigned_when_scoped(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/students/', {'current_year': self.year2.id})
        self.assertEqual(response.status_code, 200, response.data)

        entry = self._get_student_entry(response, self.promoted_student)
        self.assertEqual(entry['fee_status'], 'not_assigned')
        self.assertEqual(float(entry['pending_fee_amount']), 0)

    def test_unscoped_fee_status_still_reflects_all_years(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/students/', {'search': 'FC2001'})
        self.assertEqual(response.status_code, 200, response.data)

        entry = self._get_student_entry(response, self.promoted_student)
        # Without a year filter, paid Year-1 fees mean the student reads as paid
        self.assertEqual(entry['fee_status'], 'paid')

    def test_year_scoped_pending_shows_year2_amount_only(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/students/', {'current_year': self.year2.id})
        self.assertEqual(response.status_code, 200, response.data)

        entry = self._get_student_entry(response, self.pending_student)
        self.assertEqual(entry['fee_status'], 'pending')
        self.assertEqual(float(entry['pending_fee_amount']), 50000)


class StudentCreateElectiveAPITests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Create College', short_name='CC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@create.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        self.year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II', academic_year=self.academic_year
        )

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )

    def _payload(self, elective_id):
        return {
            'user_data': {
                'email': 'new.student@create.com',
                'first_name': 'New',
                'last_name': 'Student',
            },
            'department': self.department.id,
            'program': self.program.id,
            'current_year': self.course_year.id,
            'academic_year': self.academic_year.id,
            'date_of_birth': '2008-01-01',
            'gender': 'female',
            'admission_type': 'regular',
            'elective': elective_id,
        }

    def test_create_with_elective_registers_subjects(self):
        from student.models import StudentAcademicRecord
        from enrollment.models import ElectiveSelection

        client = auth_client(self.super_admin)
        response = client.post('/api/student/students/', self._payload(self.kannada.id), format='json')
        self.assertEqual(response.status_code, 201, response.data)

        student = Student.objects.get(institution=self.institution)
        registered = set(student.subject_registrations.values_list('course_subject_id', flat=True))
        self.assertEqual(registered, {self.english.id, self.kannada.id})

        selection = ElectiveSelection.objects.get(student=student)
        self.assertEqual(selection.chosen_elective_subject, self.kannada)
        self.assertTrue(selection.is_approved)

        self.assertTrue(
            StudentAcademicRecord.objects.filter(
                student=student, course_year=self.course_year
            ).exists()
        )

    def test_create_rejects_elective_from_other_year(self):
        other_elective = CourseSubject.objects.create(
            course_year=self.year2,
            subject=SubjectMaster.objects.create(code='HIN', name='Hindi'),
            is_elective=True
        )
        client = auth_client(self.super_admin)
        response = client.post('/api/student/students/', self._payload(other_elective.id), format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('elective', response.data)
        self.assertEqual(Student.objects.filter(institution=self.institution).count(), 0)

    def test_create_without_elective_still_registers_core_subjects(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/student/students/', self._payload(None), format='json')
        self.assertEqual(response.status_code, 201, response.data)

        student = Student.objects.get(institution=self.institution)
        registered = set(student.subject_registrations.values_list('course_subject_id', flat=True))
        self.assertEqual(registered, {self.english.id})
