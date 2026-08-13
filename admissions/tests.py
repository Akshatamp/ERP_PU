from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject
)
from student.models import Student, StudentSubjectRegistration

from .models import AdmissionApplication, AdmissionCycle


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class AdmissionElectiveLanguageTests(TestCase):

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
        self.department = Department.objects.create(
            code='SCI', name='Science', short_name='SCI'
        )
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year,
            is_current=True
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        hindi_master = SubjectMaster.objects.create(code='HIN', name='Hindi')

        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )
        self.hindi = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )

        self.cycle = AdmissionCycle.objects.create(
            name='Admissions 2026',
            academic_year=self.academic_year,
            program=self.program,
            start_date='2026-05-01',
            end_date='2026-08-31',
            status='active',
            total_seats=60,
            created_by=self.super_admin,
            institution=self.institution
        )

        self.valid_payload = {
            'institution': self.institution.short_name,
            'admission_cycle': self.cycle.id,
            'first_name': 'Ada',
            'last_name': 'Lovelace',
            'email': 'ada@example.com',
            'phone': '9876543210',
            'date_of_birth': '2008-04-10',
            'gender': 'female',
            'category': 'general',
            'program_preference_1': self.program.id,
            'chosen_elective_subject': self.kannada.id,
        }

    def post_apply(self, payload):
        return APIClient().post('/api/admissions/public/apply/', payload, format='json')

    def test_public_apply_requires_elective_language(self):
        payload = {k: v for k, v in self.valid_payload.items() if k != 'chosen_elective_subject'}
        response = self.post_apply(payload)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('chosen_elective_subject', response.data['errors'])

    def test_public_apply_rejects_non_elective_subject(self):
        payload = {**self.valid_payload, 'chosen_elective_subject': self.english.id}
        response = self.post_apply(payload)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('chosen_elective_subject', response.data['errors'])

    def test_public_apply_rejects_subject_from_other_institution(self):
        other_institution = Institution.objects.create(name='Other College', short_name='OC')
        other_department = Department.objects.create(
            code='ART', name='Arts', short_name='ART', institution=other_institution
        )
        other_program = Program.objects.create(
            department=other_department, code='HEB', name='HEBA', short_name='HEBA',
            institution=other_institution
        )
        other_year = CourseYear.objects.create(
            program=other_program, year_number=1, name='Year I', academic_year=self.academic_year,
            institution=other_institution
        )
        other_master = SubjectMaster.objects.create(
            code='SAN', name='Sanskrit', institution=other_institution
        )
        other_elective = CourseSubject.objects.create(
            course_year=other_year, subject=other_master, is_elective=True, institution=other_institution
        )
        payload = {**self.valid_payload, 'chosen_elective_subject': other_elective.id}
        response = self.post_apply(payload)
        self.assertEqual(response.status_code, 400, response.data)

    def test_public_apply_accepts_elective_language(self):
        response = self.post_apply(self.valid_payload)
        self.assertEqual(response.status_code, 201, response.data)
        set_current_institution(self.institution)
        application = AdmissionApplication.objects.get(application_number=response.data['application_number'])
        self.assertEqual(application.chosen_elective_subject, self.kannada)
        self.assertEqual(application.institution, self.institution)

    def test_public_lookup_returns_elective_languages(self):
        response = APIClient().get(f'/api/admissions/public/lookup/{self.institution.short_name}/')
        self.assertEqual(response.status_code, 200, response.data)
        elective_languages = response.data.get('elective_languages', {})
        self.assertIn(self.program.id, elective_languages)
        ids = {item['id'] for item in elective_languages[self.program.id]}
        self.assertIn(self.kannada.id, ids)
        self.assertIn(self.hindi.id, ids)
        self.assertNotIn(self.english.id, ids)

    def test_enroll_auto_creates_approved_elective(self):
        response = self.post_apply(self.valid_payload)
        self.assertEqual(response.status_code, 201, response.data)
        set_current_institution(self.institution)
        application = AdmissionApplication.objects.get(application_number=response.data['application_number'])

        application.status = 'accepted'
        application.save()

        from student.services import EnrollmentService
        student = EnrollmentService().convert_application_to_student(application)

        from enrollment.models import ElectiveSelection
        selection = ElectiveSelection.objects.get(student=student)
        self.assertTrue(selection.is_approved)
        self.assertEqual(selection.chosen_elective_subject, self.kannada)
        self.assertEqual(selection.course_year, self.course_year)

        registration = StudentSubjectRegistration.objects.get(
            student=student, course_subject=self.kannada
        )
        self.assertEqual(registration.status, 'registered')

        # The chosen language appears in the student's My Subjects as approved.
        client = auth_client(student.user)
        subjects_response = client.get('/api/student/my-subjects/')
        self.assertEqual(subjects_response.status_code, 200, subjects_response.data)
        subject_names = {item['subject_name'] for item in subjects_response.data}
        self.assertIn('Kannada', subject_names)
        kannada_item = next(
            item for item in subjects_response.data if item['subject_name'] == 'Kannada'
        )
        self.assertEqual(kannada_item['status'], 'approved')
