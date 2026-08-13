from django.test import TestCase
from datetime import time
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject, FacultySubjectAllocation
)
from student.models import Student, StudentSubjectRegistration
from timetable.models import Classroom, TimeSlot, TimetableEntry
from enrollment.models import ElectiveSelection


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class MySubjectsTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.faculty = CustomUser.objects.create(
            username='fac', email='fac@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro', last_name='F'
        )
        self.student_user = CustomUser.objects.create(
            username='stud', email='stud@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Dent'
        )
        self.no_timetable_user = CustomUser.objects.create(
            username='stud2', email='stud2@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Two'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.department.hod = self.super_admin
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
        physics_master = SubjectMaster.objects.create(code='PHY', name='Physics')
        math_master = SubjectMaster.objects.create(code='MATH', name='Mathematics')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        hindi_master = SubjectMaster.objects.create(code='HIN', name='Hindi')

        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.physics = CourseSubject.objects.create(
            course_year=self.course_year, subject=physics_master, is_elective=False
        )
        self.math = CourseSubject.objects.create(
            course_year=self.course_year, subject=math_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )
        self.hindi = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )

        self.student = Student.objects.create(
            user=self.student_user, student_id='TC1001', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )
        self.no_timetable_student = Student.objects.create(
            user=self.no_timetable_user, student_id='TC1002', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.section,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-02', gender='male', institution=self.institution
        )

        for cs in [self.english, self.physics, self.math]:
            StudentSubjectRegistration.objects.create(
                student=self.student, course_subject=cs, institution=self.institution
            )

        self.classroom = Classroom.objects.create(room_number='A1', institution=self.institution)
        self.slot1 = TimeSlot.objects.create(
            slot_number=1, start_time=time(9, 0), end_time=time(9, 50), institution=self.institution
        )
        self.slot2 = TimeSlot.objects.create(
            slot_number=2, start_time=time(9, 50), end_time=time(10, 40), institution=self.institution
        )
        self.slot3 = TimeSlot.objects.create(
            slot_number=3, start_time=time(10, 40), end_time=time(11, 30), institution=self.institution
        )

        for cs in [self.english, self.physics, self.math, self.kannada, self.hindi]:
            FacultySubjectAllocation.objects.create(
                course_subject=cs, faculty=self.faculty, section=self.section,
                academic_year=self.academic_year, allocated_by=self.super_admin,
                institution=self.institution
            )

        self._entry(self.english, self.slot1)
        self._entry(self.math, self.slot2)

    def _entry(self, cs, slot, day='monday'):
        return TimetableEntry.objects.create(
            course_year=self.course_year,
            section=self.section,
            faculty=self.faculty,
            course_subject=cs,
            classroom=self.classroom,
            day=day,
            time_slot=slot,
            academic_year=self.academic_year,
            is_published=True,
            created_by=self.super_admin,
            institution=self.institution
        )

    def test_my_subjects_returns_section_timetable_and_approved_elective(self):
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)
        codes = {s['subject_code'] for s in response.data}
        self.assertIn('ENG', codes)
        self.assertIn('MATH', codes)
        self.assertIn('KAN', codes)
        self.assertNotIn('PHY', codes)
        self.assertNotIn('HIN', codes)

    def test_my_subjects_excludes_unapproved_elective(self):
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=False,
            institution=self.institution
        )
        client = auth_client(self.student_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)
        codes = {s['subject_code'] for s in response.data}
        self.assertNotIn('KAN', codes)
        self.assertIn('ENG', codes)

    def test_my_subjects_empty_when_section_has_no_published_timetable(self):
        ElectiveSelection.objects.create(
            student=self.no_timetable_student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        TimetableEntry.objects.all().delete()
        client = auth_client(self.no_timetable_user)
        response = client.get('/api/student/my-subjects/')
        self.assertEqual(response.status_code, 200, response.data)
        # Approved elective still appears even without a published timetable
        codes = {s['subject_code'] for s in response.data}
        self.assertEqual(codes, {'KAN'})

    def test_student_timetable_uses_section_timetable_and_approved_elective(self):
        ElectiveSelection.objects.create(
            student=self.student, course_year=self.course_year,
            chosen_elective_subject=self.kannada, is_approved=True,
            approved_by=self.super_admin, institution=self.institution
        )
        # Parallel elective slot: both Kannada and Hindi share the same slot
        self._entry(self.kannada, self.slot3)
        self._entry(self.hindi, self.slot3)

        client = auth_client(self.student_user)
        response = client.get('/api/timetable/timetable/by-section/', {
            'section_id': self.section.id,
            'academic_year_id': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        subjects = [e['subject'] for e in response.data['monday']]
        self.assertIn('English', subjects)
        self.assertIn('Mathematics', subjects)
        self.assertIn('Kannada', subjects)
        self.assertNotIn('Hindi', subjects)
        self.assertNotIn('Physics', subjects)
