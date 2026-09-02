from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject
)
from student.models import Student, StudentSubjectRegistration
from examination.tests import auth_client

from attendance.models import Attendance, AttendanceRecord


class StudentAttendanceSubjectSummaryTests(TestCase):
    """
    The student attendance summary must list ALL of the student's registered
    subjects (even with zero attendance), merge twin CourseSubject rows into
    a single row per subject, hide legacy section-wide (untagged) sessions,
    and support the twin-agnostic course_subject_id filter.
    """

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Att College', short_name='ACS')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='acs_admin', email='acs_admin@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Admin', last_name='One'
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
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        masters = {
            'PHY': SubjectMaster.objects.create(code='PHY101', name='Physics'),
            'CHE': SubjectMaster.objects.create(code='06', name='Chemistry'),
            'HIN': SubjectMaster.objects.create(code='01', name='Hindi'),
        }
        self.physics = CourseSubject.objects.create(
            course_year=self.course_year, subject=masters['PHY'], is_elective=False
        )
        self.chemistry = CourseSubject.objects.create(
            course_year=self.course_year, subject=masters['CHE'], is_elective=False
        )
        self.hindi = CourseSubject.objects.create(
            course_year=self.course_year, subject=masters['HIN'], is_elective=True
        )

        user = CustomUser.objects.create(
            username='acs_student', email='acs_student@test.com', role=self.student_role,
            institution=self.institution, first_name='Bharati', last_name='S'
        )
        self.student = Student.objects.create(
            user=user, student_id='ACS1001', department=self.department,
            program=self.program, current_year=self.course_year,
            current_section=self.section, academic_year=self.academic_year,
            admission_type='regular', date_of_birth='2008-01-01',
            gender='female', institution=self.institution
        )
        for cs in (self.physics, self.chemistry, self.hindi):
            StudentSubjectRegistration.objects.create(
                student=self.student, course_subject=cs,
                academic_year=self.academic_year, status='registered',
                institution=self.institution
            )

        # The approved elective selection is what marks Hindi as the
        # student's chosen language elective (My Subjects "approved" state)
        from enrollment.models import ElectiveSelection
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.hindi, is_approved=True,
            institution=self.institution
        )

        # Legacy section-wide sessions (no subject) - 2 classes, 1 present
        general_one = Attendance.objects.create(
            section=self.section, date='2026-08-01',
            academic_year=self.academic_year, faculty=self.super_admin,
            institution=self.institution
        )
        AttendanceRecord.objects.create(
            attendance=general_one, student=self.student,
            status='present', institution=self.institution
        )
        general_two = Attendance.objects.create(
            section=self.section, date='2026-08-03',
            academic_year=self.academic_year, faculty=self.super_admin,
            institution=self.institution
        )
        AttendanceRecord.objects.create(
            attendance=general_two, student=self.student,
            status='absent', institution=self.institution
        )

        # Hindi elective session - 1 class, present
        hindi_session = Attendance.objects.create(
            section=self.section, date='2026-08-02',
            academic_year=self.academic_year, faculty=self.super_admin,
            course_subject=self.hindi, institution=self.institution
        )
        AttendanceRecord.objects.create(
            attendance=hindi_session, student=self.student,
            status='present', institution=self.institution
        )

    def test_summary_lists_all_registered_subjects(self):
        # The student fetches her own summary (no student_id param)
        token = str(RefreshToken.for_user(self.student.user).access_token)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION='Bearer ' + token)

        response = client.get('/api/attendance/student-summary/')
        self.assertEqual(response.status_code, 200, response.data)

        subjects = response.data['subjects']
        by_code = {s['subject_code']: s for s in subjects}

        # All three registered subjects appear - Physics with ZERO attendance
        self.assertIn('PHY101', by_code)
        self.assertEqual(by_code['PHY101']['total_classes'], 0)
        self.assertIsNone(by_code['PHY101']['percentage'])

        # Subjects with records have correct counts
        self.assertEqual(by_code['01']['total_classes'], 1)
        self.assertEqual(by_code['01']['present_count'], 1)
        self.assertEqual(by_code['01']['is_elective'], True)

        # Legacy section-wide (untagged) sessions are NOT surfaced as a row
        names = [s['subject_name'] for s in subjects]
        self.assertNotIn('General (Section-wide)', names)

        # Overall % excludes the untagged sessions (Hindi 1/1 = 100%)
        self.assertEqual(response.data['overall_percentage'], 100.0)

    def test_twin_course_subjects_merge_into_single_row(self):
        # The same Subject can exist as multiple CourseSubject rows (one per
        # course year). Attendance tagged against a twin must merge into the
        # registered subject's row instead of duplicating it.
        year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
            academic_year=self.academic_year, is_current=False
        )
        hindi_subject = SubjectMaster.objects.get(id=self.hindi.subject_id)
        hindi_twin = CourseSubject.objects.create(
            course_year=year2, subject=hindi_subject, is_elective=True
        )
        twin_session = Attendance.objects.create(
            section=self.section, date='2026-08-04',
            academic_year=self.academic_year, faculty=self.super_admin,
            course_subject=hindi_twin, institution=self.institution
        )
        AttendanceRecord.objects.create(
            attendance=twin_session, student=self.student,
            status='absent', institution=self.institution
        )

        client = auth_client(self.super_admin)
        response = client.get(
            '/api/attendance/student-summary/',
            {'student_id': self.student.id}
        )
        self.assertEqual(response.status_code, 200, response.data)

        hindi_rows = [s for s in response.data['subjects'] if s['subject_code'] == '01']
        self.assertEqual(len(hindi_rows), 1)
        # Merged: original session (present) + twin session (absent)
        self.assertEqual(hindi_rows[0]['total_classes'], 2)
        self.assertEqual(hindi_rows[0]['present_count'], 1)
        self.assertEqual(hindi_rows[0]['absent_count'], 1)

    def test_summary_subject_filter_returns_single_row(self):
        client = auth_client(self.super_admin)
        response = client.get(
            '/api/attendance/student-summary/',
            {'student_id': self.student.id, 'course_subject_id': self.hindi.id}
        )
        self.assertEqual(response.status_code, 200, response.data)
        subjects = response.data['subjects']
        self.assertEqual(len(subjects), 1)
        self.assertEqual(subjects[0]['subject_code'], '01')

    def test_staff_can_fetch_other_students_subjects(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/my-subjects/', {'student_id': self.student.id})
        self.assertEqual(response.status_code, 200, response.data)
        codes = {s['subject_code'] for s in response.data}
        self.assertEqual(codes, {'PHY101', '06', '01'})

    def test_faculty_can_fetch_other_students_subjects(self):
        # A faculty member drilling into a student from the Attendance
        # Summary "View" must be able to fetch that student's subject list.
        from academic.models import FacultySubjectAllocation
        faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        faculty = CustomUser.objects.create(
            username='acs_faculty', email='acs_faculty@test.com',
            role=faculty_role, institution=self.institution,
            first_name='Raj', last_name='K'
        )
        FacultySubjectAllocation.objects.create(
            course_subject=self.physics, faculty=faculty, section=self.section,
            academic_year=self.academic_year
        )

        client = auth_client(faculty)
        response = client.get('/api/student/my-subjects/', {'student_id': self.student.id})
        self.assertEqual(response.status_code, 200, response.data)
        codes = {s['subject_code'] for s in response.data}
        self.assertEqual(codes, {'PHY101', '06', '01'})

    def test_elective_subject_roster_filter(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/student/students/', {
            'current_section': self.section.id,
            'elective_subject': self.hindi.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        results = response.data.get('results', response.data)
        ids = [s['id'] for s in results]
        self.assertIn(self.student.id, ids)

        # Physics (core) with the elective filter must NOT match
        response = client.get('/api/student/students/', {
            'current_section': self.section.id,
            'elective_subject': self.physics.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        results = response.data.get('results', response.data)
        ids = [s['id'] for s in results]
        self.assertNotIn(self.student.id, ids)
