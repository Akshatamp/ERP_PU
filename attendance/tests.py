from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear,
    SubjectMaster, CourseSubject
)
from student.models import Student, StudentSubjectRegistration


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class DefaulterListLanguageFilterTests(TestCase):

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

    def test_language_filter_returns_only_matching_defaulters(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/defaulter-list/', {'language': 'KAN'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.kannada_student.student_id, ids)
        self.assertNotIn(self.no_language_student.student_id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/defaulter-list/', {'language': 'ENG'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertNotIn(self.kannada_student.student_id, ids)


class FacultyAttendanceSummaryInstitutionScopeTests(TestCase):
    """Faculty attendance summaries must only show faculty of the
    requesting user's institution."""

    def setUp(self):
        set_allow_all(True)
        self.institution_a = Institution.objects.create(name='College A', short_name='CA')
        self.institution_b = Institution.objects.create(name='College B', short_name='CB')
        set_current_institution(self.institution_a)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution_a, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )

        def make_faculty(username, email, institution):
            return CustomUser.objects.create(
                username=username, email=email, role=self.faculty_role,
                institution=institution, first_name='Fac', last_name=username.title()
            )

        self.faculty_a1 = make_faculty('fac_a1', 'fac_a1@test.com', self.institution_a)
        self.faculty_a2 = make_faculty('fac_a2', 'fac_a2@test.com', self.institution_a)
        self.faculty_b1 = make_faculty('fac_b1', 'fac_b1@test.com', self.institution_b)

    def test_faculty_summary_only_returns_own_institution(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/faculty-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        emails = [item['email'] for item in response.data['results']]
        self.assertIn(self.faculty_a1.email, emails)
        self.assertIn(self.faculty_a2.email, emails)
        self.assertNotIn(self.faculty_b1.email, emails)

    def test_faculty_daily_summary_only_returns_own_institution(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/faculty-daily-summary/', {'date': '2026-08-01'})
        self.assertEqual(response.status_code, 200, response.data)
        emails = [item['email'] for item in response.data['results']]
        self.assertIn(self.faculty_a1.email, emails)
        self.assertIn(self.faculty_a2.email, emails)
        self.assertNotIn(self.faculty_b1.email, emails)

    def test_faculty_monthly_report_only_returns_own_institution(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/faculty-monthly-report/', {'year': 2026, 'month': 8})
        self.assertEqual(response.status_code, 200, response.data)
        names = [item['faculty_name'] for item in response.data['results']]
        self.assertIn(self.faculty_a1.get_full_name(), names)
        self.assertIn(self.faculty_a2.get_full_name(), names)
        self.assertNotIn(self.faculty_b1.get_full_name(), names)
