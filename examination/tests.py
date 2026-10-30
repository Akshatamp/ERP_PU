from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from unittest import mock

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject
)
from student.models import Student, StudentSubjectRegistration
from enrollment.models import ElectiveSelection
from timetable.models import Classroom
from examination.models import ExamType, ExamSchedule, HallTicket, SeatingArrangement


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class SeatingArrangementLanguageFilterTests(TestCase):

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

        self.exam_type = ExamType.objects.create(name='Midterm', code='MT', max_marks=100, pass_marks=40)
        self.exam_schedule = ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=self.kannada, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-10-01', start_time='09:00:00', end_time='12:00:00'
        )
        self.classroom = Classroom.objects.create(room_number='R101', building='Main', capacity=60)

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

        SeatingArrangement.objects.create(
            exam_schedule=self.exam_schedule, student=self.kannada_student,
            classroom=self.classroom, seat_number='1', institution=self.institution
        )
        SeatingArrangement.objects.create(
            exam_schedule=self.exam_schedule, student=self.no_language_student,
            classroom=self.classroom, seat_number='2', institution=self.institution
        )

    def test_language_filter_returns_only_matching_arrangements(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/examination/seating-arrangements/', {'language': 'KAN'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.kannada_student.student_id, ids)
        self.assertNotIn(self.no_language_student.student_id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/examination/seating-arrangements/', {'language': 'ENG'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertNotIn(self.kannada_student.student_id, ids)


class HallTicketGenerateEligibilityTests(TestCase):

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Hall College', short_name='HC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@hall.com', role=self.super_admin_role,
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
        sanskrit_master = SubjectMaster.objects.create(code='SAN', name='Sanskrit')
        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )
        self.sanskrit = CourseSubject.objects.create(
            course_year=self.course_year, subject=sanskrit_master, is_elective=True
        )

        self.exam_type = ExamType.objects.create(name='Midterm', code='MT', max_marks=100, pass_marks=40)
        self.classroom = Classroom.objects.create(room_number='R101', building='Main', capacity=60)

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

        self.kannada_student = make_student('kan_user', 'kan@hall.com', 'HC9001')
        self.sanskrit_student = make_student('san_user', 'san@hall.com', 'HC9002')
        StudentSubjectRegistration.objects.create(
            student=self.kannada_student, course_subject=self.kannada,
            academic_year=self.academic_year, institution=self.institution
        )
        StudentSubjectRegistration.objects.create(
            student=self.sanskrit_student, course_subject=self.sanskrit,
            academic_year=self.academic_year, institution=self.institution
        )

    def _make_schedule(self, course_subject):
        return ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=course_subject, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-10-01', start_time='09:00:00', end_time='12:00:00'
        )

    def _generate(self, schedule):
        client = auth_client(self.super_admin)
        return client.post('/api/examination/hall-tickets/generate/', {'exam_schedule': schedule.id}, format='json')

    def test_generate_elective_only_registered_students(self):
        schedule = self._make_schedule(self.sanskrit)
        response = self._generate(schedule)
        self.assertEqual(response.status_code, 200, response.data)
        set_current_institution(self.institution)
        tickets = HallTicket.objects.filter(exam_schedule=schedule)
        self.assertEqual(tickets.count(), 1)
        self.assertEqual(tickets.get().student, self.sanskrit_student)

    def test_generate_core_exam_includes_whole_section(self):
        schedule = self._make_schedule(self.english)
        response = self._generate(schedule)
        self.assertEqual(response.status_code, 200, response.data)
        set_current_institution(self.institution)
        students = set(HallTicket.objects.filter(exam_schedule=schedule).values_list('student_id', flat=True))
        self.assertEqual(students, {self.kannada_student.id, self.sanskrit_student.id})

    def test_regenerate_prunes_unregistered_tickets(self):
        schedule = self._make_schedule(self.sanskrit)
        stale = HallTicket.objects.create(
            student=self.kannada_student, exam_schedule=schedule,
            hall_ticket_number='HT-STALE-1', classroom=self.classroom,
            seat_number='Seat-001', institution=self.institution
        )
        SeatingArrangement.objects.create(
            exam_schedule=schedule, student=self.kannada_student,
            classroom=self.classroom, seat_number='Seat-001',
            hall_ticket=stale, institution=self.institution
        )
        response = self._generate(schedule)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['pruned'], 1, response.data)
        set_current_institution(self.institution)
        self.assertFalse(HallTicket.objects.filter(pk=stale.pk).exists())
        self.assertFalse(SeatingArrangement.objects.filter(exam_schedule=schedule, student=self.kannada_student).exists())
        ticket = HallTicket.objects.filter(exam_schedule=schedule)
        self.assertEqual(ticket.count(), 1)
        self.assertEqual(ticket.get().student, self.sanskrit_student)

    def test_generate_elective_without_registrations_errors(self):
        schedule = self._make_schedule(self.sanskrit)
        StudentSubjectRegistration.objects.all().delete()
        response = self._generate(schedule)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Sanskrit', response.data['error'])
        self.assertFalse(HallTicket.objects.filter(exam_schedule=schedule).exists())

    def test_generate_elective_falls_back_to_approved_selection(self):
        schedule = self._make_schedule(self.sanskrit)
        # Legacy-style data: registration without academic year, but an approved selection
        StudentSubjectRegistration.objects.filter(student=self.sanskrit_student).update(academic_year=None)
        ElectiveSelection.objects.create(
            student=self.sanskrit_student, course_year=self.course_year,
            chosen_elective_subject=self.sanskrit, is_approved=True,
            institution=self.institution
        )
        response = self._generate(schedule)
        self.assertEqual(response.status_code, 200, response.data)
        set_current_institution(self.institution)
        tickets = HallTicket.objects.filter(exam_schedule=schedule)
        self.assertEqual(tickets.count(), 1)
        self.assertEqual(tickets.get().student, self.sanskrit_student)

