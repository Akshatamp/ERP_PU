from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear,
    SubjectMaster, CourseSubject, Section, FacultySubjectAllocation
)
from student.models import Student, StudentSubjectRegistration
from attendance.models import Attendance, AttendanceRecord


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


class HindiFacultyScenarioTestMixin:
    """
    Common setup mirroring the reported Hindi faculty scenario:
    - a section whose course year belongs to a NON-current academic year
    - an elective (Hindi) taught by a dedicated faculty in that section
    - only some students registered for the elective
    - attendance recorded under the section's academic year
    """

    def setUp(self):
        super().setUp()
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.class_teacher = CustomUser.objects.create(
            username='teacher', email='teacher@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Class', last_name='Teacher'
        )
        self.hindi_faculty = CustomUser.objects.create(
            username='hindi', email='hindi@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Hindi', last_name='Faculty'
        )

        # Section's year (2026-2027) is NOT the flagged current year (2027-2028)
        self.section_ay = AcademicYear.objects.create(
            year='2026-2027', start_date='2026-06-01', end_date='2027-03-31', is_current=False
        )
        self.current_ay = AcademicYear.objects.create(
            year='2027-2028', start_date='2027-06-01', end_date='2028-03-31', is_current=True
        )

        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.section_ay, is_current=False
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        hindi_master = SubjectMaster.objects.create(code='01', name='Hindi')
        core_master = SubjectMaster.objects.create(code='ENG', name='English')
        self.hindi_cs = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )
        self.core_cs = CourseSubject.objects.create(
            course_year=self.course_year, subject=core_master, is_elective=False
        )

        FacultySubjectAllocation.objects.create(
            course_subject=self.hindi_cs, faculty=self.hindi_faculty,
            section=self.section, academic_year=self.section_ay
        )
        FacultySubjectAllocation.objects.create(
            course_subject=self.core_cs, faculty=self.class_teacher,
            section=self.section, academic_year=self.section_ay
        )

        def make_student(username, email, sid):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Stu', last_name=sid
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=self.section,
                academic_year=self.section_ay, admission_type='regular',
                date_of_birth='2008-01-01', gender='female', institution=self.institution
            )

        self.hindi_student = make_student('hindi_user', 'hstu@test.com', 'TC1001')
        self.other_student = make_student('other_user', 'ostu@test.com', 'TC1002')
        StudentSubjectRegistration.objects.create(
            student=self.hindi_student, course_subject=self.hindi_cs,
            academic_year=self.section_ay, institution=self.institution
        )

        self.today = timezone.localdate()
        self.session = Attendance.objects.create(
            section=self.section, date=self.today, academic_year=self.section_ay,
            faculty=self.hindi_faculty, course_subject=self.hindi_cs
        )
        AttendanceRecord.objects.create(
            attendance=self.session, student=self.hindi_student,
            status='present', institution=self.institution
        )


class FacultyElectiveScopingTests(HindiFacultyScenarioTestMixin, TestCase):

    def test_all_students_summary_lists_only_elective_students(self):
        client = auth_client(self.hindi_faculty)
        response = client.get('/api/attendance/all-students-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertNotIn(self.other_student.student_id, ids)

    def test_daily_summary_lists_only_elective_students(self):
        client = auth_client(self.hindi_faculty)
        response = client.get('/api/attendance/daily-summary/', {'date': self.today.isoformat()})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertNotIn(self.other_student.student_id, ids)

    def test_core_faculty_still_sees_whole_section(self):
        client = auth_client(self.class_teacher)
        response = client.get('/api/attendance/all-students-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertIn(self.other_student.student_id, ids)

    def test_defaulter_list_lists_only_elective_students(self):
        client = auth_client(self.hindi_faculty)
        response = client.get('/api/attendance/defaulter-list/', {'threshold': '101'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertNotIn(self.other_student.student_id, ids)


class PerStudentAcademicYearResolutionTests(HindiFacultyScenarioTestMixin, TestCase):

    def test_student_summary_defaults_to_section_year(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/student-summary/', {'student_id': self.hindi_student.id})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertGreater(response.data['overall_percentage'], 0)

    def test_month_wise_defaults_to_section_year(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/month-wise/', {
            'student_id': self.hindi_student.id,
            'month': self.today.month,
            'year': self.today.year,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data.get(self.today.isoformat()), 'present')

    def test_all_students_summary_counts_use_section_year(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/all-students-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        row = next(
            item for item in response.data['results']
            if item['student_id'] == self.hindi_student.student_id
        )
        self.assertEqual(row['total_classes'], 1)
        self.assertEqual(row['present_count'], 1)


class SubjectWiseAttendanceSessionTests(HindiFacultyScenarioTestMixin, TestCase):

    def test_section_wide_and_subject_sessions_coexist_same_day(self):
        # Yesterday is still within the markable window and has no session
        mark_date = (self.today - timezone.timedelta(days=1)).isoformat()

        teacher_client = auth_client(self.class_teacher)
        response = teacher_client.post('/api/attendance/', {
            'section': self.section.id,
            'date': mark_date,
            'academic_year': self.section_ay.id,
            'records': [
                {'student': self.other_student.id, 'status': 'present'},
                {'student': self.hindi_student.id, 'status': 'present'},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)

        hindi_client = auth_client(self.hindi_faculty)
        response = hindi_client.post('/api/attendance/', {
            'section': self.section.id,
            'date': mark_date,
            'academic_year': self.section_ay.id,
            'course_subject': self.hindi_cs.id,
            'records': [
                {'student': self.hindi_student.id, 'status': 'absent'},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)

        # Both sessions exist for the same section and date (restore the
        # institution context - the middleware clears it after requests)
        set_current_institution(self.institution)
        self.assertEqual(
            Attendance.objects.filter(section=self.section, date=mark_date).count(), 2
        )

    def test_duplicate_subject_session_rejected(self):
        client = auth_client(self.hindi_faculty)
        payload = {
            'section': self.section.id,
            'date': self.today.isoformat(),
            'academic_year': self.section_ay.id,
            'course_subject': self.hindi_cs.id,
            'records': [{'student': self.hindi_student.id, 'status': 'present'}],
        }
        response = client.post('/api/attendance/', payload, format='json')
        self.assertEqual(response.status_code, 400, response.data)

    def test_list_filters_by_course_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/', {
            'section': self.section.id,
            'date': self.today.isoformat(),
            'course_subject': self.hindi_cs.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        results = response.data['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['course_subject'], self.hindi_cs.id)
