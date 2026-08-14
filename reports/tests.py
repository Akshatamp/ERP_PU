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
