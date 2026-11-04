from django.test import TestCase, TransactionTestCase, override_settings
import io
import os
import shutil
import tempfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject, FacultySubjectAllocation
)
from student.models import Student
from timetable.models import Classroom, TimeSlot, TimetableEntry, TimetableImportBatch

TIMETABLE_HEADERS = [
    "Program Code", "Year Number", "Section Name", "Faculty Email", "Subject Code",
    "Day", "Slot Number", "Classroom", "Laboratory", "Academic Year", "Published",
]

ATTACHMENT_MEDIA_ROOT = tempfile.mkdtemp(prefix='timetable-import-tests-')

IMPORT_URL = '/api/timetable/timetable-entries/import/'
BATCHES_URL = '/api/timetable/timetable-entries/import/batches/'
BY_SECTION_URL = '/api/timetable/timetable/by-section/'
BY_FACULTY_URL = '/api/timetable/timetable/by-faculty/'


def image_file(name='circular.png', content_type='image/png'):
    return SimpleUploadedFile(name, b'\x89PNG\r\n\x1a\n' + b'0' * 32, content_type=content_type)


def pdf_file(name='circular.pdf'):
    return SimpleUploadedFile(name, b'%PDF-1.4 test document', content_type='application/pdf')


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
        # The request clears the institution context on exit, so restore it
        # before reading through the institution-scoped manager.
        set_current_institution(self.institution)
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


