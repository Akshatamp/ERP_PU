from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import time

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject, FacultySubjectAllocation
)
from student.models import Student, StudentSubjectRegistration
from timetable.models import Classroom, TimeSlot, TimetableEntry


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class ElectiveSelectionFlowTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.hod_role = Role.objects.create(name='hod', hierarchy_level=3)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.super_admin.is_staff = True
        self.super_admin.save()
        self.hod = CustomUser.objects.create(
            username='hod', email='hod@test.com', role=self.hod_role,
            institution=self.institution, first_name='Ho', last_name='D'
        )
        self.faculty = CustomUser.objects.create(
            username='fac', email='fac@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro', last_name='F'
        )
        self.student_user = CustomUser.objects.create(
            username='stud', email='stud@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Dent'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(
            code='SCI', name='Science', short_name='SCI'
        )
        self.department.hod = self.hod
        self.department.save()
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

        self.student = Student.objects.create(
            user=self.student_user,
            student_id='TC1001',
            department=self.department,
            program=self.program,
            current_year=self.course_year,
            current_section=self.section,
            academic_year=self.academic_year,
            admission_type='regular',
            date_of_birth='2008-01-01',
            gender='female',
            institution=self.institution
        )
        StudentSubjectRegistration.objects.create(
            student=self.student, course_subject=self.english, institution=self.institution
        )

        self.classroom_a = Classroom.objects.create(room_number='A1', institution=self.institution)
        self.classroom_b = Classroom.objects.create(room_number='B1', institution=self.institution)

        self.time_slot = TimeSlot.objects.create(
            slot_number=1, start_time=time(9, 0), end_time=time(9, 50), institution=self.institution
        )

        FacultySubjectAllocation.objects.create(
            course_subject=self.english, faculty=self.faculty, section=self.section,
            academic_year=self.academic_year, allocated_by=self.super_admin,
            institution=self.institution
        )
        FacultySubjectAllocation.objects.create(
            course_subject=self.kannada, faculty=self.faculty, section=self.section,
            academic_year=self.academic_year, allocated_by=self.super_admin,
            institution=self.institution
        )

    def test_student_creates_elective_selection(self):
        client = auth_client(self.student_user)
        response = client.post('/api/enrollment/elective-selections/', {
            'course_year': self.course_year.id,
            'chosen_elective_subject': self.kannada.id,
        })
        self.assertEqual(response.status_code, 201, response.data)
        # The institution-aware middleware clears the context after the
        # request; restore it for ORM assertions below.
        set_current_institution(self.institution)
        from enrollment.models import ElectiveSelection
        selection = ElectiveSelection.objects.get(pk=response.data['id'])
        self.assertFalse(selection.is_approved)
        self.assertEqual(response.data['student'], self.student.id)
        self.assertEqual(response.data['chosen_elective_subject'], self.kannada.id)

    def test_student_cannot_create_for_another_student(self):
        client = auth_client(self.student_user)
        response = client.post('/api/enrollment/elective-selections/', {
            'student': 999999,
            'course_year': self.course_year.id,
            'chosen_elective_subject': self.kannada.id,
        })
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['student'], self.student.id)

    def test_elective_must_be_elective(self):
        client = auth_client(self.student_user)
        response = client.post('/api/enrollment/elective-selections/', {
            'course_year': self.course_year.id,
            'chosen_elective_subject': self.english.id,
        })
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('not an elective', str(response.data))

    def test_hod_approval_creates_subject_registration(self):
        from enrollment.models import ElectiveSelection
        selection = ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, institution=self.institution
        )
        client = auth_client(self.hod)
        response = client.patch(f'/api/enrollment/elective-selections/{selection.id}/approve/', {
            'is_approved': True
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['is_approved'])
        set_current_institution(self.institution)

        registration = StudentSubjectRegistration.objects.filter(
            student=self.student, course_subject=self.kannada
        ).first()
        self.assertIsNotNone(registration)
        self.assertEqual(registration.status, 'registered')

    def test_non_hod_cannot_approve(self):
        from enrollment.models import ElectiveSelection
        selection = ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, institution=self.institution
        )
        client = auth_client(self.student_user)
        response = client.patch(f'/api/enrollment/elective-selections/{selection.id}/approve/', {
            'is_approved': True
        })
        self.assertEqual(response.status_code, 403)

    def test_bulk_enroll_creates_academic_setup_for_admitted_student(self):
        from enrollment.models import EnrollmentSession
        from student.models import StudentAcademicRecord

        session = EnrollmentSession.objects.create(
            academic_year=self.academic_year, program=self.program,
            course_year=self.course_year, start_date='2026-06-01',
            end_date='2026-08-31', status='active',
            created_by=self.super_admin, institution=self.institution
        )

        admitted_user = CustomUser.objects.create(
            username='admitted', email='admitted@test.com', role=self.student_role,
            institution=self.institution, first_name='Ad', last_name='Mitted'
        )
        admitted = Student.objects.create(
            user=admitted_user, student_id='TC1002', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', status='admitted',
            institution=self.institution
        )
        self.assertFalse(StudentSubjectRegistration.objects.filter(student=admitted).exists())

        response = auth_client(self.super_admin).post('/api/enrollment/enroll-student/', {
            'session_id': session.id,
            'student_ids': [admitted.id],
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['enrolled_count'], 1)
        self.assertEqual(response.data['errors'], [])
        set_current_institution(self.institution)

        admitted.refresh_from_db()
        self.assertEqual(admitted.status, 'enrolled')
        self.assertTrue(
            StudentSubjectRegistration.objects.filter(
                student=admitted, course_subject=self.english, status='registered'
            ).exists()
        )
        self.assertTrue(
            StudentAcademicRecord.objects.filter(
                student=admitted, course_year=self.course_year
            ).exists()
        )


class TimetableElectiveConflictTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution
        )
        self.faculty_k = CustomUser.objects.create(
            username='fack', email='fack@test.com', role=self.faculty_role, institution=self.institution
        )
        self.faculty_h = CustomUser.objects.create(
            username='fach', email='fach@test.com', role=self.faculty_role, institution=self.institution
        )
        self.faculty_e = CustomUser.objects.create(
            username='face', email='face@test.com', role=self.faculty_role, institution=self.institution
        )
        self.student_user = CustomUser.objects.create(
            username='stud', email='stud@test.com', role=self.student_role, institution=self.institution
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(department=self.department, code='PCMB', name='PCMB', short_name='PCMB')
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year, is_current=True
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        self.student = Student.objects.create(
            user=self.student_user, student_id='TC2001', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        hindi_master = SubjectMaster.objects.create(code='HIN', name='Hindi')
        self.english = CourseSubject.objects.create(course_year=self.course_year, subject=english_master)
        self.kannada = CourseSubject.objects.create(course_year=self.course_year, subject=kannada_master, is_elective=True)
        self.hindi = CourseSubject.objects.create(course_year=self.course_year, subject=hindi_master, is_elective=True)

        StudentSubjectRegistration.objects.create(student=self.student, course_subject=self.english, institution=self.institution)
        StudentSubjectRegistration.objects.create(student=self.student, course_subject=self.kannada, institution=self.institution)

        self.room_k = Classroom.objects.create(room_number='K1', institution=self.institution)
        self.room_h = Classroom.objects.create(room_number='H1', institution=self.institution)
        self.room_e = Classroom.objects.create(room_number='E1', institution=self.institution)
        self.slot = TimeSlot.objects.create(slot_number=1, start_time=time(9, 0), end_time=time(9, 50), institution=self.institution)
        self.slot2 = TimeSlot.objects.create(slot_number=2, start_time=time(9, 55), end_time=time(10, 45), institution=self.institution)

        for cs, fac in [(self.english, self.faculty_e), (self.kannada, self.faculty_k), (self.hindi, self.faculty_h)]:
            FacultySubjectAllocation.objects.create(
                course_subject=cs, faculty=fac, section=self.section,
                academic_year=self.academic_year, allocated_by=self.super_admin,
                institution=self.institution
            )

        self.client = auth_client(self.super_admin)

    def _entry_payload(self, cs, faculty, room):
        return {
            'course_year': self.course_year.id,
            'section': self.section.id,
            'faculty': faculty.id,
            'course_subject': cs.id,
            'classroom': room.id,
            'day': 'monday',
            'time_slot': self.slot.id,
            'academic_year': self.academic_year.id,
            'is_published': True,
        }

    def test_parallel_elective_entries_allowed_in_same_slot(self):
        r1 = self.client.post('/api/timetable/timetable-entries/', self._entry_payload(self.kannada, self.faculty_k, self.room_k))
        self.assertEqual(r1.status_code, 201, r1.data)

        r2 = self.client.post('/api/timetable/timetable-entries/', self._entry_payload(self.hindi, self.faculty_h, self.room_h))
        self.assertEqual(r2.status_code, 201, r2.data)

        # The institution-aware middleware clears the context after the
        # request; restore it for ORM assertions below.
        set_current_institution(self.institution)
        self.assertEqual(TimetableEntry.objects.filter(
            section=self.section, day='monday', time_slot=self.slot, academic_year=self.academic_year
        ).count(), 2)

    def test_non_elective_blocked_from_cell_occupied_by_elective(self):
        # Kannada and Hindi electives run in parallel at slot 1
        r1 = self.client.post('/api/timetable/timetable-entries/', self._entry_payload(self.kannada, self.faculty_k, self.room_k))
        self.assertEqual(r1.status_code, 201, r1.data)

        # A non-elective (core) subject is never superimposed on elective groups
        r2 = self.client.post('/api/timetable/timetable-entries/', self._entry_payload(self.english, self.faculty_e, self.room_e))
        self.assertEqual(r2.status_code, 400, r2.data)

    def test_non_elective_section_conflict_still_blocked(self):
        r1 = self.client.post('/api/timetable/timetable-entries/', self._entry_payload(self.english, self.faculty_e, self.room_e))
        self.assertEqual(r1.status_code, 201, r1.data)

        # Different faculty/room, but same non-elective subject + section + slot must still be blocked
        r2 = self.client.post('/api/timetable/timetable-entries/', self._entry_payload(self.english, self.faculty_k, self.room_k))
        self.assertEqual(r2.status_code, 400, r2.data)

    def test_student_sees_only_registered_subjects_in_section_view(self):
        # English occupies slot 1; Kannada and Hindi electives run in parallel at slot 2
        r = self.client.post('/api/timetable/timetable-entries/', self._entry_payload(self.english, self.faculty_e, self.room_e))
        self.assertEqual(r.status_code, 201, r.data)
        for cs, fac, room in [(self.kannada, self.faculty_k, self.room_k), (self.hindi, self.faculty_h, self.room_h)]:
            payload = {**self._entry_payload(cs, fac, room), 'time_slot': self.slot2.id}
            r = self.client.post('/api/timetable/timetable-entries/', payload)
            self.assertEqual(r.status_code, 201, r.data)

        # Student's approved elective is Kannada
        from enrollment.models import ElectiveSelection
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            institution=self.institution
        )

        # Admin sees all three language groups
        admin_response = self.client.get('/api/timetable/timetable/by-section/', {
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(admin_response.status_code, 200, admin_response.data)
        self.assertEqual(len(admin_response.data['monday']), 3)

        # Student (English on section timetable + Kannada approved) sees only those two
        student_client = auth_client(self.student_user)
        student_response = student_client.get('/api/timetable/timetable/by-section/', {
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(student_response.status_code, 200, student_response.data)
        subjects = [e['subject'] for e in student_response.data['monday']]
        self.assertEqual(len(subjects), 2)
        self.assertIn('English', subjects)
        self.assertIn('Kannada', subjects)
        self.assertNotIn('Hindi', subjects)


class EnrollmentListLanguageFilterTests(TestCase):

    def setUp(self):
        from enrollment.models import EnrollmentSession, CourseEnrollment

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

        session = EnrollmentSession.objects.create(
            academic_year=self.academic_year, program=self.program,
            course_year=self.course_year, start_date='2026-06-01',
            end_date='2026-08-31', status='active',
            created_by=self.super_admin, institution=self.institution
        )
        CourseEnrollment.objects.create(
            student=self.kannada_student, enrollment_session=session,
            approved_by=self.super_admin, institution=self.institution
        )
        CourseEnrollment.objects.create(
            student=self.no_language_student, enrollment_session=session,
            approved_by=self.super_admin, institution=self.institution
        )

    def test_language_filter_returns_only_matching_enrollments(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/enrollment/enrollments/', {'language': 'KAN'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.kannada_student.student_id, ids)
        self.assertNotIn(self.no_language_student.student_id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/enrollment/enrollments/', {'language': 'ENG'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertNotIn(self.kannada_student.student_id, ids)
