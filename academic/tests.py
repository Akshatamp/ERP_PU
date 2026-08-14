from django.test import TestCase
import io

from openpyxl import Workbook
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, SubjectMaster, CourseSubject
)


def _make_xlsx(headers, rows):
    wb = Workbook()
    ws = wb.active
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    buf.name = 'import.xlsx'
    return buf


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class SubjectMasterImportTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Import College', short_name='IC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.admin_staff_role = Role.objects.create(name='admin_staff', hierarchy_level=2)
        self.hod_role = Role.objects.create(name='hod', hierarchy_level=3)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@import.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

    def test_template_download(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/academic/subject-masters/import/template/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    def test_template_download_via_token_query_param(self):
        from rest_framework_simplejwt.tokens import RefreshToken
        token = str(RefreshToken.for_user(self.super_admin).access_token)
        response = self.client.get(
            '/api/academic/subject-masters/import/template/?token=' + token
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        self.assertIn('attachment', response.get('Content-Disposition', ''))
        self.assertGreater(len(response.content), 0)

    def test_import_creates_subjects(self):
        client = auth_client(self.super_admin)
        buf = _make_xlsx(
            ["Code", "Name", "Short Name", "Description", "Credit", "Subject Type", "Active"],
            [
                ["ENG", "English", "ENG", "Language", 2, "theory", "yes"],
                ["PHY", "Physics", "PHY", "", 3, "theory", ""],
            ],
        )
        response = client.post('/api/academic/subject-masters/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 2, response.data)
        self.assertEqual(response.data['errors'], [], response.data)
        self.assertEqual(SubjectMaster.objects.count(), 2)

    def test_import_skips_existing_code(self):
        SubjectMaster.objects.create(code='ENG', name='English')
        client = auth_client(self.super_admin)
        buf = _make_xlsx(
            ["Code", "Name", "Short Name", "Description", "Credit", "Subject Type", "Active"],
            [["ENG", "English", "ENG", "", 2, "theory", "yes"]],
        )
        response = client.post('/api/academic/subject-masters/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertEqual(response.data['skipped'], 1, response.data)
        self.assertEqual(SubjectMaster.objects.count(), 1)

    def test_import_reports_missing_name(self):
        client = auth_client(self.super_admin)
        buf = _make_xlsx(
            ["Code", "Name", "Short Name", "Description", "Credit", "Subject Type", "Active"],
            [["ENG", "", "ENG", "", 2, "theory", "yes"]],
        )
        response = client.post('/api/academic/subject-masters/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn('Name is required', response.data['errors'][0]['message'])
        self.assertEqual(SubjectMaster.objects.count(), 0)

    def test_hod_can_import(self):
        hod = CustomUser.objects.create(
            username='hod', email='hod@import.com', role=self.hod_role,
            institution=self.institution, first_name='HOD', last_name='One'
        )
        client = auth_client(hod)
        buf = _make_xlsx(
            ["Code", "Name", "Short Name", "Description", "Credit", "Subject Type", "Active"],
            [["CHE", "Chemistry", "CHE", "", 3, "theory", "yes"]],
        )
        response = client.post('/api/academic/subject-masters/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)


class SubjectMasterUniquenessTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.impulse = Institution.objects.create(name='Impulse', short_name='IMP')
        self.mahesh = Institution.objects.create(name='Mahesh PU College', short_name='MAH')

        self.impulse_admin = CustomUser.objects.create(
            username='imp', email='imp@test.com', role=self.role,
            institution=self.impulse, first_name='I', last_name='Admin'
        )
        self.mahesh_admin = CustomUser.objects.create(
            username='mah', email='mah@test.com', role=self.role,
            institution=self.mahesh, first_name='M', last_name='Admin'
        )

    def test_same_subject_code_allowed_across_institutions(self):
        set_current_institution(self.impulse)
        SubjectMaster.objects.create(code='ENG', name='English')

        client = auth_client(self.mahesh_admin)
        response = client.post('/api/academic/subject-masters/', {
            'code': 'ENG', 'name': 'English', 'short_name': 'ENG'
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)

        self.assertEqual(SubjectMaster._base_manager.filter(code='ENG').count(), 2)

    def test_duplicate_subject_code_rejected_within_same_institution(self):
        set_current_institution(self.impulse)
        SubjectMaster.objects.create(code='ENG', name='English')

        client = auth_client(self.impulse_admin)
        response = client.post('/api/academic/subject-masters/', {
            'code': 'ENG', 'name': 'English', 'short_name': 'ENG'
        }, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('code', response.data)
        self.assertEqual(SubjectMaster.objects.filter(code='ENG').count(), 1)


class CourseSubjectImportTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Import College', short_name='IC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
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
        self.subject = SubjectMaster.objects.create(code='ENG', name='English')

    def test_import_links_course_subject(self):
        client = auth_client(self.super_admin)
        buf = _make_xlsx(
            ["Program Code", "Year Number", "Subject Code", "Elective", "Practical",
             "Lecture Hours Per Week", "Practical Hours Per Week"],
            [["PCMB", 1, "ENG", "yes", "no", 4, 0]],
        )
        response = client.post('/api/academic/course-subjects/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        cs = CourseSubject.objects.get()
        self.assertEqual(cs.course_year, self.course_year)
        self.assertEqual(cs.subject, self.subject)
        self.assertTrue(cs.is_elective)
        self.assertEqual(cs.lecture_hours_per_week, 4)

    def test_import_errors_when_subject_missing(self):
        client = auth_client(self.super_admin)
        buf = _make_xlsx(
            ["Program Code", "Year Number", "Subject Code", "Elective", "Practical",
             "Lecture Hours Per Week", "Practical Hours Per Week"],
            [["PCMB", 1, "XXX", "no", "no", 3, 0]],
        )
        response = client.post('/api/academic/course-subjects/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn("Subject 'XXX' not found", response.data['errors'][0]['message'])
        self.assertEqual(CourseSubject.objects.count(), 0)

    def test_import_skips_existing_link(self):
        CourseSubject.objects.create(course_year=self.course_year, subject=self.subject)
        client = auth_client(self.super_admin)
        buf = _make_xlsx(
            ["Program Code", "Year Number", "Subject Code", "Elective", "Practical",
             "Lecture Hours Per Week", "Practical Hours Per Week"],
            [["PCMB", 1, "ENG", "no", "no", 3, 0]],
        )
        response = client.post('/api/academic/course-subjects/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['skipped'], 1, response.data)
        self.assertEqual(CourseSubject.objects.count(), 1)
