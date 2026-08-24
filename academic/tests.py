from django.test import TestCase
import io

from openpyxl import Workbook
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section, SubjectMaster, CourseSubject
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
        cs = CourseSubject.objects.get(course_year__year_number=1)
        self.assertEqual(cs.course_year, self.course_year)
        self.assertEqual(cs.subject, self.subject)
        self.assertTrue(cs.is_elective)
        self.assertEqual(cs.lecture_hours_per_week, 4)

    def test_import_mirrors_to_year2(self):
        CourseYear.objects.create(program=self.program, year_number=2, name='Year II')
        client = auth_client(self.super_admin)
        buf = _make_xlsx(
            ["Program Code", "Year Number", "Subject Code", "Elective", "Practical",
             "Lecture Hours Per Week", "Practical Hours Per Week"],
            [["PCMB", 1, "ENG", "yes", "no", 4, 0]],
        )
        response = client.post('/api/academic/course-subjects/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        y1 = CourseSubject.objects.get(course_year__year_number=1)
        y2 = CourseSubject.objects.get(course_year__year_number=2)
        for cs in (y1, y2):
            self.assertEqual(cs.subject, self.subject)
            self.assertTrue(cs.is_elective)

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


class SectionSeatLimitTests(TestCase):
    """
    Year-1 section capacity cannot exceed the program's open admission cycle
    total seats, and a cycle's total seats cannot drop below the Year-1
    section capacity already allocated.
    """

    def setUp(self):
        from admissions.models import AdmissionCycle

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Seat College', short_name='SC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@seat.com', role=self.super_admin_role,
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

        self.cycle = AdmissionCycle.objects.create(
            name='PCMB Admissions 2026-27', academic_year=self.academic_year,
            program=self.program, start_date='2026-05-01', end_date='2026-08-31',
            status='active', total_seats=60, institution=self.institution,
            created_by=self.super_admin
        )

        # Section A already holds 40 of the 60 cycle seats
        self.section_a = Section.objects.create(
            course_year=self.year1, name='A', capacity=40, institution=self.institution
        )

    def _create(self, **overrides):
        payload = {'course_year': self.year1.id, 'name': 'B', 'capacity': 20}
        payload.update(overrides)
        return auth_client(self.super_admin).post(
            '/api/academic/sections/', payload, format='json'
        )

    def test_create_exceeding_cycle_seats_rejected(self):
        # 40 (existing) + 30 (new) = 70 > 60
        response = self._create(capacity=30)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('capacity', response.data)
        self.assertIn('exceed', str(response.data['capacity']))
        self.assertEqual(
            Section.objects.filter(course_year=self.year1).count(), 1
        )

    def test_create_within_cycle_seats_allowed(self):
        # 40 + 20 = 60 = exactly the cycle limit
        response = self._create(capacity=20)
        self.assertEqual(response.status_code, 201, response.data)

    def test_update_increasing_beyond_limit_rejected(self):
        # Total at the limit: A=40 + B=20 = 60. Raising A to 41 -> 61 > 60.
        self._create(capacity=20)
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/academic/sections/{self.section_a.id}/',
            {'capacity': 41}, format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('capacity', response.data)

    def test_update_reducing_capacity_always_allowed(self):
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/academic/sections/{self.section_a.id}/',
            {'capacity': 10}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)

    def test_inactive_sections_excluded_from_allocation(self):
        # Deactivate A, then B can use the full 60
        Section.objects.filter(pk=self.section_a.id).update(is_active=False)
        response = self._create(capacity=60)
        self.assertEqual(response.status_code, 201, response.data)

    def test_year2_sections_unrestricted(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/academic/sections/', {
            'course_year': self.year2.id, 'name': 'A', 'capacity': 120
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)

    def test_no_open_cycle_allows_any_capacity(self):
        from admissions.models import AdmissionCycle

        AdmissionCycle.objects.filter(pk=self.cycle.id).update(status='closed')
        response = self._create(capacity=100)
        self.assertEqual(response.status_code, 201, response.data)

    def test_cycle_total_seats_cannot_drop_below_allocated(self):
        from admissions.models import AdmissionCycle
        from django.core.exceptions import ValidationError

        # Allocated Year-1 capacity is 40 (Section A)
        cycle = AdmissionCycle.objects.get(pk=self.cycle.id)
        cycle.total_seats = 30
        with self.assertRaises(ValidationError) as ctx:
            cycle.full_clean()
        self.assertIn('cannot be less than', str(ctx.exception))

        # Equal to allocation is fine
        cycle.total_seats = 40
        cycle.full_clean()

    def test_cycle_update_api_rejects_seats_below_allocation(self):
        # Section A allocates 40 Year-1 seats; lowering the cycle to 30 -> 400
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/admissions/cycles/{self.cycle.id}/',
            {'total_seats': 30}, format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('total_seats', response.data)

        # 40 (equal to allocation) is accepted
        response = client.patch(
            f'/api/admissions/cycles/{self.cycle.id}/',
            {'total_seats': 40}, format='json'
        )
        self.assertEqual(response.status_code, 200, response.data)
