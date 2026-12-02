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
        self.faculty2 = CustomUser.objects.create(
            username='fac2', email='fac2@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro2', last_name='F'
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
        # Parallel electives must not double-book a faculty member, so Hindi
        # gets its own faculty for the shared-slot scenario.
        FacultySubjectAllocation.objects.create(
            course_subject=self.hindi, faculty=self.faculty2, section=self.section,
            academic_year=self.academic_year, allocated_by=self.super_admin,
            institution=self.institution
        )

        self._entry(self.english, self.slot1)
        self._entry(self.math, self.slot2)

    def _entry(self, cs, slot, day='monday', faculty=None):
        return TimetableEntry.objects.create(
            course_year=self.course_year,
            section=self.section,
            faculty=faculty or self.faculty,
            course_subject=cs,
            classroom=self.classroom,
            day=day,
            time_slot=slot,
            academic_year=self.academic_year,
            is_published=True,
            created_by=self.super_admin,
            institution=self.institution
        )

    def test_my_subjects_unions_timetable_with_registered_subjects(self):
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)
        codes = {s['subject_code'] for s in response.data}
        # Timetable subjects (ENG, MATH), registered-but-not-timetabled
        # subjects (PHY) and the approved elective (KAN) all appear; the
        # non-chosen elective (HIN) stays hidden
        self.assertIn('ENG', codes)
        self.assertIn('MATH', codes)
        self.assertIn('KAN', codes)
        self.assertIn('PHY', codes)
        self.assertNotIn('HIN', codes)

    def test_my_subjects_partial_timetable_does_not_hide_registrations(self):
        # Section timetable has only ONE published subject while the student
        # is registered for all cores + an approved elective: an exclusive
        # either/or used to collapse My Subjects down to the timetable set
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)

        codes = [s['subject_code'] for s in response.data]
        self.assertEqual(sorted(codes), sorted(['ENG', 'MATH', 'PHY', 'KAN']), codes)

        statuses = {s['subject_code']: s['status'] for s in response.data}
        self.assertEqual(statuses['KAN'], 'approved')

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
        self._entry(self.hindi, self.slot3, faculty=self.faculty2)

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


