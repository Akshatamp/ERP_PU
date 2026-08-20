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
from examination.models import ExamType, ExamSchedule
from result.models import Result, GradeCard


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class ResultAnalysisLanguageFilterTests(TestCase):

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
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )

        self.exam_type = ExamType.objects.create(name='Midterm', code='MT', max_marks=100, pass_marks=40)
        self.exam_schedule = ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=self.kannada, academic_year=self.academic_year,
            exam_date='2026-10-01', start_time='09:00:00', end_time='12:00:00'
        )

        def make_student(username, email, sid):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Stu', last_name='Dent'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=self.section, academic_year=self.academic_year,
                admission_type='regular', date_of_birth='2008-01-01',
                gender='female', institution=self.institution
            )

        self.kannada_student = make_student('kannada_user', 'kannada@test.com', 'TC9001')
        StudentSubjectRegistration.objects.create(
            student=self.kannada_student, course_subject=self.kannada, institution=self.institution
        )
        self.no_language_student = make_student('no_lang_user', 'nolang@test.com', 'TC9002')

        Result.objects.create(
            student=self.kannada_student, course_subject=self.kannada,
            exam_schedule=self.exam_schedule, total_marks=95, max_marks=100,
            grade='O', percentage=95, is_pass=True, institution=self.institution
        )
        Result.objects.create(
            student=self.no_language_student, course_subject=self.english,
            exam_schedule=self.exam_schedule, total_marks=85, max_marks=100,
            grade='A', percentage=85, is_pass=True, institution=self.institution
        )

        for student, percentage in [
            (self.kannada_student, 95),
            (self.no_language_student, 85),
        ]:
            GradeCard.objects.create(
                student=student, course_year=self.course_year,
                academic_year=self.academic_year, total_marks=950,
                max_marks=1000, percentage=percentage, overall_grade='A',
                institution=self.institution
            )

    def test_language_filter_counts_only_matching_students(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/reports/result-analysis/', {
            'course_year_id': self.course_year.id,
            'academic_year_id': self.academic_year.id,
            'language': 'KAN'
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['total_students'], 1)

    def test_language_filter_toppers_exclude_non_matching_students(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/reports/result-analysis/', {
            'course_year_id': self.course_year.id,
            'academic_year_id': self.academic_year.id,
            'language': 'KAN'
        })
        self.assertEqual(response.status_code, 200, response.data)
        topper_ids = [item['student_details']['student_id'] for item in response.data['toppers']]
        self.assertIn(self.kannada_student.student_id, topper_ids)
        self.assertNotIn(self.no_language_student.student_id, topper_ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/reports/result-analysis/', {
            'course_year_id': self.course_year.id,
            'academic_year_id': self.academic_year.id,
            'language': 'ENG'
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['total_students'], 0)


class DashboardInstitutionScopingTests(TestCase):
    """
    Dashboard KPI cards must be scoped to the requesting super admin's
    institution, not count every user across all institutions.
    """

    def setUp(self):
        set_allow_all(True)
        self.institution_a = Institution.objects.create(name='College A', short_name='CA')
        self.institution_b = Institution.objects.create(name='College B', short_name='CB')

        roles = {}
        for idx, name in enumerate(['super_admin', 'faculty', 'hod'], start=1):
            roles[name] = Role.objects.create(name=name, hierarchy_level=idx)
        self.roles = roles

        self.super_admin_a = CustomUser.objects.create(
            username='super_a', email='super@a.com', role=roles['super_admin'],
            institution=self.institution_a, first_name='Super', last_name='A'
        )

        from hr.models import Employee

        def make_faculty(username, email, institution, with_employee=True):
            user = CustomUser.objects.create(
                username=username, email=email, role=roles['faculty'],
                institution=institution, first_name='Fac', last_name=username
            )
            if with_employee:
                Employee.objects.create(
                    user=user, employee_id=f'EMP-{username.upper()}',
                    date_of_joining='2025-06-01',
                    institution=institution or self.institution_a
                )
            return user

        # Institution A: 2 faculty (with Employee records, as the employees page shows)
        make_faculty('fac_a1', 'fac_a1@a.com', self.institution_a)
        make_faculty('fac_a2', 'fac_a2@a.com', self.institution_a)
        # Institution B: 3 faculty
        make_faculty('fac_b1', 'fac_b1@b.com', self.institution_b)
        make_faculty('fac_b2', 'fac_b2@b.com', self.institution_b)
        make_faculty('fac_b3', 'fac_b3@b.com', self.institution_b)
        # Seed-leftover demo faculty with no institution and no Employee
        # record (mirrors production demo users) — must not inflate the card
        make_faculty('fac_demo', 'fac_demo@demo.com', None, with_employee=False)

        # HODs: one per institution + one demo leftover
        CustomUser.objects.create(
            username='hod_a', email='hod_a@a.com', role=roles['hod'],
            institution=self.institution_a, first_name='Hod', last_name='A'
        )
        CustomUser.objects.create(
            username='hod_b', email='hod_b@b.com', role=roles['hod'],
            institution=self.institution_b, first_name='Hod', last_name='B'
        )
        CustomUser.objects.create(
            username='hod_demo', email='hod_demo@demo.com', role=roles['hod'],
            institution=None, first_name='Hod', last_name='Demo'
        )

    def test_super_admin_dashboard_faculty_count_is_institution_scoped(self):
        client = auth_client(self.super_admin_a)
        response = client.get('/api/reports/dashboard/super-admin/')
        self.assertEqual(response.status_code, 200, response.data)
        # Only College A's 2 Employee-backed faculty — not 6 globally
        self.assertEqual(response.data['total_faculty'], 2)

    def test_super_admin_dashboard_hod_count_is_institution_scoped(self):
        client = auth_client(self.super_admin_a)
        response = client.get('/api/reports/dashboard/super-admin/')
        self.assertEqual(response.status_code, 200, response.data)
        # Only College A's HOD — not 3 globally
        self.assertEqual(response.data['total_hods'], 1)

    def test_faculty_count_matches_employees_page(self):
        """
        The card links to /hr/employees/?user_role=faculty — both numbers
        must agree for the same user.
        """
        client = auth_client(self.super_admin_a)
        dashboard = client.get('/api/reports/dashboard/super-admin/')
        employees = client.get('/api/hr/employees/', {'user_role': 'faculty'})

        page_count = employees.data['count'] if isinstance(employees.data, dict) and 'count' in employees.data \
            else len(employees.data.get('results', []))
        self.assertEqual(dashboard.data['total_faculty'], page_count)
