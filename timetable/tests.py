from django.test import TestCase
import io

from openpyxl import Workbook
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject, FacultySubjectAllocation
)
from timetable.models import Classroom, TimeSlot, TimetableEntry

TIMETABLE_HEADERS = [
    "Program Code", "Year Number", "Section Name", "Faculty Email", "Subject Code",
    "Day", "Slot Number", "Classroom", "Laboratory", "Academic Year", "Published",
]


def _make_timetable_xlsx(rows):
    wb = Workbook()
    ws = wb.active
    ws.append(TIMETABLE_HEADERS)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    buf.name = 'timetable.xlsx'
    return buf


def _tt_row(program='PCMB', year=1, section='A', faculty_email=None, subject='ENG',
            day='monday', slot=1, classroom='R101', lab='', academic_year='2025-26', published=''):
    return [program, year, section, faculty_email or '', subject, day, slot,
            classroom, lab, academic_year, published]


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class TimetableImportTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Import College', short_name='IC')
        set_current_institution(self.institution)

        roles = ['super_admin', 'platform_admin', 'hod', 'faculty']
        self.roles = {}
        for idx, name in enumerate(roles, start=1):
            self.roles[name] = Role.objects.create(name=name, hierarchy_level=idx)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@import.com', role=self.roles['super_admin'],
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.faculty = CustomUser.objects.create(
            username='fac', email='fac@import.com', role=self.roles['faculty'],
            institution=self.institution, first_name='Fac', last_name='One'
        )
        self.hod = CustomUser.objects.create(
            username='hod', email='hod@import.com', role=self.roles['hod'],
            institution=self.institution, first_name='HOD', last_name='One'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31', is_current=True
        )
        self.sci = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.sci.hod = self.hod
        self.sci.save()
        self.art = Department.objects.create(code='ART', name='Arts', short_name='ART')

        self.program = Program.objects.create(department=self.sci, code='PCMB', name='PCMB', short_name='PCMB')
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        self.other_program = Program.objects.create(department=self.art, code='HEB', name='HEBA', short_name='HEBA')
        self.other_course_year = CourseYear.objects.create(
            program=self.other_program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        Section.objects.create(course_year=self.other_course_year, name='A')

        self.subject_master = SubjectMaster.objects.create(code='ENG', name='English')
        self.course_subject = CourseSubject.objects.create(
            course_year=self.course_year, subject=self.subject_master
        )
        self.allocation = FacultySubjectAllocation.objects.create(
            faculty=self.faculty,
            course_subject=self.course_subject,
            section=self.section,
            academic_year=self.academic_year,
            is_active=True,
        )
        self.classroom = Classroom.objects.create(room_number='R101', capacity=60)
        self.time_slot = TimeSlot.objects.create(
            slot_number=1, start_time='09:00', end_time='10:00'
        )

    def test_template_download(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/timetable/timetable-entries/import/template/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

    def test_preview_reports_missing_allocation(self):
        FacultySubjectAllocation.objects.filter(id=self.allocation.id).update(is_active=False)
        client = auth_client(self.super_admin)
        buf = _make_timetable_xlsx([_tt_row(faculty_email=self.faculty.email)])
        response = client.post('/api/timetable/timetable-entries/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn('No active faculty-subject allocation', response.data['errors'][0]['message'])
        self.assertEqual(TimetableEntry.objects.count(), 0)

    def test_import_creates_entry(self):
        client = auth_client(self.super_admin)
        buf = _make_timetable_xlsx([_tt_row(faculty_email=self.faculty.email, published='yes')])
        response = client.post('/api/timetable/timetable-entries/import/', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(response.data['errors'], [], response.data)
        entry = TimetableEntry.objects.get()
        self.assertEqual(entry.faculty, self.faculty)
        self.assertEqual(entry.classroom, self.classroom)
        self.assertEqual(entry.day, 'monday')
        self.assertTrue(entry.is_published)

    def test_hod_restricted_to_own_department(self):
        client = auth_client(self.hod)
        buf = _make_timetable_xlsx([_tt_row(program='HEB')])
        response = client.post('/api/timetable/timetable-entries/import/?preview=true', {'file': buf}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertEqual(len(response.data['errors']), 1)
        self.assertIn('only import timetable entries for your department', response.data['errors'][0]['message'])


class TimetableGridApiTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Grid College', short_name='GC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@grid.com', role=self.super_admin_role,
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
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        self.subject_master = SubjectMaster.objects.create(code='ENG', name='English')
        self.course_subject = CourseSubject.objects.create(
            course_year=self.course_year, subject=self.subject_master
        )
        self.classroom = Classroom.objects.create(room_number='R101', capacity=60)
        self.time_slot = TimeSlot.objects.create(
            slot_number=1, start_time='09:00', end_time='10:00'
        )
        self.entry = TimetableEntry.objects.create(
            course_year=self.course_year,
            section=self.section,
            faculty=self.super_admin,
            course_subject=self.course_subject,
            classroom=self.classroom,
            day='monday',
            time_slot=self.time_slot,
            academic_year=self.academic_year,
            is_published=True,
            institution=self.institution
        )

    def test_by_section_grid_includes_entry_id(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/timetable/timetable/by-section/', {
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id
        })
        self.assertEqual(response.status_code, 200, response.data)
        entries = response.data['monday']
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]['id'], self.entry.id)
        self.assertEqual(entries[0]['subject_code'], 'ENG')

    def test_by_faculty_grid_includes_entry_id(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/timetable/timetable/by-faculty/', {
            'faculty_id': self.super_admin.id,
            'academic_year_id': self.academic_year.id
        })
        self.assertEqual(response.status_code, 200, response.data)
        entries = response.data['monday']
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]['id'], self.entry.id)
        self.assertEqual(entries[0]['section'], 'A')