class ElectiveTargetingTests(TestCase):
    """Exams for elective subjects must only reach students registered for
    that elective: notification recipients, the student exam list, and the
    marks-entry student cohort. Core subjects keep targeting everyone."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Target College', short_name='TG')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@target.com', role=self.super_admin_role,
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

        self.exam_type = ExamType.objects.create(name='Midterm', code='MT', max_marks=100, pass_marks=40)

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

        self.kannada_student = make_student('kan_t_user', 'kan@target.com', 'TG9001')
        self.hindi_student = make_student('hin_t_user', 'hin@target.com', 'TG9002')
        StudentSubjectRegistration.objects.create(
            student=self.kannada_student, course_subject=self.kannada,
            academic_year=self.academic_year, institution=self.institution
        )
        StudentSubjectRegistration.objects.create(
            student=self.hindi_student, course_subject=self.hindi,
            academic_year=self.academic_year, institution=self.institution
        )

    def _create_schedule(self, course_subject):
        client = auth_client(self.super_admin)
        return client.post(
            '/api/examination/exam-schedules/',
            {
                'exam_type': self.exam_type.id,
                'course_year': self.course_year.id,
                'course_subject': course_subject.id,
                'section': self.section.id,
                'academic_year': self.academic_year.id,
                'exam_date': '2026-10-01',
                'start_time': '09:00:00',
                'end_time': '12:00:00',
            },
            format='json'
        )

    def test_elective_exam_notifies_only_registered_students(self):
        from notification.models import Notification

        response = self._create_schedule(self.kannada)
        self.assertEqual(response.status_code, 201, response.data)
        # The institution-aware middleware clears the context after the
        # request; restore it for ORM assertions below.
        set_current_institution(self.institution)

        notification = Notification.objects.filter(notification_type='exam').order_by('-id').first()
        self.assertIsNotNone(notification)
        self.assertEqual(notification.target_users, [self.kannada_student.user_id])

    def test_core_exam_notifies_all_students(self):
        from notification.models import Notification

        response = self._create_schedule(self.english)
        self.assertEqual(response.status_code, 201, response.data)

        set_current_institution(self.institution)
        notification = Notification.objects.filter(notification_type='exam').order_by('-id').first()
        self.assertIsNotNone(notification)
        self.assertEqual(
            sorted(notification.target_users),
            sorted([self.kannada_student.user_id, self.hindi_student.user_id])
        )

    def test_elective_exam_without_registrations_skips_notification(self):
        from notification.models import Notification

        french_master = SubjectMaster.objects.create(code='FRE', name='French')
        french = CourseSubject.objects.create(
            course_year=self.course_year, subject=french_master, is_elective=True
        )
        response = self._create_schedule(french)
        self.assertEqual(response.status_code, 201, response.data)

        self.assertFalse(
            Notification.objects.filter(
                notification_type='exam',
                title__contains='French',
            ).exists()
        )

    def test_student_exam_list_excludes_other_electives(self):
        kannada_schedule = ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=self.kannada, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-10-01', start_time='09:00:00', end_time='12:00:00'
        )
        hindi_schedule = ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=self.hindi, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-10-02', start_time='09:00:00', end_time='12:00:00'
        )
        english_schedule = ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=self.english, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-10-03', start_time='09:00:00', end_time='12:00:00'
        )

        client = auth_client(self.kannada_student.user)
        response = client.get('/api/examination/exam-schedules/')
        self.assertEqual(response.status_code, 200, response.data)

        ids = [item['id'] for item in response.data['results']]
        self.assertIn(kannada_schedule.id, ids)
        self.assertIn(english_schedule.id, ids)
        self.assertNotIn(hindi_schedule.id, ids)

    def test_schedule_students_endpoint_elective_returns_only_registered(self):
        schedule = ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=self.kannada, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-10-01', start_time='09:00:00', end_time='12:00:00'
        )

        client = auth_client(self.super_admin)
        response = client.get(f'/api/examination/exam-schedules/{schedule.id}/students/')
        self.assertEqual(response.status_code, 200, response.data)

        student_ids = [item['student_id'] for item in response.data]
        self.assertEqual(student_ids, [self.kannada_student.student_id])

    def test_schedule_students_endpoint_core_returns_everyone(self):
        schedule = ExamSchedule.objects.create(
            exam_type=self.exam_type, course_year=self.course_year,
            course_subject=self.english, section=self.section,
            academic_year=self.academic_year,
            exam_date='2026-10-01', start_time='09:00:00', end_time='12:00:00'
        )

        client = auth_client(self.super_admin)
        response = client.get(f'/api/examination/exam-schedules/{schedule.id}/students/')
        self.assertEqual(response.status_code, 200, response.data)

        student_ids = {item['student_id'] for item in response.data}
        self.assertEqual(
            student_ids,
            {self.kannada_student.student_id, self.hindi_student.student_id}
        )

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-x', 'recipient': '+919000000000'})
    def test_create_response_includes_notification_id(self, send_text):
        response = self._create_schedule(self.kannada)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIn('notification_id', response.data)
        self.assertIsNotNone(response.data['notification_id'])

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-x', 'recipient': '+919000000000'})
    def test_message_includes_venue_and_section(self, send_text):
        from notification.models import Notification

        classroom = Classroom.objects.create(room_number='R9', building='Block B', capacity=40)
        client = auth_client(self.super_admin)
        response = client.post(
            '/api/examination/exam-schedules/',
            {
                'exam_type': self.exam_type.id,
                'course_year': self.course_year.id,
                'course_subject': self.english.id,
                'section': self.section.id,
                'academic_year': self.academic_year.id,
                'exam_date': '2026-11-20',
                'start_time': '09:00:00',
                'end_time': '12:00:00',
                'classroom': classroom.id,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)

        set_current_institution(self.institution)
        notification = Notification.objects.filter(notification_type='exam').order_by('-id').first()
        self.assertIn('Venue: R9, Block B', notification.message)
        self.assertIn('Section:', notification.message)

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-x', 'recipient': '+919000000000'})
    def test_reschedule_notifies_students_again(self, send_text):
        from notification.models import Notification

        response = self._create_schedule(self.english)
        self.assertEqual(response.status_code, 201, response.data)
        set_current_institution(self.institution)
        schedule = ExamSchedule.objects.order_by('-id').first()

        set_current_institution(self.institution)
        before = Notification.objects.filter(notification_type='exam').count()

        client = auth_client(self.super_admin)
        resp = client.patch(
            f'/api/examination/exam-schedules/{schedule.id}/',
            {'exam_date': '2026-12-01'},
            format='json',
        )
        self.assertEqual(resp.status_code, 200, resp.data)

        set_current_institution(self.institution)
        after = Notification.objects.filter(notification_type='exam').count()
        self.assertEqual(after, before + 1)

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-x', 'recipient': '+919000000000'})
    def test_notify_endpoint_resends_to_students(self, send_text):
        response = self._create_schedule(self.kannada)
        self.assertEqual(response.status_code, 201, response.data)
        set_current_institution(self.institution)
        schedule = ExamSchedule.objects.order_by('-id').first()

        client = auth_client(self.super_admin)
        resp = client.post(f'/api/examination/exam-schedules/{schedule.id}/notify/')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(resp.data['success'])
        self.assertEqual(resp.data['students'], 1)
        self.assertIn('notification_id', resp.data)