class MySubjectsPromotedStudentTests(TestCase):
    """
    My Subjects fallback (no published timetable for the new section) must be
    scoped to the student's CURRENT course year. Promoted students keep their
    Year-1 registration rows alongside the Year-2 twins created at promotion
    (two CourseSubject rows with the same Subject), and without the scoping
    every core subject is listed twice - the elective appeared once only
    because the view drops electives not matching the approved selection.
    """

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Twin College', short_name='TW')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='tw_super', email='tw_super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        self.ay1 = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31'
        )
        self.ay2 = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )

        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.ay1
        )
        self.year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II', academic_year=self.ay2
        )
        self.section1 = Section.objects.create(course_year=self.year1, name='A')
        self.section2 = Section.objects.create(course_year=self.year2, name='A')

        self.chem_master = SubjectMaster.objects.create(code='06', name='Chemistry')
        self.bio_master = SubjectMaster.objects.create(code='BIO', name='Biology')
        self.san_master = SubjectMaster.objects.create(code='SAN', name='Sanskrit')

        # Year-1 CourseSubjects (created at admission time)
        self.chem_y1 = CourseSubject.objects.create(course_year=self.year1, subject=self.chem_master)
        self.bio_y1 = CourseSubject.objects.create(course_year=self.year1, subject=self.bio_master)
        self.san_y1 = CourseSubject.objects.create(
            course_year=self.year1, subject=self.san_master, is_elective=True
        )
        # Year-2 twins (mirrored by the promotion carry flow - same SubjectMaster)
        self.chem_y2 = CourseSubject.objects.create(course_year=self.year2, subject=self.chem_master)
        self.bio_y2 = CourseSubject.objects.create(course_year=self.year2, subject=self.bio_master)
        self.san_y2 = CourseSubject.objects.create(
            course_year=self.year2, subject=self.san_master, is_elective=True
        )

        self.student_user = CustomUser.objects.create(
            username='taniya', email='taniya@test.com', role=self.student_role,
            institution=self.institution, first_name='Taniya', last_name='D'
        )
        # Promoted student: current_year is Year 2 and the new section has no
        # published timetable yet - exactly when the fallback kicks in
        self.promoted = Student.objects.create(
            user=self.student_user, student_id='TW2001', department=self.department,
            program=self.program, current_year=self.year2, current_section=self.section2,
            academic_year=self.ay2, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

        # Year-1 registrations (kept after promotion) + Year-2 twins
        for cs, ay in [
            (self.chem_y1, self.ay1), (self.bio_y1, self.ay1), (self.san_y1, self.ay1),
            (self.chem_y2, self.ay2), (self.bio_y2, self.ay2), (self.san_y2, self.ay2),
        ]:
            StudentSubjectRegistration.objects.create(
                student=self.promoted, course_subject=cs, academic_year=ay,
                institution=self.institution
            )

        # Approved elective on the CURRENT (Year-2) course year
        ElectiveSelection.objects.create(
            student=self.promoted, course_year=self.year2,
            chosen_elective_subject=self.san_y2, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )

    def test_promoted_student_subjects_not_duplicated(self):
        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)

        # List (not set) assertions: any duplicate core subject fails loudly
        codes = [s['subject_code'] for s in response.data]
        self.assertEqual(sorted(codes), sorted(['06', 'BIO', 'SAN']), codes)

        statuses = {s['subject_code']: s['status'] for s in response.data}
        self.assertEqual(statuses['SAN'], 'approved')
        self.assertEqual(statuses['06'], 'registered')

    def test_promoted_student_not_duplicated_when_rows_share_academic_year(self):
        # Historical data: promotions that stamped the carried rows with the
        # SAME academic year as the Year-1 rows - AY-scoping would not fix
        # this, course-year scoping must
        StudentSubjectRegistration.objects.filter(student=self.promoted).update(academic_year=self.ay2)

        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)

        codes = [s['subject_code'] for s in response.data]
        self.assertEqual(sorted(codes), sorted(['06', 'BIO', 'SAN']), codes)

    def test_subjects_without_current_year_twins_still_listed(self):
        # Not every subject has a Year-2 twin CourseSubject: the promotion
        # carry registers those under the YEAR-1 CourseSubject with the new
        # academic year. They must still be listed - a course-year-only
        # scoping hid every subject except the twinned one.
        # Simulate: Chemistry has no Year-2 twin; its carried row keeps chem_y1
        StudentSubjectRegistration.objects.filter(
            student=self.promoted, course_subject=self.chem_y2
        ).delete()
        self.chem_y2.delete()
        StudentSubjectRegistration.objects.create(
            student=self.promoted, course_subject=self.chem_y1,
            academic_year=self.ay2, institution=self.institution
        )

        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)

        # Chemistry (no twin, Year-1 row), Biology (twin) and the elective
        # all appear exactly once
        codes = [s['subject_code'] for s in response.data]
        self.assertEqual(sorted(codes), sorted(['06', 'BIO', 'SAN']), codes)

    def test_non_promoted_student_still_lists_year_subjects(self):
        # Regression guard: a Year-1 student sees all their registered
        # subjects through the fallback exactly as before
        self.promoted.current_year = self.year1
        self.promoted.current_section = self.section1
        self.promoted.academic_year = self.ay1
        self.promoted.save()

        ElectiveSelection.objects.all().delete()
        ElectiveSelection.objects.create(
            student=self.promoted, course_year=self.year1,
            chosen_elective_subject=self.san_y1, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )

        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)

        codes = [s['subject_code'] for s in response.data]
        self.assertEqual(sorted(codes), sorted(['06', 'BIO', 'SAN']), codes)


# Mirrors the columns in STUDENT_TEMPLATE_FIELDS (student/imports.py).
STUDENT_HEADERS = [
    "First Name", "Last Name", "Email", "Student ID", "Roll Number",
    "Department Code", "Program Code", "Academic Year", "Year Number",
    "Section Name", "Elective Subject Code", "Date of Birth", "Gender",
    "Admission Type", "Category", "Nationality", "Religion", "Phone",
    "Father Phone", "Mother Phone",
]


def _student_row(**overrides):
    row = ["John", "Doe", "john@import.com", "", "", "SCI", "PCMB", "2025-26", 1, "A", "KAN",
           "2005-06-15", "male", "regular", "general", "Indian", "", "", "", ""]
    for idx, header in enumerate(STUDENT_HEADERS):
        if header in overrides:
            row[idx] = overrides[header]
    return row


