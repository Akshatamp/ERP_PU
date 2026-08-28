from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject, FacultySubjectAllocation
)


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class FacultySubjectAllocationListTests(TestCase):
    """
    Regression guard: the allocations list endpoint feeds the Mark Attendance
    subject dropdown (and several other pages). A declared-but-unlisted
    serializer field previously made every GET return 500 with
    "The field 'course_subject_is_elective' ... has not been included in the
    'fields' option".
    """

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Alloc College', short_name='ALC')
        set_current_institution(self.institution)

        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)
        self.faculty = CustomUser.objects.create(
            username='alloc_faculty', email='alloc_faculty@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Hindi', last_name='Teacher'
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
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        hindi_master = SubjectMaster.objects.create(code='01', name='Hindi')
        self.hindi = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )
        FacultySubjectAllocation.objects.create(
            faculty=self.faculty, course_subject=self.hindi, section=self.section,
            academic_year=self.academic_year, is_active=True, allocated_by=self.faculty,
            institution=self.institution
        )

    def test_list_allocations_returns_200_with_elective_flag(self):
        client = auth_client(self.faculty)
        response = client.get('/api/academic/faculty-subject-allocations/', {
            'section': self.section.id,
            'is_active': 'true',
            'page_size': 100,
        })
        self.assertEqual(response.status_code, 200, response.data)

        results = response.data['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['course_subject_code'], '01')
        self.assertEqual(results[0]['course_subject_name'], 'Hindi')
        self.assertTrue(results[0]['course_subject_is_elective'])