@override_settings(MEDIA_ROOT=ATTACHMENT_MEDIA_ROOT)
class TimetableImportAttachmentTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Attach College', short_name='ATC')
        set_current_institution(self.institution)

        roles = ['super_admin', 'platform_admin', 'hod', 'faculty', 'student']
        self.roles = {}
        for idx, name in enumerate(roles, start=1):
            self.roles[name] = Role.objects.create(name=name, hierarchy_level=idx)

        self.super_admin = CustomUser.objects.create(
            username='att_super', email='att_super@import.com', role=self.roles['super_admin'],
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.faculty = CustomUser.objects.create(
            username='att_fac', email='att_fac@import.com', role=self.roles['faculty'],
            institution=self.institution, first_name='Fac', last_name='One'
        )
        self.other_faculty = CustomUser.objects.create(
            username='att_fac2', email='att_fac2@import.com', role=self.roles['faculty'],
            institution=self.institution, first_name='Fac', last_name='Two'
        )
        self.student_user = CustomUser.objects.create(
            username='att_stu', email='att_stu@import.com', role=self.roles['student'],
            institution=self.institution, first_name='Stu', last_name='Dent'
        )
        self.outside_student_user = CustomUser.objects.create(
            username='att_stu2', email='att_stu2@import.com', role=self.roles['student'],
            institution=self.institution, first_name='Other', last_name='Student'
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
        self.other_section = Section.objects.create(course_year=self.course_year, name='B')

        self.subject_master = SubjectMaster.objects.create(code='ENG', name='English')
        self.course_subject = CourseSubject.objects.create(
            course_year=self.course_year, subject=self.subject_master
        )
        self.allocation = FacultySubjectAllocation.objects.create(
            faculty=self.faculty, course_subject=self.course_subject, section=self.section,
            academic_year=self.academic_year, is_active=True,
        )
        self.classroom = Classroom.objects.create(room_number='R101', capacity=60)
        self.time_slot = TimeSlot.objects.create(slot_number=1, start_time='09:00', end_time='10:00')

        self.student = Student.objects.create(
            user=self.student_user, student_id='S1', department=self.department, program=self.program,
            current_year=self.course_year, current_section=self.section,
            admission_type='regular', date_of_birth='2007-01-01', gender='male',
        )
        self.outside_student = Student.objects.create(
            user=self.outside_student_user, student_id='S2', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.other_section,
            admission_type='regular', date_of_birth='2007-02-02', gender='female',
        )

        self.addCleanup(shutil.rmtree, ATTACHMENT_MEDIA_ROOT, True)

    def api(self, method, url, user, **kwargs):
        """Issue a request and restore the institution context it clears.

        InstitutionAwareJWTAuthentication resets the current institution when the
        request ends, so any read through an institution-scoped manager has to
        re-establish it first.
        """
        set_current_institution(self.institution)
        response = getattr(auth_client(user), method)(url, **kwargs)
        set_current_institution(self.institution)
        return response

    def workbook(self, **kwargs):
        return _make_timetable_xlsx([_tt_row(faculty_email=self.faculty.email, **kwargs)])

    def commit(self, user=None, **files):
        payload = {'file': self.workbook(published='yes')}
        payload.update(files)
        return self.api('post', IMPORT_URL, user or self.super_admin, data=payload, format='multipart')

    def stored_path(self, batch, field):
        return os.path.join(ATTACHMENT_MEDIA_ROOT, batch.image.name if field == 'image' else batch.pdf.name)

    def test_commit_stores_image_and_pdf_on_a_batch(self):
        response = self.commit(image=image_file(), pdf=pdf_file())
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertIsNotNone(response.data.get('batch_id'))
        self.assertIs(response.data.get('attachment_stored'), True)

        batch = TimetableImportBatch.objects.get()
        self.assertEqual(batch.academic_year, self.academic_year)
        self.assertEqual(list(batch.sections.all()), [self.section])
        self.assertEqual(batch.source_filename, 'timetable.xlsx')
        self.assertEqual(batch.created_count, 1)
        self.assertEqual(batch.total_rows, 1)
        self.assertEqual(batch.created_by, self.super_admin)
        self.assertTrue(batch.has_image)
        self.assertTrue(batch.has_pdf)
        self.assertTrue(os.path.exists(self.stored_path(batch, 'image')))
        self.assertTrue(os.path.exists(self.stored_path(batch, 'pdf')))

    def test_preview_stores_nothing(self):
        response = self.api('post', IMPORT_URL + '?preview=true', self.super_admin, data={
            'file': self.workbook(), 'image': image_file(), 'pdf': pdf_file(),
        }, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertNotIn('batch_id', response.data)
        self.assertEqual(TimetableImportBatch.objects.count(), 0)
        self.assertEqual(TimetableEntry.objects.count(), 0)

    def test_rejected_extension_is_reported_on_preview(self):
        response = self.api('post', IMPORT_URL + '?preview=true', self.super_admin, data={
            'file': self.workbook(), 'image': pdf_file(name='notanimage.pdf'),
        }, format='multipart')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Unsupported image extension', response.data['detail'])
        self.assertEqual(response.data['attachment_errors'][0]['field'], 'image')
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_pdf_field_rejects_non_pdf(self):
        response = self.api('post', IMPORT_URL + '?preview=true', self.super_admin, data={
            'file': self.workbook(), 'pdf': image_file(name='notapdf.png'),
        }, format='multipart')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Unsupported PDF extension', response.data['detail'])

    def test_oversize_attachment_is_rejected(self):
        big = SimpleUploadedFile('huge.png', b'0' * (TimetableImportBatch.MAX_ATTACHMENT_BYTES + 1),
                                 content_type='image/png')
        response = self.api('post', IMPORT_URL + '?preview=true', self.super_admin, data={
            'file': self.workbook(), 'image': big,
        }, format='multipart')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('10MB', response.data['detail'])

    def test_image_only_commit_is_allowed(self):
        response = self.commit(image=image_file())
        self.assertEqual(response.status_code, 200, response.data)
        batch = TimetableImportBatch.objects.get()
        self.assertTrue(batch.has_image)
        self.assertFalse(batch.has_pdf)

    def test_no_attachment_creates_no_batch(self):
        response = self.commit()
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotIn('batch_id', response.data)
        self.assertNotIn('attachment_stored', response.data)
        self.assertEqual(TimetableImportBatch.objects.count(), 0)
        self.assertEqual(TimetableEntry.objects.count(), 1)

    def test_rows_that_all_fail_create_no_batch(self):
        FacultySubjectAllocation.objects.filter(id=self.allocation.id).update(is_active=False)
        response = self.commit(image=image_file())
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertEqual(TimetableImportBatch.objects.count(), 0)
        # The image cannot be shown anywhere without a section, so the
        # response must say it was not stored instead of passing silently.
        self.assertIs(response.data.get('attachment_stored'), False)

    def test_hod_outside_department_creates_no_batch(self):
        self.allocation.delete()
        arts = Department.objects.create(code='ART', name='Arts', short_name='ART')
        arts_program = Program.objects.create(department=arts, code='HEB', name='HEBA', short_name='HEBA')
        arts_year = CourseYear.objects.create(
            program=arts_program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        arts_section = Section.objects.create(course_year=arts_year, name='A')
        arts_subject = CourseSubject.objects.create(course_year=arts_year, subject=self.subject_master)
        FacultySubjectAllocation.objects.create(
            faculty=self.faculty, course_subject=arts_subject, section=arts_section,
            academic_year=self.academic_year, is_active=True,
        )
        hod = CustomUser.objects.create(
            username='att_hod', email='att_hod@import.com', role=self.roles['hod'],
            institution=self.institution, first_name='HOD', last_name='One',
        )
        self.department.hod = hod
        self.department.save()

        response = self.api('post', IMPORT_URL, hod, data={
            'file': _make_timetable_xlsx([_tt_row(program='HEB', faculty_email=self.faculty.email)]),
            'image': image_file(),
        }, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertIn('only import timetable entries for your department',
                      response.data['errors'][0]['message'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_batch_list_is_scoped_to_section_and_year(self):
        self.commit(image=image_file())
        response = self.api('get', BATCHES_URL, self.super_admin, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data), 1)
        row = response.data[0]
        self.assertTrue(row['has_image'])
        self.assertFalse(row['has_pdf'])
        self.assertEqual(row['section_names'], ['A'])
        self.assertEqual(row['academic_year_label'], '2025-2026')
        self.assertEqual(row['created_count'], 1)
        self.assertIn(f'/batches/{row["id"]}/image/', row['image_url'])
        self.assertIsNone(row['pdf_url'])

        missing = self.api('get', BATCHES_URL, self.super_admin, data={
            'section_id': self.other_section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(missing.status_code, 200, missing.data)
        self.assertEqual(missing.data, [])

    def test_by_section_timetable_carries_attachments(self):
        self.commit(image=image_file(), pdf=pdf_file())
        response = self.api('get', BY_SECTION_URL, self.super_admin, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['attachments']), 1)
        attachment = response.data['attachments'][0]
        self.assertTrue(attachment['has_image'])
        self.assertTrue(attachment['has_pdf'])
        # Trimmed projection: no admin-only fields leak to the view page
        self.assertNotIn('created_count', attachment)
        self.assertNotIn('created_by', attachment)
        self.assertNotIn('sections', attachment)
        self.assertEqual(len(response.data['monday']), 1)

    def test_by_section_without_attachments_returns_empty_list(self):
        self.commit()
        response = self.api('get', BY_SECTION_URL, self.super_admin, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['attachments'], [])

    def test_by_section_returns_attachments_when_the_viewer_year_differs(self):
        # The requested year is whatever the viewer's dropdown or profile
        # says, and it can disagree with the section's own year (a profile
        # rolled forward to the current year while the section was not).
        # The section is the year-precise key, so the documents must still
        # come back rather than the card silently hiding.
        self.commit(image=image_file())
        other_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        response = self.api('get', BY_SECTION_URL, self.super_admin, data={
            'section_id': self.section.id,
            'academic_year_id': other_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['attachments']), 1)
        self.assertTrue(response.data['attachments'][0]['has_image'])

    def test_student_still_receives_attachments_when_their_profile_year_differs(self):
        self.commit(image=image_file())
        other_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        response = self.api('get', BY_SECTION_URL, self.student_user, data={
            'section_id': self.section.id,
            'academic_year_id': other_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['attachments']), 1)

    def test_batch_list_filters_by_section_alone(self):
        self.commit(image=image_file())
        response = self.api('get', BATCHES_URL, self.super_admin,
                            data={'section_id': self.section.id})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data), 1)

        missing = self.api('get', BATCHES_URL, self.super_admin,
                           data={'section_id': self.other_section.id})
        self.assertEqual(missing.status_code, 200, missing.data)
        self.assertEqual(missing.data, [])

    def test_faculty_view_carries_attachments_for_the_chosen_section(self):
        self.commit(image=image_file())
        response = self.api('get', BY_FACULTY_URL, self.faculty, data={
            'faculty_id': self.faculty.id,
            'academic_year_id': self.academic_year.id,
            'section_id': self.section.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['attachments']), 1)
        self.assertTrue(response.data['attachments'][0]['has_image'])

    def test_faculty_view_has_no_attachments_without_a_section(self):
        # A faculty timetable spans every section they teach, so with no section
        # named there is no single set of documents that would be right to show.
        self.commit(image=image_file())
        response = self.api('get', BY_FACULTY_URL, self.faculty, data={
            'faculty_id': self.faculty.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['attachments'], [])

    def test_faculty_view_ignores_attachments_for_an_unrelated_section(self):
        self.commit(image=image_file())
        response = self.api('get', BY_FACULTY_URL, self.faculty, data={
            'faculty_id': self.faculty.id,
            'academic_year_id': self.academic_year.id,
            'section_id': self.other_section.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['attachments'], [])

    def test_student_still_receives_own_section_attachment_metadata(self):
        self.commit(image=image_file())
        response = self.api('get', BY_SECTION_URL, self.student_user, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['attachments']), 1)

    def test_student_does_not_receive_another_sections_attachment_metadata(self):
        # The batch list and file endpoints both hold a student to their own
        # section, so by-section must not hand out another section's documents
        # as a side effect. The published grid itself stays as it was.
        self.commit(image=image_file())
        response = self.api('get', BY_SECTION_URL, self.outside_student_user, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['attachments'], [])
        # The grid itself is untouched: the response still carries the full day
        # structure, simply with no entries this student is entitled to.
        self.assertIn('monday', response.data)
        self.assertEqual(response.data['monday'], [])

    def test_staff_are_not_held_to_the_student_section_rule(self):
        self.commit(image=image_file())
        response = self.api('get', BY_SECTION_URL, self.faculty, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['attachments']), 1)

    def test_file_view_streams_the_attachment(self):
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.super_admin)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'%PDF-1.4 test document')
        self.assertEqual(response['Content-Type'], 'application/pdf')

    def test_file_view_download_mode_sets_attachment_disposition(self):
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.super_admin,
                            data={'download': '1'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment;', response['Content-Disposition'])
        self.assertIn('filename=', response['Content-Disposition'])

    def test_file_view_streams_inline_without_the_download_flag(self):
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.super_admin)
        self.assertTrue(response['Content-Disposition'].startswith('inline;'))

    def test_file_view_accepts_the_token_from_the_query_string(self):
        # The download link is a plain navigation, so it cannot carry an
        # Authorization header; the endpoint has to read the token from ?token=
        # the way the import template endpoint does.
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        token = str(RefreshToken.for_user(self.super_admin).access_token)
        client = APIClient()
        response = client.get(f'{BATCHES_URL}{batch.id}/pdf/?token={token}&download=1')
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment;', response['Content-Disposition'])

    def test_token_in_the_query_string_does_not_bypass_the_section_check(self):
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        token = str(RefreshToken.for_user(self.outside_student_user).access_token)
        client = APIClient()
        response = client.get(
            f'{BATCHES_URL}{batch.id}/pdf/?token={token}&download=1&section_id={self.section.id}'
        )
        self.assertEqual(response.status_code, 403)

    def test_file_view_rejects_unknown_kind(self):
        self.commit(image=image_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/spreadsheet/', self.super_admin)
        self.assertEqual(response.status_code, 404)

    def test_file_view_404_when_that_attachment_is_absent(self):
        self.commit(image=image_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.super_admin)
        self.assertEqual(response.status_code, 404)

    def test_student_can_open_attachment_for_own_section(self):
        self.commit(image=image_file(), pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.student_user,
                            data={'section_id': self.section.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'%PDF-1.4 test document')

    def test_student_cannot_open_attachment_for_another_section(self):
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.outside_student_user,
                            data={'section_id': self.section.id})
        self.assertEqual(response.status_code, 403)

    def test_non_staff_file_view_requires_a_section(self):
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.student_user)
        self.assertEqual(response.status_code, 403)

    def test_faculty_file_view_requires_a_covered_section(self):
        self.commit(pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        denied = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.faculty,
                          data={'section_id': self.other_section.id})
        self.assertEqual(denied.status_code, 403)
        allowed = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.faculty,
                           data={'section_id': self.section.id})
        self.assertEqual(allowed.status_code, 200)

    def test_student_list_only_shows_own_section(self):
        self.commit(image=image_file())
        response = self.api('get', BATCHES_URL, self.student_user, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data), 1)
        self.assertNotIn('created_count', response.data[0])

        denied = self.api('get', BATCHES_URL, self.outside_student_user, data={
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(denied.status_code, 403)

    def test_anonymous_access_is_denied(self):
        self.commit(image=image_file())
        batch = TimetableImportBatch.objects.get()
        anon = APIClient()
        self.assertEqual(anon.get(BATCHES_URL).status_code, 401)
        self.assertEqual(anon.get(f'{BATCHES_URL}{batch.id}/image/').status_code, 401)
        self.assertEqual(anon.delete(f'{BATCHES_URL}{batch.id}/').status_code, 401)

    def test_delete_removes_the_batch_and_its_files(self):
        self.commit(image=image_file(), pdf=pdf_file())
        batch = TimetableImportBatch.objects.get()
        image_path = self.stored_path(batch, 'image')
        pdf_path = self.stored_path(batch, 'pdf')
        self.assertTrue(os.path.exists(image_path))
        self.assertTrue(os.path.exists(pdf_path))

        response = self.api('delete', f'{BATCHES_URL}{batch.id}/', self.super_admin)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(TimetableImportBatch.objects.count(), 0)
        self.assertFalse(os.path.exists(image_path))
        self.assertFalse(os.path.exists(pdf_path))
        # Imported rows are intentionally left untouched
        self.assertEqual(TimetableEntry.objects.count(), 1)

    def test_delete_is_refused_for_non_staff(self):
        self.commit(image=image_file())
        batch = TimetableImportBatch.objects.get()
        response = self.api('delete', f'{BATCHES_URL}{batch.id}/', self.faculty)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(TimetableImportBatch.objects.count(), 1)

    def test_other_institution_cannot_see_the_batch(self):
        self.commit(image=image_file())
        batch = TimetableImportBatch.objects.get()

        # Isolation follows the JWT's institution, so a genuinely separate
        # institution (with its own admin) is what has to be exercised here.
        other = Institution.objects.create(name='Other College', short_name='OTH')
        other_admin = CustomUser.objects.create(
            username='att_other', email='att_other@other.com', role=self.roles['super_admin'],
            institution=other, first_name='Other', last_name='Admin',
        )

        response = auth_client(other_admin).get(BATCHES_URL, {
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, [])
        self.assertEqual(
            auth_client(other_admin).get(f'{BATCHES_URL}{batch.id}/image/').status_code, 404
        )


@override_settings(MEDIA_ROOT=ATTACHMENT_MEDIA_ROOT)
class TimetableImportDocumentOnlyTests(TestCase):
    """The workbook is optional: a circular may be stored on its own."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Circular College', short_name='CC')
        set_current_institution(self.institution)

        roles = ['super_admin', 'platform_admin', 'hod', 'faculty', 'student']
        self.roles = {}
        for idx, name in enumerate(roles, start=1):
            self.roles[name] = Role.objects.create(name=name, hierarchy_level=idx)

        self.super_admin = CustomUser.objects.create(
            username='doc_super', email='doc_super@import.com', role=self.roles['super_admin'],
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.hod = CustomUser.objects.create(
            username='doc_hod', email='doc_hod@import.com', role=self.roles['hod'],
            institution=self.institution, first_name='Head', last_name='One'
        )
        self.faculty = CustomUser.objects.create(
            username='doc_fac', email='doc_fac@import.com', role=self.roles['faculty'],
            institution=self.institution, first_name='Fac', last_name='One'
        )
        self.student_user = CustomUser.objects.create(
            username='doc_stu', email='doc_stu@import.com', role=self.roles['student'],
            institution=self.institution, first_name='Stu', last_name='Dent'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31', is_current=True
        )
        self.other_academic_year = AcademicYear.objects.create(
            year='2024-25', start_date='2024-06-01', end_date='2025-03-31', is_current=False
        )
        self.sci = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.sci.hod = self.hod
        self.sci.save()
        self.art = Department.objects.create(code='ART', name='Arts', short_name='ART')

        self.program = Program.objects.create(
            department=self.sci, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')
        self.other_section = Section.objects.create(course_year=self.course_year, name='B')
        self.retired_section = Section.objects.create(
            course_year=self.course_year, name='C', is_active=False
        )
        self.stale_section = Section.objects.create(
            course_year=CourseYear.objects.create(
                program=self.program, year_number=2, name='Year II',
                academic_year=self.other_academic_year,
            ),
            name='A',
        )
        self.arts_program = Program.objects.create(
            department=self.art, code='HIST', name='History', short_name='HIST'
        )
        self.arts_section = Section.objects.create(
            course_year=CourseYear.objects.create(
                program=self.arts_program, year_number=1, name='Year I',
                academic_year=self.academic_year,
            ),
            name='A',
        )

        self.subject_master = SubjectMaster.objects.create(code='ENG', name='English')
        self.course_subject = CourseSubject.objects.create(
            course_year=self.course_year, subject=self.subject_master
        )
        FacultySubjectAllocation.objects.create(
            faculty=self.faculty, course_subject=self.course_subject, section=self.section,
            academic_year=self.academic_year, is_active=True,
        )
        self.classroom = Classroom.objects.create(room_number='R101', capacity=60)
        self.time_slot = TimeSlot.objects.create(slot_number=1, start_time='09:00', end_time='10:00')

        self.student = Student.objects.create(
            user=self.student_user, student_id='S1', department=self.sci, program=self.program,
            current_year=self.course_year, current_section=self.section,
            admission_type='regular', date_of_birth='2007-01-01', gender='male',
        )

        self.addCleanup(shutil.rmtree, ATTACHMENT_MEDIA_ROOT, True)

    def api(self, method, url, user, **kwargs):
        """Issue a request and restore the institution context it clears."""
        set_current_institution(self.institution)
        response = getattr(auth_client(user), method)(url, **kwargs)
        set_current_institution(self.institution)
        return response

    def store(self, user=None, section=None, academic_year=None, url=IMPORT_URL, **files):
        """POST attachments with no ``file`` part, as the single-Upload button does."""
        payload = dict(files)
        if section is not None:
            payload['section_id'] = section.id
        if academic_year is not None:
            payload['academic_year_id'] = academic_year.id
        return self.api('post', url, user or self.super_admin, data=payload, format='multipart')

    def target(self, section=None, academic_year=None):
        return {
            'section_id': (section or self.section).id,
            'academic_year_id': (academic_year or self.academic_year).id,
        }

    def stored_path(self, batch, field):
        return os.path.join(ATTACHMENT_MEDIA_ROOT, batch.image.name if field == 'image' else batch.pdf.name)

    def test_image_only_stores_a_batch_without_rows(self):
        response = self.store(image=image_file(), **self.target())
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['document_only'])
        self.assertEqual(response.data['created'], 0)
        self.assertIsNotNone(response.data.get('batch_id'))

        batch = TimetableImportBatch.objects.get()
        self.assertEqual(batch.academic_year, self.academic_year)
        self.assertEqual(list(batch.sections.all()), [self.section])
        self.assertEqual(batch.source_filename, 'circular.png')
        self.assertEqual(batch.total_rows, 0)
        self.assertEqual(batch.created_count, 0)
        self.assertEqual(batch.created_by, self.super_admin)
        self.assertTrue(batch.has_image)
        self.assertFalse(batch.has_pdf)
        self.assertTrue(os.path.exists(self.stored_path(batch, 'image')))
        self.assertEqual(TimetableEntry.objects.count(), 0)

    def test_pdf_only_stores_a_batch_without_rows(self):
        response = self.store(pdf=pdf_file(), **self.target())
        self.assertEqual(response.status_code, 200, response.data)

        batch = TimetableImportBatch.objects.get()
        self.assertEqual(batch.source_filename, 'circular.pdf')
        self.assertTrue(batch.has_pdf)
        self.assertFalse(batch.has_image)
        self.assertTrue(os.path.exists(self.stored_path(batch, 'pdf')))
        self.assertEqual(TimetableEntry.objects.count(), 0)

    def test_both_documents_store_a_single_batch(self):
        response = self.store(image=image_file('notice.png'), pdf=pdf_file('notice.pdf'), **self.target())
        self.assertEqual(response.status_code, 200, response.data)

        batch = TimetableImportBatch.objects.get()
        self.assertEqual(batch.source_filename, 'notice.png + notice.pdf')
        self.assertTrue(batch.has_image)
        self.assertTrue(batch.has_pdf)

    def test_preview_stores_nothing(self):
        response = self.api('post', IMPORT_URL + '?preview=true', self.super_admin, data={
            'image': image_file(), **self.target(),
        }, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['document_only'])
        self.assertNotIn('batch_id', response.data)
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_nothing_chosen_is_rejected(self):
        response = self.store(**self.target())
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('at least one', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_academic_year_is_required(self):
        response = self.store(image=image_file(), section=self.section)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('academic year', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_section_is_required(self):
        response = self.store(image=image_file(), academic_year=self.academic_year)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('section', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_unknown_section_is_rejected(self):
        payload = self.target()
        payload['section_id'] = 999999
        response = self.api('post', IMPORT_URL, self.super_admin,
                            data={'image': image_file(), **payload}, format='multipart')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('does not exist', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_inactive_section_is_rejected(self):
        response = self.store(image=image_file(), **self.target(section=self.retired_section))
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('does not exist', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_section_from_another_academic_year_is_rejected(self):
        response = self.store(
            image=image_file(), section=self.stale_section, academic_year=self.academic_year
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('does not belong to the selected academic year', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_academic_year_is_derived_from_the_section(self):
        response = self.store(
            image=image_file(), section=self.stale_section, academic_year=self.other_academic_year
        )
        self.assertEqual(response.status_code, 200, response.data)
        batch = TimetableImportBatch.objects.get()
        self.assertEqual(batch.academic_year, self.other_academic_year)
        self.assertEqual(list(batch.sections.all()), [self.stale_section])

    def test_hod_can_target_own_department(self):
        response = self.store(user=self.hod, image=image_file(), **self.target())
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(list(TimetableImportBatch.objects.get().sections.all()), [self.section])

    def test_hod_cannot_target_another_department(self):
        response = self.store(
            user=self.hod, image=image_file(), section=self.arts_section,
            academic_year=self.academic_year,
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('your department', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_non_import_role_is_refused(self):
        response = self.store(user=self.faculty, image=image_file(), **self.target())
        self.assertEqual(response.status_code, 403)
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_rejected_extension_is_reported_before_anything_is_written(self):
        response = self.store(image=image_file('circular.txt', 'text/plain'), **self.target())
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('image', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_workbook_wins_over_the_picker(self):
        """With a workbook the batch follows the created rows, not the picker."""
        response = self.api('post', IMPORT_URL, self.super_admin, data={
            'file': _make_timetable_xlsx([_tt_row(faculty_email=self.faculty.email)]),
            'image': image_file(),
            'section_id': self.other_section.id,
            'academic_year_id': self.other_academic_year.id,
        }, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data.get('document_only', False))
        self.assertEqual(response.data['created'], 1, response.data)

        batch = TimetableImportBatch.objects.get()
        self.assertEqual(batch.source_filename, 'timetable.xlsx')
        self.assertEqual(batch.academic_year, self.academic_year)
        self.assertEqual(list(batch.sections.all()), [self.section])
        self.assertEqual(batch.created_count, 1)

    def test_failed_workbook_import_stores_the_document_against_the_named_section(self):
        # With no created rows there is nothing to take a section from, so
        # the request's own section/year fields (the picker) back the batch
        # and the image is kept instead of vanishing with the row errors.
        FacultySubjectAllocation.objects.filter(faculty=self.faculty).update(is_active=False)
        response = self.api('post', IMPORT_URL, self.super_admin, data={
            'file': _make_timetable_xlsx([_tt_row(faculty_email=self.faculty.email)]),
            'image': image_file(),
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        }, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertTrue(response.data['errors'])
        self.assertIs(response.data.get('attachment_stored'), True)
        self.assertIsNotNone(response.data.get('batch_id'))

        batch = TimetableImportBatch.objects.get()
        self.assertTrue(batch.has_image)
        self.assertEqual(list(batch.sections.all()), [self.section])
        self.assertEqual(batch.created_count, 0)

    def test_failed_workbook_import_without_a_target_is_flagged_not_stored(self):
        FacultySubjectAllocation.objects.filter(faculty=self.faculty).update(is_active=False)
        response = self.api('post', IMPORT_URL, self.super_admin, data={
            'file': _make_timetable_xlsx([_tt_row(faculty_email=self.faculty.email)]),
            'image': image_file(),
        }, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 0, response.data)
        self.assertIs(response.data.get('attachment_stored'), False)
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_document_only_batch_reaches_view_timetable(self):
        self.store(image=image_file(), pdf=pdf_file(), **self.target())
        response = self.api('get', BY_SECTION_URL, self.super_admin, data=self.target())
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['attachments']), 1)
        attachment = response.data['attachments'][0]
        self.assertTrue(attachment['has_image'])
        self.assertTrue(attachment['has_pdf'])
        self.assertEqual(attachment['source_filename'], 'circular.png + circular.pdf')
        # The grid stays empty: a document-only batch imports no rows.
        self.assertEqual(response.data['monday'], [])

    def test_section_student_can_open_a_document_only_attachment(self):
        self.store(pdf=pdf_file(), **self.target())
        batch = TimetableImportBatch.objects.get()
        response = self.api('get', f'{BATCHES_URL}{batch.id}/pdf/', self.student_user,
                            data={'section_id': self.section.id})
        self.assertEqual(response.status_code, 200)

    def test_other_institution_cannot_store_against_our_section(self):
        other = Institution.objects.create(name='Elsewhere', short_name='ELS')
        other_admin = CustomUser.objects.create(
            username='doc_other', email='doc_other@elsewhere.com',
            role=self.roles['super_admin'], institution=other, first_name='Other', last_name='Admin',
        )
        payload = {'image': image_file(), **self.target()}
        response = auth_client(other_admin).post(IMPORT_URL, payload, format='multipart')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('does not exist', response.data['detail'])
        self.assertEqual(TimetableImportBatch.objects.count(), 0)

    def test_importers_without_the_opt_in_still_require_a_workbook(self):
        """The shared base class keeps rejecting an empty submission elsewhere."""
        response = self.api('post', '/api/student/students/import/', self.super_admin, data={},
                            format='multipart')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(response.data['detail'], 'No file was uploaded.')


class TimetableSectionNotifyFlowTests(TransactionTestCase):
    """The publish endpoint auto-sends a section's timetable, and the
    notify-section endpoint re-sends it on demand to all section students.

    Uses TransactionTestCase so the publish view's ``transaction.on_commit``
    callback actually fires (with the institution context still active) instead
    of being deferred and discarded like in a wrapping ``TestCase``.
    """

    def setUp(self):
        from notification.models import Notification
        self.Notification = Notification

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Notify College', short_name='NC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='nsuper', email='nsuper@notify.com', role=self.super_admin_role,
            institution=self.institution, first_name='Not', last_name='Admin'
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
        self.time_slot = TimeSlot.objects.create(
            slot_number=1, start_time='09:00:00', end_time='10:00:00'
        )
        self.classroom = Classroom.objects.create(room_number='R101', building='Main', capacity=60)

        def make_student(username, email, sid):
            user = CustomUser.objects.create(
                username=username, email=email, phone='9876543210', role=self.student_role,
                institution=self.institution, first_name='Tim', last_name='Student'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=self.section, academic_year=self.academic_year,
                admission_type='regular', date_of_birth='2008-01-01',
                gender='female', institution=self.institution
            )

        self.student_a = make_student('tstu_a', 'tstu_a@test.com', 'NC9001')
        self.student_b = make_student('tstu_b', 'tstu_b@test.com', 'NC9002')

    def _entry(self, published):
        return TimetableEntry.objects.create(
            course_year=self.course_year, section=self.section,
            course_subject=self.course_subject, classroom=self.classroom,
            faculty=self.super_admin,
            day='monday', time_slot=self.time_slot, academic_year=self.academic_year,
            is_published=published, institution=self.institution,
        )

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-tt', 'recipient': '+919876543210'})
    def test_notify_section_creates_notification_for_all_students(self, send_text, send_email):
        self._entry(published=True)

        client = auth_client(self.super_admin)
        response = client.post('/api/timetable/timetable/notify-section/', {
            'section_id': self.section.id,
        }, format='json')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['students'], 2)

        set_current_institution(self.institution)
        notification = self.Notification.objects.get(notification_type='timetable')
        self.assertCountEqual(
            notification.target_users,
            [self.student_a.user_id, self.student_b.user_id],
        )
        self.assertIn('English', notification.message)
        self.assertIn('/timetable/view/', notification.message)
        self.assertEqual(notification.whatsapp_audience, 'target_users_only')

    def test_notify_section_requires_published_entries(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/timetable/timetable/notify-section/', {
            'section_id': self.section.id,
        }, format='json')

        self.assertEqual(response.status_code, 400, response.data)

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-tt', 'recipient': '+919876543210'})
    def test_publish_auto_notifies_section_students(self, send_text, send_email):
        entry = self._entry(published=False)

        client = auth_client(self.super_admin)
        response = client.post('/api/timetable/timetable-entries/publish/', {
            'ids': [entry.id],
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)

        entry.refresh_from_db()
        self.assertTrue(entry.is_published)

        set_current_institution(self.institution)
        self.assertTrue(
            self.Notification.objects.filter(notification_type='timetable').exists()
        )

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-tt', 'recipient': '+919876543210'})
    def test_republishing_already_published_entries_does_not_resend(self, send_text, send_email):
        """Publishing the same entries twice must not spam students: only a
        draft -> published transition sends, a no-op re-publish sends nothing."""
        entry = self._entry(published=False)
        client = auth_client(self.super_admin)

        client.post('/api/timetable/timetable-entries/publish/', {'ids': [entry.id]}, format='json')
        set_current_institution(self.institution)
        self.assertEqual(
            self.Notification.objects.filter(notification_type='timetable').count(), 1
        )

        client.post('/api/timetable/timetable-entries/publish/', {'ids': [entry.id]}, format='json')
        set_current_institution(self.institution)
        self.assertEqual(
            self.Notification.objects.filter(notification_type='timetable').count(), 1
        )
        self.assertEqual(send_text.call_count, 1)

    def _add_source_image(self):
        """Attach a PNG import-source image to the section so the
        timetable_published template's IMAGE header can be exercised."""
        batch = TimetableImportBatch.objects.create(
            academic_year=self.academic_year,
            image=image_file(),
            source_filename='circular.png',
            created_by=self.super_admin,
            institution=self.institution,
        )
        batch.sections.add(self.section)
        return batch

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp.send_whatsapp_template',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-tpl', 'recipient': '+919876543210'})
    @mock.patch('utils.whatsapp._upload_media',
                return_value={'success': True, 'media_id': 'media-tt-1'})
    def test_section_with_source_image_sends_template_with_header(self, upload_media,
                                                                  send_template, send_email):
        self._entry(published=True)
        self._add_source_image()

        client = auth_client(self.super_admin)
        response = client.post('/api/timetable/timetable/notify-section/', {
            'section_id': self.section.id,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)

        upload_media.assert_called_once()
        self.assertEqual(send_template.call_count, 1)
        _, kwargs = send_template.call_args
        self.assertEqual(kwargs.get('template_name'), 'timetable_published')
        self.assertEqual(kwargs.get('params'), [
            'PCMB-Year 1-Section A', 'Today',
        ])
        self.assertEqual(kwargs.get('header_media_id'), 'media-tt-1')

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp.send_whatsapp_template',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-tpl', 'recipient': '+919876543210'})
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-txt', 'recipient': '+919876543210'})
    @mock.patch('utils.whatsapp._upload_media',
                return_value={'success': True, 'media_id': 'media-tt-2'})
    def test_section_with_pdf_source_sends_free_form_document(self, upload_media,
                                                              send_text, send_template, send_email):
        batch = TimetableImportBatch.objects.create(
            academic_year=self.academic_year,
            pdf=pdf_file(),
            source_filename='circular.pdf',
            created_by=self.super_admin,
            institution=self.institution,
        )
        batch.sections.add(self.section)
        self._entry(published=True)

        client = auth_client(self.super_admin)
        response = client.post('/api/timetable/timetable/notify-section/', {
            'section_id': self.section.id,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)

        # A PDF source cannot fill the template's IMAGE header, so the send
        # must fall back to free-form (document attachment), not the template.
        send_template.assert_not_called()
        self.assertEqual(send_text.call_count, 1)