def _make_students_xlsx(rows):
    import io
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(STUDENT_HEADERS)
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
        import io
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(response.content))
        headers = [cell.value for cell in wb.active[1][:len(STUDENT_HEADERS)]]
        self.assertEqual(headers, STUDENT_HEADERS)

    def test_preview_reports_row_errors_without_saving(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            _student_row(**{"Department Code": "NOPE"}),
        ])
        response = client.post('/api/student/students/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['total'], 1)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn("Department 'NOPE' not found", response.data['errors'][0]['message'])
        set_current_institution(self.institution)
        self.assertEqual(Student.objects.filter(institution=self.institution).count(), 0)

    def test_import_creates_students_with_generated_ids(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            _student_row(Phone="9876543210"),
            _student_row(Email="jane@import.com", Gender="female", **{"Date of Birth": "2005-06-16"}),
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 2, response.data)
        self.assertEqual(response.data['errors'], [], response.data)
        set_current_institution(self.institution)
        students = Student.objects.filter(institution=self.institution)
        self.assertEqual(students.count(), 2)
        self.assertNotEqual(students[0].student_id, students[1].student_id)
        # The login account must carry the institution too, otherwise the
        # student is hidden from institution-scoped lists (User Management).
        for student in students:
            self.assertEqual(student.user.institution_id, self.institution.id)

    def test_imported_student_users_appear_in_user_management(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            _student_row(),
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)

        user = CustomUser.objects.get(email='john@import.com')
        self.assertEqual(user.institution_id, self.institution.id)

        response = client.get('/api/auth/users/', {'role': 'student'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [u['id'] for u in response.data['results']]
        self.assertIn(user.id, ids)

    def test_import_skips_duplicate_email_within_file(self):
        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            _student_row(),
            _student_row(**{"First Name": "Johnny"}),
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
            _student_row(),
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)


    def test_import_registers_core_and_elective_subjects(self):
        from student.models import StudentAcademicRecord
        from enrollment.models import ElectiveSelection

        client = auth_client(self.super_admin)
        buf = _make_students_xlsx([
            _student_row(),
        ])
        response = client.post('/api/student/students/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)

        set_current_institution(self.institution)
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
            _student_row(**{"Elective Subject Code": "FRE"}),
        ])
        response = client.post('/api/student/students/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0)
        self.assertIn(
            "Elective subject 'FRE' not found",
            response.data['errors'][0]['message']
        )
        set_current_institution(self.institution)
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


class StudentListElectiveRosterFilterTests(TestCase):
    """The mark-attendance roster for an elective class must narrow to the
    students actually registered for that elective. Without the
    `elective_subject` param a faculty allocated to (say) Kannada would see
    the whole section - including students who chose Sanskrit - because the
    faculty branch widens to every allocated-section student."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Roster College', short_name='RC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='roster_admin', email='roster_admin@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Roster', last_name='Admin'
        )
        self.faculty = CustomUser.objects.create(
            username='roster_fac', email='roster_fac@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Lang', last_name='Faculty'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='LANG', name='Languages', short_name='LAN')
        self.program = Program.objects.create(
            department=self.department, code='PUC', name='PUC', short_name='PUC'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        sanskrit_master = SubjectMaster.objects.create(code='SAN', name='Sanskrit')
        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )
        self.sanskrit = CourseSubject.objects.create(
            course_year=self.course_year, subject=sanskrit_master, is_elective=True
        )

        # Faculty teaches ONLY Kannada in this section - never Sanskrit.
        FacultySubjectAllocation.objects.create(
            course_subject=self.kannada, faculty=self.faculty, section=self.section,
            academic_year=self.academic_year, allocated_by=self.super_admin,
            institution=self.institution
        )

        def make_student(username, sid):
            user = CustomUser.objects.create(
                username=username, email=f'{username}@test.com', role=self.student_role,
                institution=self.institution, first_name='Stu', last_name='Dent'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=self.section, academic_year=self.academic_year,
                admission_type='regular', date_of_birth='2008-01-01',
                gender='female', institution=self.institution
            )

        self.kan_student = make_student('kan_roster', 'RC9001')
        StudentSubjectRegistration.objects.create(
            student=self.kan_student, course_subject=self.kannada,
            institution=self.institution
        )
        self.san_student = make_student('san_roster', 'RC9002')
        StudentSubjectRegistration.objects.create(
            student=self.san_student, course_subject=self.sanskrit,
            institution=self.institution
        )
        self.no_elective_student = make_student('no_roster', 'RC9003')

        # Legacy path: an elective with NO registration rows — its enroller is
        # recorded only through an approved ElectiveSelection.
        hindi_master = SubjectMaster.objects.create(code='HIN', name='Hindi')
        self.hindi = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )
        self.legacy_student = make_student('legacy_roster', 'RC9004')
        ElectiveSelection.objects.create(
            student=self.legacy_student, course_year=self.course_year,
            chosen_elective_subject=self.hindi, is_approved=True,
            institution=self.institution
        )

    def _roster_ids(self, client, **params):
        q = {'current_section': self.section.id, 'is_active': 'true'}
        q.update(params)
        response = client.get('/api/student/students/', q)
        self.assertEqual(response.status_code, 200, response.data)
        return [item['id'] for item in response.data['results']]

    def test_faculty_default_roster_lists_whole_section(self):
        """Without the elective filter the roster widens to every student in
        the allocated section - the behaviour that surfaced the bug."""
        ids = self._roster_ids(auth_client(self.faculty))
        self.assertIn(self.kan_student.id, ids)
        self.assertIn(self.san_student.id, ids)
        self.assertIn(self.no_elective_student.id, ids)

    def test_faculty_elective_roster_narrows_to_registered(self):
        """Marking attendance for the allotted elective lists only the
        students registered for it - not the other electives' students."""
        ids = self._roster_ids(
            auth_client(self.faculty), elective_subject=self.kannada.id
        )
        self.assertIn(self.kan_student.id, ids)
        self.assertNotIn(self.san_student.id, ids)
        self.assertNotIn(self.no_elective_student.id, ids)

    def test_elective_roster_is_subject_specific(self):
        ids = self._roster_ids(
            auth_client(self.faculty), elective_subject=self.sanskrit.id
        )
        self.assertNotIn(self.kan_student.id, ids)
        self.assertIn(self.san_student.id, ids)

    def test_admin_elective_roster_narrows_too(self):
        ids = self._roster_ids(
            auth_client(self.super_admin), elective_subject=self.kannada.id
        )
        self.assertIn(self.kan_student.id, ids)
        self.assertNotIn(self.san_student.id, ids)
        self.assertNotIn(self.no_elective_student.id, ids)

    def test_elective_roster_honors_legacy_elective_selection(self):
        """An elective with no registration rows still lists students whose
        approved ElectiveSelection records the choice — same fallback the
        exam seating uses."""
        ids = self._roster_ids(
            auth_client(self.faculty), elective_subject=self.hindi.id
        )
        self.assertIn(self.legacy_student.id, ids)
        self.assertNotIn(self.kan_student.id, ids)
        self.assertNotIn(self.san_student.id, ids)
        self.assertNotIn(self.no_elective_student.id, ids)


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

        set_current_institution(self.institution)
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
        set_current_institution(self.institution)
        self.assertEqual(Student.objects.filter(institution=self.institution).count(), 0)

    def test_create_without_elective_still_registers_core_subjects(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/student/students/', self._payload(None), format='json')
        self.assertEqual(response.status_code, 201, response.data)

        set_current_institution(self.institution)
        student = Student.objects.get(institution=self.institution)
        registered = set(student.subject_registrations.values_list('course_subject_id', flat=True))
        self.assertEqual(registered, {self.english.id})

from result.models import StudentPromotion
from student.serializers import StudentDetailSerializer


class PromotionLockTests(TestCase):
    """Students with a (non-rejected) promotion record must not have their
    academic placement fields edited via the Edit Student page."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Lock College', short_name='LC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='locksuper', email='super@lock.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.student_user = CustomUser.objects.create(
            username='lockstud', email='stud@lock.com', role=self.student_role,
            institution=self.institution, first_name='Prom', last_name='Oted'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )
        self.year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
            academic_year=self.academic_year
        )
        self.section = Section.objects.create(course_year=self.year1, name='A')

        self.student = Student.objects.create(
            user=self.student_user, student_id='LC1001', department=self.department,
            program=self.program, current_year=self.year1, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

    def _make_promotion(self, status='pending'):
        return StudentPromotion.objects.create(
            student=self.student, from_year=self.year1, to_year=self.year2,
            academic_year=self.academic_year, promotion_status='promoted',
            status=status, institution=self.institution
        )

    def test_change_current_year_blocked_when_promoted(self):
        self._make_promotion(status='approved')
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'current_year': self.year2.id},
            format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('locked', str(response.data))

    def test_unchanged_fields_and_personal_edits_allowed(self):
        self._make_promotion(status='approved')
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'current_year': self.year1.id, 'phone': '9800000000'},
            format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.student.refresh_from_db()
        self.assertEqual(self.student.phone, '9800000000')
        self.assertEqual(self.student.current_year, self.year1)

    def test_lock_released_when_promotion_rejected(self):
        promotion = self._make_promotion(status='pending')
        promotion.status = 'rejected'
        promotion.save()

        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'current_year': self.year2.id},
            format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.student.refresh_from_db()
        self.assertEqual(self.student.current_year, self.year2)

    def test_serializer_reports_promotion_record(self):
        serializer = StudentDetailSerializer(self.student)
        self.assertFalse(serializer.data['has_promotion_record'])
        self.assertIsNone(serializer.data['promotion_record_status'])

        self._make_promotion(status='pending')
        serializer = StudentDetailSerializer(self.student)
        self.assertTrue(serializer.data['has_promotion_record'])
        self.assertEqual(serializer.data['promotion_record_status'], 'pending')


class PassedStudentReadonlyTests(TestCase):
    """Students who have passed (graduated) must have entirely read-only
    records: PATCH and DELETE are both blocked."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Graded College', short_name='GC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.admin_staff_role = Role.objects.create(name='admin_staff', hierarchy_level=2)
        self.super_admin = CustomUser.objects.create(
            username='gradsuper', email='super@grad.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.admin_staff = CustomUser.objects.create(
            username='gradadmin', email='admin@grad.com', role=self.admin_staff_role,
            institution=self.institution, first_name='Admin', last_name='Staff'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='ENG', name='Engineering', short_name='ENG')
        self.program = Program.objects.create(
            department=self.department, code='CSE', name='Computer Science', short_name='CSE'
        )
        self.year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )
        self.year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
            academic_year=self.academic_year
        )
        self.section = Section.objects.create(course_year=self.year1, name='A')

        self.student_user = CustomUser.objects.create(
            username='gradstud', email='stud@grad.com',
            role=Role.objects.create(name='student', hierarchy_level=8),
            institution=self.institution, first_name='Grad', last_name='Student'
        )
        self.student = Student.objects.create(
            user=self.student_user, student_id='GC2001', department=self.department,
            program=self.program, current_year=self.year2, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2007-05-15', gender='male', institution=self.institution,
            status='passed'
        )

    def test_patch_phone_on_passed_student_returns_400(self):
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'phone': '9800000000'},
            format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('passed', str(response.data).lower())
        self.student.refresh_from_db()
        self.assertNotEqual(self.student.phone, '9800000000')

    def test_patch_academic_field_on_passed_student_returns_400(self):
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'current_year': self.year1.id},
            format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('read-only', str(response.data).lower())

    def test_patch_email_on_passed_student_returns_400(self):
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'user': {'email': 'new@grad.com'}},
            format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_admin_staff_cannot_edit_passed_student(self):
        client = auth_client(self.admin_staff)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'phone': '9800000000'},
            format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)

    def test_delete_passed_student_returns_400(self):
        client = auth_client(self.super_admin)
        response = client.delete(f'/api/student/students/{self.student.id}/')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('passed', str(response.data).lower())
        self.student.refresh_from_db()
        self.assertEqual(self.student.status, 'passed')

    def test_active_student_still_editable(self):
        self.student.status = 'active'
        self.student.save()
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'phone': '9800000000'},
            format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.student.refresh_from_db()
        self.assertEqual(self.student.phone, '9800000000')

    def test_enrolled_student_still_editable(self):
        self.student.status = 'enrolled'
        self.student.save()
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'phone': '9800000000'},
            format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)

    def test_student_role_cannot_update_restricted_fields_anyway(self):
        """Even if status wasn't 'passed', a student-role user is blocked from
        academic fields (existing guard still fires first)."""
        self.student.status = 'active'
        self.student.save()
        client = auth_client(self.student_user)
        response = client.patch(
            f'/api/student/students/{self.student.id}/',
            {'current_year': self.year1.id},
            format='json'
        )
        self.assertEqual(response.status_code, 403, response.data)
