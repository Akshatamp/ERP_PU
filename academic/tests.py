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
        CourseYear.objects.create(program=self.program, year_number=2, name='Year II', academic_year=self.academic_year)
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

    def test_previous_academic_year_sections_do_not_count(self):
        # Seats allocated to a PREVIOUS year's intake must not consume the
        # CURRENT cycle's 60 seats. Move the fixture's 40-seat allocation to
        # the 2025-26 Year-1, then 30 new seats must fit in 2026-27.
        self.section_a.delete()

        old_ay = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31'
        )
        old_year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=old_ay
        )
        Section.objects.create(
            course_year=old_year1, name='A', capacity=40, institution=self.institution
        )

        response = self._create(capacity=30)
        self.assertEqual(response.status_code, 201, response.data)

        # The same 30 still exceeds the limit when charged against the same year
        Section.objects.filter(course_year__academic_year=old_ay, course_year__program=self.program).update(
            course_year=self.year1
        )
        moved_to_current_ay = self._create(capacity=30)
        self.assertEqual(moved_to_current_ay.status_code, 400, moved_to_current_ay.data)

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


class ScopedDropdownTests(TestCase):
    """
    Program/Department/AcademicYear dropdowns used by the Attendance and Timetable
    pages must be scoped per institution, and the Program list must stay populated
    even when a program has no CourseYear for the selected academic year.
    """

    def setUp(self):
        from academic.models import CourseYear

        set_allow_all(True)
        self.inst_a = Institution.objects.create(name='Inst A', short_name='A')
        self.inst_b = Institution.objects.create(name='Inst B', short_name='B')

        # Institution A data
        set_current_institution(self.inst_a)
        self.role = Role.objects.create(name='admin_staff', hierarchy_level=3)
        self.user_a = CustomUser.objects.create(
            username='a_admin', email='a@a.com', role=self.role,
            institution=self.inst_a, first_name='A', last_name='Admin'
        )
        self.ay_a = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.dept_a = Department.objects.create(code='DA', name='Dept A', short_name='DA')
        self.prog_with_cy = Program.objects.create(
            department=self.dept_a, code='WA', name='With CY', short_name='WA'
        )
        self.prog_no_cy = Program.objects.create(
            department=self.dept_a, code='NA', name='No CY', short_name='NA'
        )
        CourseYear.objects.create(
            program=self.prog_with_cy, year_number=1, name='Year I', academic_year=self.ay_a
        )
        # An academic year with no course_years attached - used to test the fallback
        self.ay_x = AcademicYear.objects.create(
            year='2099', start_date='2099-06-01', end_date='2100-03-31', is_current=False
        )

        # Institution B data
        set_current_institution(self.inst_b)
        self.ay_b = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.dept_b = Department.objects.create(code='DB', name='Dept B', short_name='DB')
        self.prog_b = Program.objects.create(
            department=self.dept_b, code='PB', name='ProgB', short_name='PB'
        )
        CourseYear.objects.create(
            program=self.prog_b, year_number=1, name='Year I', academic_year=self.ay_b
        )

    def test_academic_years_scoped_to_institution(self):
        client = auth_client(self.user_a)
        resp = client.get('/api/academic/academic-years/')
        ay_ids = [a['id'] for a in resp.json()['results']]
        self.assertIn(self.ay_a.id, ay_ids)
        self.assertNotIn(self.ay_b.id, ay_ids)

    def test_departments_scoped_to_institution(self):
        client = auth_client(self.user_a)
        resp = client.get('/api/academic/departments/')
        dept_ids = [d['id'] for d in resp.json()['results']]
        self.assertIn(self.dept_a.id, dept_ids)
        self.assertNotIn(self.dept_b.id, dept_ids)

    def test_programs_scoped_by_year_when_course_years_exist(self):
        # When at least one program in the department has a CourseYear for the
        # selected year, the list is narrowed to those programs (intent preserved).
        client = auth_client(self.user_a)
        url = f'/api/academic/programs/?academic_year={self.ay_a.id}&department={self.dept_a.id}'
        ids = [p['id'] for p in resp_programs(client, url)]
        self.assertIn(self.prog_with_cy.id, ids)
        self.assertNotIn(self.prog_no_cy.id, ids)

    def test_programs_fallback_returns_all_dept_programs_when_no_course_year(self):
        # When no program in the department has a CourseYear for the selected
        # year, fall back to all department programs so the dropdown isn't empty
        # (this also surfaces programs that simply lack a course_year linkage).
        client = auth_client(self.user_a)
        url = f'/api/academic/programs/?academic_year={self.ay_x.id}&department={self.dept_a.id}'
        ids = [p['id'] for p in resp_programs(client, url)]
        self.assertIn(self.prog_with_cy.id, ids)
        self.assertIn(self.prog_no_cy.id, ids)


def resp_programs(client, url):
    return client.get(url).json()['results']


class AcademicYearNormalizationTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Norm College', short_name='NC')
        set_current_institution(self.institution)
        self.role = Role.objects.create(name='admin_staff', hierarchy_level=2)
        self.user = CustomUser.objects.create(
            username='norm_admin', email='norm@norm.com', role=self.role,
            institution=self.institution, first_name='Norm', last_name='Admin'
        )

    def test_label_normalized_on_save(self):
        ay = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31'
        )
        self.assertEqual(ay.year, '2026-2027')

    def test_duplicate_create_rejected(self):
        client = auth_client(self.user)
        AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31'
        )
        resp = client.post('/api/academic/academic-years/', {
            'year': '2026-2027',
            'start_date': '2026-06-01',
            'end_date': '2027-03-31',
            'status': 'active',
        }, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('already exists', resp.json()['year'][0])

    def test_duplicate_label_allowed_across_institutions(self):
        other = Institution.objects.create(name='Other College', short_name='OC')
        set_current_institution(other)
        AcademicYear.objects.create(
            year='2026-2027', start_date='2026-06-01', end_date='2027-03-31'
        )
        set_current_institution(self.institution)
        client = auth_client(self.user)
        resp = client.post('/api/academic/academic-years/', {
            'year': '2026-27',
            'start_date': '2026-06-01',
            'end_date': '2027-03-31',
            'status': 'active',
        }, format='json')
        self.assertEqual(resp.status_code, 201)