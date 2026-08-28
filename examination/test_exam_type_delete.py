from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import AcademicYear, Department, Program, CourseYear, Section, SubjectMaster, CourseSubject
from examination.models import ExamType, ExamSchedule

from .tests import auth_client


class ExamTypeDeleteProtectionTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC2')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.super_admin = CustomUser.objects.create(
            username='super2', email='super2@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI2', name='Science', short_name='SCI')
        self.program = Program.objects.create(department=self.department, code='PCMB2', name='PCMB', short_name='PCMB')
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year, is_current=True
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')
        subject_master = SubjectMaster.objects.create(code='BIO', name='Biology')
        self.course_subject = CourseSubject.objects.create(
            course_year=self.course_year, subject=subject_master, is_elective=False
        )

    def test_delete_referenced_exam_type_returns_400(self):
        exam_type = ExamType.objects.create(name='Final', code='FIN', max_marks=100, pass_marks=40)
        ExamSchedule.objects.create(
            exam_type=exam_type, course_year=self.course_year,
            course_subject=self.course_subject, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-08-27', start_time='09:00:00', end_time='12:00:00'
        )

        client = auth_client(self.super_admin)
        response = client.delete(f'/api/examination/exam-types/{exam_type.id}/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('detail', response.data)
        self.assertIn('exam schedule', str(response.data['detail']))
        # Exam type must still exist (base manager bypasses thread-local institution scoping)
        self.assertTrue(ExamType._base_manager.filter(id=exam_type.id).exists())

    def test_delete_unreferenced_exam_type_succeeds(self):
        exam_type = ExamType.objects.create(name='Quiz', code='QZ', max_marks=50, pass_marks=20)
        client = auth_client(self.super_admin)
        response = client.delete(f'/api/examination/exam-types/{exam_type.id}/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(ExamType._base_manager.filter(id=exam_type.id).exists())
