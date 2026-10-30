from django.test import TestCase
from datetime import date
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone
from unittest import mock

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear,
    SubjectMaster, CourseSubject, Section, FacultySubjectAllocation
)
from student.models import Student, StudentLeave, StudentSubjectRegistration
from attendance.models import Attendance, AttendanceRecord
from notification.models import Notification


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class DefaulterListLanguageFilterTests(TestCase):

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
                academic_year=self.academic_year, admission_type='regular',
                date_of_birth='2008-01-01', gender='female', institution=self.institution
            )

        self.kannada_student = make_student('kannada_user', 'kannada@test.com', 'TC9001')
        StudentSubjectRegistration.objects.create(
            student=self.kannada_student, course_subject=self.kannada, institution=self.institution
        )
        self.no_language_student = make_student('no_lang_user', 'nolang@test.com', 'TC9002')

    def test_language_filter_returns_only_matching_defaulters(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/defaulter-list/', {'language': 'KAN'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.kannada_student.student_id, ids)
        self.assertNotIn(self.no_language_student.student_id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/defaulter-list/', {'language': 'ENG'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertNotIn(self.kannada_student.student_id, ids)


class FacultyAttendanceSummaryInstitutionScopeTests(TestCase):
    """Faculty attendance summaries must only show faculty of the
    requesting user's institution."""

    def setUp(self):
        set_allow_all(True)
        self.institution_a = Institution.objects.create(name='College A', short_name='CA')
        self.institution_b = Institution.objects.create(name='College B', short_name='CB')
        set_current_institution(self.institution_a)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution_a, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )

        def make_faculty(username, email, institution):
            return CustomUser.objects.create(
                username=username, email=email, role=self.faculty_role,
                institution=institution, first_name='Fac', last_name=username.title()
            )

        self.faculty_a1 = make_faculty('fac_a1', 'fac_a1@test.com', self.institution_a)
        self.faculty_a2 = make_faculty('fac_a2', 'fac_a2@test.com', self.institution_a)
        self.faculty_b1 = make_faculty('fac_b1', 'fac_b1@test.com', self.institution_b)

    def test_faculty_summary_only_returns_own_institution(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/faculty-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        emails = [item['email'] for item in response.data['results']]
        self.assertIn(self.faculty_a1.email, emails)
        self.assertIn(self.faculty_a2.email, emails)
        self.assertNotIn(self.faculty_b1.email, emails)

    def test_faculty_daily_summary_only_returns_own_institution(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/faculty-daily-summary/', {'date': '2026-08-01'})
        self.assertEqual(response.status_code, 200, response.data)
        emails = [item['email'] for item in response.data['results']]
        self.assertIn(self.faculty_a1.email, emails)
        self.assertIn(self.faculty_a2.email, emails)
        self.assertNotIn(self.faculty_b1.email, emails)

    def test_faculty_monthly_report_only_returns_own_institution(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/faculty-monthly-report/', {'year': 2026, 'month': 8})
        self.assertEqual(response.status_code, 200, response.data)
        names = [item['faculty_name'] for item in response.data['results']]
        self.assertIn(self.faculty_a1.get_full_name(), names)
        self.assertIn(self.faculty_a2.get_full_name(), names)
        self.assertNotIn(self.faculty_b1.get_full_name(), names)


class HindiFacultyScenarioTestMixin:
    """
    Common setup mirroring the reported Hindi faculty scenario:
    - a section whose course year belongs to a NON-current academic year
    - an elective (Hindi) taught by a dedicated faculty in that section
    - only some students registered for the elective
    - attendance recorded under the section's academic year
    """

    def setUp(self):
        super().setUp()
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.class_teacher = CustomUser.objects.create(
            username='teacher', email='teacher@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Class', last_name='Teacher'
        )
        self.hindi_faculty = CustomUser.objects.create(
            username='hindi', email='hindi@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Hindi', last_name='Faculty'
        )

        # Section's year (2026-2027) is NOT the flagged current year (2027-2028)
        self.section_ay = AcademicYear.objects.create(
            year='2026-2027', start_date='2026-06-01', end_date='2027-03-31', is_current=False
        )
        self.current_ay = AcademicYear.objects.create(
            year='2027-2028', start_date='2027-06-01', end_date='2028-03-31', is_current=True
        )

        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.section_ay, is_current=False
        )
        self.section = Section.objects.create(course_year=self.course_year, name='A')

        hindi_master = SubjectMaster.objects.create(code='01', name='Hindi')
        core_master = SubjectMaster.objects.create(code='ENG', name='English')
        self.hindi_cs = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )
        self.core_cs = CourseSubject.objects.create(
            course_year=self.course_year, subject=core_master, is_elective=False
        )

        FacultySubjectAllocation.objects.create(
            course_subject=self.hindi_cs, faculty=self.hindi_faculty,
            section=self.section, academic_year=self.section_ay
        )
        FacultySubjectAllocation.objects.create(
            course_subject=self.core_cs, faculty=self.class_teacher,
            section=self.section, academic_year=self.section_ay
        )

        def make_student(username, email, sid):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Stu', last_name=sid
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=self.section,
                academic_year=self.section_ay, admission_type='regular',
                date_of_birth='2008-01-01', gender='female', institution=self.institution
            )

        self.hindi_student = make_student('hindi_user', 'hstu@test.com', 'TC1001')
        self.other_student = make_student('other_user', 'ostu@test.com', 'TC1002')
        StudentSubjectRegistration.objects.create(
            student=self.hindi_student, course_subject=self.hindi_cs,
            academic_year=self.section_ay, institution=self.institution
        )

        self.today = timezone.localdate()
        self.session = Attendance.objects.create(
            section=self.section, date=self.today, academic_year=self.section_ay,
            faculty=self.hindi_faculty, course_subject=self.hindi_cs
        )
        AttendanceRecord.objects.create(
            attendance=self.session, student=self.hindi_student,
            status='present', institution=self.institution
        )


class FacultyElectiveScopingTests(HindiFacultyScenarioTestMixin, TestCase):

    def test_all_students_summary_lists_only_elective_students(self):
        client = auth_client(self.hindi_faculty)
        response = client.get('/api/attendance/all-students-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertNotIn(self.other_student.student_id, ids)

    def test_daily_summary_lists_only_elective_students(self):
        client = auth_client(self.hindi_faculty)
        response = client.get('/api/attendance/daily-summary/', {'date': self.today.isoformat()})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertNotIn(self.other_student.student_id, ids)

    def test_core_faculty_still_sees_whole_section(self):
        client = auth_client(self.class_teacher)
        response = client.get('/api/attendance/all-students-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertIn(self.other_student.student_id, ids)

    def test_defaulter_list_lists_only_elective_students(self):
        client = auth_client(self.hindi_faculty)
        response = client.get('/api/attendance/defaulter-list/', {'threshold': '101'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.hindi_student.student_id, ids)
        self.assertNotIn(self.other_student.student_id, ids)


class PerStudentAcademicYearResolutionTests(HindiFacultyScenarioTestMixin, TestCase):

    def test_student_summary_defaults_to_section_year(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/student-summary/', {'student_id': self.hindi_student.id})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertGreater(response.data['overall_percentage'], 0)

    def test_student_summary_includes_records_tagged_to_another_academic_year(self):
        other_year_date = date(2026, 10, 7)
        session = Attendance.objects.create(
            section=self.section,
            date=other_year_date,
            academic_year=self.current_ay,
            faculty=self.hindi_faculty,
            course_subject=self.hindi_cs,
        )
        AttendanceRecord.objects.create(
            attendance=session,
            student=self.hindi_student,
            status='present',
            institution=self.institution,
        )

        response = auth_client(self.hindi_student.user).get(
            '/api/attendance/student-summary/'
        )

        self.assertEqual(response.status_code, 200, response.data)
        hindi_row = next(
            row for row in response.data['subjects'] if row['subject_code'] == '01'
        )
        self.assertEqual(hindi_row['total_classes'], 2)
        self.assertEqual(hindi_row['present_count'], 2)

    def test_month_wise_defaults_to_section_year(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/month-wise/', {
            'student_id': self.hindi_student.id,
            'month': self.today.month,
            'year': self.today.year,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data.get(self.today.isoformat()), 'present')

    def test_student_month_wise_includes_dates_with_different_session_year(self):
        october_date = date(2026, 10, 5)
        session = Attendance.objects.create(
            section=self.section, date=october_date,
            academic_year=self.current_ay, faculty=self.hindi_faculty,
            course_subject=self.hindi_cs
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.hindi_student,
            status='present', institution=self.institution
        )

        response = auth_client(self.hindi_student.user).get(
            '/api/attendance/month-wise/',
            {
                'student_id': self.hindi_student.id,
                'month': 10,
                'year': 2026,
            },
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data.get(october_date.isoformat()), 'present')

    def test_student_monthly_report_returns_the_same_october_marks_as_website(self):
        october_dates = {
            date(2026, 10, 1): 'present',
            date(2026, 10, 6): 'medical_leave',
            date(2026, 10, 7): 'absent',
            date(2026, 10, 8): 'present',
        }
        for attendance_date, attendance_status in october_dates.items():
            session, _ = Attendance.objects.get_or_create(
                section=self.section,
                date=attendance_date,
                course_subject=self.hindi_cs,
                defaults={
                    'academic_year': self.section_ay,
                    'faculty': self.hindi_faculty,
                },
            )
            if session.academic_year_id != self.section_ay.id:
                session.academic_year = self.section_ay
                session.save(update_fields=['academic_year'])
            AttendanceRecord.objects.update_or_create(
                attendance=session,
                student=self.hindi_student,
                defaults={
                    'status': attendance_status,
                    'institution': self.institution,
                },
            )

        response = auth_client(self.hindi_student.user).get(
            '/api/attendance/monthly-report/',
            {'month': 10, 'year': 2026},
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['month'], 10)
        self.assertEqual(response.data['year'], 2026)
        self.assertEqual(len(response.data['results']), 1)
        row = response.data['results'][0]
        self.assertEqual(row['id'], self.hindi_student.id)
        for attendance_date, attendance_status in october_dates.items():
            self.assertEqual(
                row['daily_attendance'][attendance_date.isoformat()],
                attendance_status,
            )

    def test_student_daily_summary_counts_records_tagged_to_another_academic_year(self):
        attendance_date = date(2026, 10, 7)
        session = Attendance.objects.create(
            section=self.section,
            date=attendance_date,
            academic_year=self.current_ay,
            faculty=self.hindi_faculty,
            course_subject=self.hindi_cs,
        )
        AttendanceRecord.objects.create(
            attendance=session,
            student=self.hindi_student,
            status='absent',
            institution=self.institution,
        )

        response = auth_client(self.hindi_student.user).get(
            '/api/attendance/daily-summary/',
            {'date': attendance_date.isoformat()},
        )

        self.assertEqual(response.status_code, 200, response.data)
        row = response.data['results'][0]
        self.assertEqual(row['daily_status'], 'absent')
        self.assertEqual(row['overall_total_classes'], 2)
        self.assertEqual(row['overall_percentage'], 50)

    def test_month_wise_returns_only_the_requested_month(self):
        # A record in the month BEFORE the requested month must never leak
        # into the response — guards against any previous-month off-by-one.
        prev = self.today.replace(day=1) - timezone.timedelta(days=1)
        prev_session = Attendance.objects.create(
            section=self.section, date=prev, academic_year=self.section_ay,
            faculty=self.hindi_faculty, course_subject=self.hindi_cs
        )
        AttendanceRecord.objects.create(
            attendance=prev_session, student=self.hindi_student,
            status='present', institution=self.institution
        )

        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/month-wise/', {
            'student_id': self.hindi_student.id,
            'month': self.today.month,
            'year': self.today.year,
        })
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn(self.today.isoformat(), response.data)
        self.assertNotIn(prev.isoformat(), response.data)
        for date_str in response.data:
            self.assertEqual(int(date_str.split('-')[1]), self.today.month)
        self.assertEqual(len(response.data), 1)

    def test_all_students_summary_counts_use_section_year(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/all-students-summary/')
        self.assertEqual(response.status_code, 200, response.data)
        row = next(
            item for item in response.data['results']
            if item['student_id'] == self.hindi_student.student_id
        )
        self.assertEqual(row['total_classes'], 1)
        self.assertEqual(row['present_count'], 1)


class SubjectWiseAttendanceSessionTests(HindiFacultyScenarioTestMixin, TestCase):

    def test_section_wide_and_subject_sessions_coexist_same_day(self):
        # Yesterday is still within the markable window and has no session
        mark_date = (self.today - timezone.timedelta(days=1)).isoformat()

        teacher_client = auth_client(self.class_teacher)
        response = teacher_client.post('/api/attendance/', {
            'section': self.section.id,
            'date': mark_date,
            'academic_year': self.section_ay.id,
            'records': [
                {'student': self.other_student.id, 'status': 'present'},
                {'student': self.hindi_student.id, 'status': 'present'},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)

        hindi_client = auth_client(self.hindi_faculty)
        response = hindi_client.post('/api/attendance/', {
            'section': self.section.id,
            'date': mark_date,
            'academic_year': self.section_ay.id,
            'course_subject': self.hindi_cs.id,
            'records': [
                {'student': self.hindi_student.id, 'status': 'absent'},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.data)

        # Both sessions exist for the same section and date (restore the
        # institution context - the middleware clears it after requests)
        set_current_institution(self.institution)
        self.assertEqual(
            Attendance.objects.filter(section=self.section, date=mark_date).count(), 2
        )

    def test_duplicate_subject_session_rejected(self):
        client = auth_client(self.hindi_faculty)
        payload = {
            'section': self.section.id,
            'date': self.today.isoformat(),
            'academic_year': self.section_ay.id,
            'course_subject': self.hindi_cs.id,
            'records': [{'student': self.hindi_student.id, 'status': 'present'}],
        }
        response = client.post('/api/attendance/', payload, format='json')
        self.assertEqual(response.status_code, 400, response.data)

    def test_list_filters_by_course_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/attendance/', {
            'section': self.section.id,
            'date': self.today.isoformat(),
            'course_subject': self.hindi_cs.id,
        })
        self.assertEqual(response.status_code, 200, response.data)
        results = response.data['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['course_subject'], self.hindi_cs.id)


class AttendanceSubmissionNotificationTests(HindiFacultyScenarioTestMixin, TestCase):
    """Submitting attendance must notify the affected (absent)
    students and the responsible staff in-app and by email. WhatsApp is
    button-driven (no auto-send) and the API response exposes the student
    alert notification id for that button."""

    def _session(self, statuses):
        session = Attendance.objects.create(
            section=self.section, date=self.today, academic_year=self.section_ay,
            faculty=self.class_teacher, course_subject=self.core_cs
        )
        for student, status in statuses:
            AttendanceRecord.objects.create(
                attendance=session, student=student, status=status,
                institution=self.institution
            )
        return session

    def _submit(self, session, user=None):
        user = user or self.class_teacher
        client = auth_client(user)
        with mock.patch(
            'utils.whatsapp.send_notification_via_whatsapp',
            return_value={'success': True, 'sent': 1, 'details': []},
        ) as send_mock:
            response = client.post(f'/api/attendance/{session.id}/submit/')
        # The institution-aware middleware clears the context after the
        # request; restore it for ORM assertions below.
        set_current_institution(self.institution)
        return response, send_mock

    def test_submit_notifies_absent_students_and_staff(self):
        set_current_institution(self.institution)
        session = self._session([
            (self.hindi_student, 'absent'),
            (self.other_student, 'present'),
        ])

        response, send_mock = self._submit(session)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNotNone(response.data.get('notification_id'))

        student_notifs = Notification.objects.filter(
            notification_type='attendance', title__startswith='Attendance Alert'
        )
        self.assertEqual(student_notifs.count(), 1)
        student_ids = student_notifs.first().target_users
        self.assertIn(self.hindi_student.user_id, student_ids)
        self.assertNotIn(self.other_student.user_id, student_ids)
        self.assertIsNotNone(student_notifs.first().sent_at)

        staff_notifs = Notification.objects.filter(
            notification_type='attendance', title__startswith='Attendance Submitted'
        )
        self.assertEqual(staff_notifs.count(), 1)
        staff_ids = staff_notifs.first().target_users
        self.assertIn(self.super_admin.id, staff_ids)
        self.assertIn(self.class_teacher.id, staff_ids)

        # WhatsApp is NOT auto-sent - it is button-driven
        send_mock.assert_not_called()

    def test_submit_notifies_for_late_leave_and_medical(self):
        set_current_institution(self.institution)
        session = self._session([
            (self.hindi_student, 'late'),
            (self.other_student, 'leave'),
        ])

        response, _ = self._submit(session)
        self.assertEqual(response.status_code, 200, response.data)

        student_notif = Notification.objects.filter(
            notification_type='attendance', title__startswith='Attendance Alert'
        ).first()
        self.assertIsNotNone(student_notif)
        student_ids = student_notif.target_users
        self.assertIn(self.hindi_student.user_id, student_ids)
        self.assertIn(self.other_student.user_id, student_ids)

    def test_present_only_session_creates_no_notification(self):
        set_current_institution(self.institution)
        session = self._session([
            (self.hindi_student, 'present'),
            (self.other_student, 'present'),
        ])

        response, send_mock = self._submit(session)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Notification.objects.filter(notification_type='attendance').count(), 0)
        send_mock.assert_not_called()

    def test_resubmit_does_not_duplicate_notifications(self):
        set_current_institution(self.institution)
        session = self._session([(self.hindi_student, 'absent')])

        self._submit(session)
        second_response, send_mock = self._submit(session)
        self.assertEqual(second_response.status_code, 200, second_response.data)
        self.assertEqual(Notification.objects.filter(notification_type='attendance').count(), 2)
        send_mock.assert_not_called()

    def test_patch_status_submits_and_notifies(self):
        set_current_institution(self.institution)
        session = self._session([
            (self.hindi_student, 'late'),
            (self.other_student, 'present'),
        ])

        client = auth_client(self.class_teacher)
        with mock.patch(
            'utils.whatsapp.send_notification_via_whatsapp',
            return_value={'success': True, 'sent': 1, 'details': []},
        ) as send_mock:
            response = client.patch(
                f'/api/attendance/{session.id}/', {'status': 'submitted'}, format='json'
            )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(session.status, 'submitted')
        self.assertIsNotNone(session.submitted_at)

        student_notif = Notification.objects.filter(
            notification_type='attendance', title__startswith='Attendance Alert'
        ).first()
        self.assertIsNotNone(student_notif)
        self.assertIn(self.hindi_student.user_id, student_notif.target_users)
        self.assertNotIn(self.other_student.user_id, student_notif.target_users)
        self.assertEqual(
            Notification.objects.filter(notification_type='attendance').count(), 2
        )
        self.assertIsNotNone(response.data.get('notification_id'))
        send_mock.assert_not_called()

    def test_patch_submit_forbidden_for_non_creator(self):
        set_current_institution(self.institution)
        session = self._session([(self.hindi_student, 'absent')])

        client = auth_client(self.hindi_faculty)
        response = client.patch(
            f'/api/attendance/{session.id}/', {'status': 'submitted'}, format='json'
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(session.status, 'draft')
        self.assertEqual(Notification.objects.filter(notification_type='attendance').count(), 0)

    def test_patch_records_without_status_notifies_once(self):
        set_current_institution(self.institution)
        session = self._session([
            (self.hindi_student, 'late'),
            (self.other_student, 'present'),
        ])

        client = auth_client(self.class_teacher)
        with mock.patch(
            'utils.whatsapp.send_notification_via_whatsapp',
            return_value={'success': True, 'sent': 1, 'details': []},
        ) as send_mock:
            first = client.patch(
                f'/api/attendance/{session.id}/',
                {'records': [
                    {'student': self.hindi_student.id, 'status': 'late'},
                    {'student': self.other_student.id, 'status': 'present'},
                ]},
                format='json',
            )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(session.status, 'draft')
        self.assertIsNotNone(session.notified_at)
        self.assertEqual(Notification.objects.filter(notification_type='attendance').count(), 2)
        self.assertIsNotNone(first.data.get('notification_id'))
        send_mock.assert_not_called()

        with mock.patch(
            'utils.whatsapp.send_notification_via_whatsapp',
            return_value={'success': True, 'sent': 1, 'details': []},
        ) as send_mock:
            again = client.patch(
                f'/api/attendance/{session.id}/',
                {'records': [
                    {'student': self.hindi_student.id, 'status': 'present'},
                    {'student': self.other_student.id, 'status': 'present'},
                ]},
                format='json',
            )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(Notification.objects.filter(notification_type='attendance').count(), 2)
        send_mock.assert_not_called()

    def test_create_draft_notifies_absent_students(self):
        set_current_institution(self.institution)
        client = auth_client(self.class_teacher)
        with mock.patch(
            'utils.whatsapp.send_notification_via_whatsapp',
            return_value={'success': True, 'sent': 1, 'details': []},
        ) as send_mock:
            response = client.post('/api/attendance/', {
                'section': self.section.id,
                'date': self.today.isoformat(),
                'academic_year': self.section_ay.id,
                'records': [
                    {'student': self.hindi_student.id, 'status': 'absent'},
                    {'student': self.other_student.id, 'status': 'present'},
                ],
            }, format='json')
        set_current_institution(self.institution)

        self.assertEqual(response.status_code, 201, response.data)
        session = Attendance.objects.get(
            section=self.section, date=self.today, course_subject__isnull=True
        )
        self.assertEqual(session.status, 'draft')
        self.assertIsNotNone(session.notified_at)

        student_notif = Notification.objects.filter(
            notification_type='attendance', title__startswith='Attendance Alert'
        ).first()
        self.assertIsNotNone(student_notif)
        self.assertIn(self.hindi_student.user_id, student_notif.target_users)
        self.assertNotIn(self.other_student.user_id, student_notif.target_users)
        self.assertEqual(
            Notification.objects.filter(notification_type='attendance').count(), 2
        )
        self.assertIsNotNone(response.data.get('notification_id'))
        send_mock.assert_not_called()

    def test_create_with_submitted_status_notifies(self):
        set_current_institution(self.institution)
        client = auth_client(self.class_teacher)
        with mock.patch(
            'utils.whatsapp.send_notification_via_whatsapp',
            return_value={'success': True, 'sent': 1, 'details': []},
        ) as send_mock:
            response = client.post('/api/attendance/', {
                'section': self.section.id,
                'date': self.today.isoformat(),
                'academic_year': self.section_ay.id,
                'status': 'submitted',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'absent'},
                    {'student': self.other_student.id, 'status': 'present'},
                ],
            }, format='json')
        set_current_institution(self.institution)

        self.assertEqual(response.status_code, 201, response.data)
        session = Attendance.objects.get(
            section=self.section, date=self.today, course_subject__isnull=True
        )
        self.assertEqual(session.status, 'submitted')
        self.assertIsNotNone(session.submitted_at)

        student_notifs = Notification.objects.filter(
            notification_type='attendance', title__startswith='Attendance Alert'
        )
        self.assertEqual(student_notifs.count(), 1)
        self.assertIn(self.hindi_student.user_id, student_notifs.first().target_users)
        self.assertNotIn(self.other_student.user_id, student_notifs.first().target_users)
        self.assertEqual(
            Notification.objects.filter(notification_type='attendance').count(), 2
        )
        self.assertIsNotNone(response.data.get('notification_id'))
        send_mock.assert_not_called()

    def test_create_without_status_remains_draft(self):
        set_current_institution(self.institution)
        client = auth_client(self.class_teacher)
        response = client.post('/api/attendance/', {
            'section': self.section.id,
            'date': self.today.isoformat(),
            'academic_year': self.section_ay.id,
            'records': [{'student': self.hindi_student.id, 'status': 'present'}],
        }, format='json')
        set_current_institution(self.institution)

        self.assertEqual(response.status_code, 201, response.data)
        session = Attendance.objects.get(
            section=self.section, date=self.today, course_subject__isnull=True
        )
        self.assertEqual(session.status, 'draft')


class MonthlyAttendanceNotifyFlowTests(TestCase):
    """POST /api/attendance/monthly-report/notify/ must create one personalized
    notification per student with their own monthly percentage, support a single
    student and chunked bulk, and skip students with no attendance."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Monthly College', short_name='MC')
        set_current_institution(self.institution)

        self.admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.admin = CustomUser.objects.create(
            username='madmin', email='madmin@test.com', role=self.admin_role,
            institution=self.institution, first_name='Mon', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31', is_current=True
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

        def make_student(username, email, sid, phone=None):
            user = CustomUser.objects.create(
                username=username, email=email, phone=phone, role=self.student_role,
                institution=self.institution, first_name='Mon', last_name='Student'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=self.section, academic_year=self.academic_year,
                admission_type='regular', date_of_birth='2008-01-01',
                gender='female', institution=self.institution
            )

        self.student_a = make_student('mstu_a', 'mstu_a@test.com', 'MC9001', phone='9876543210')
        self.student_b = make_student('mstu_b', 'mstu_b@test.com', 'MC9002', phone='9876543211')

        # September 2025: student A attends 1 of 2 (50%), student B has no records.
        for day, status in ((1, 'present'), (2, 'absent')):
            session = Attendance.objects.create(
                section=self.section, date=f'2025-09-0{day}',
                academic_year=self.academic_year
            )
            AttendanceRecord.objects.create(
                attendance=session, student=self.student_a, status=status,
                institution=self.institution
            )

        self.url = '/api/attendance/monthly-report/notify/'

    def test_single_student_gets_personalized_percentage(self):
        client = auth_client(self.admin)
        with mock.patch(
            'utils.whatsapp.send_text_message',
            return_value={'success': True, 'status': 'sent',
                          'message_id': 'wamid-a', 'recipient': '+919876543210'},
        ):
            response = client.post(self.url, {
                'year': 2025, 'month': 9, 'student_id': self.student_a.id,
            }, format='json')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)

        set_current_institution(self.institution)
        notification = Notification.objects.filter(
            notification_type='attendance'
        ).order_by('-id').first()
        self.assertEqual(notification.target_users, [self.student_a.user_id])
        self.assertIn('50.0%', notification.message)

    def test_student_without_records_is_skipped(self):
        client = auth_client(self.admin)
        response = client.post(self.url, {
            'year': 2025, 'month': 9, 'student_id': self.student_b.id,
        }, format='json')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(response.data['skipped'], 1)

    def test_bulk_is_chunked_across_requests(self):
        # Add a record for student B so both are eligible.
        session = Attendance.objects.create(
            section=self.section, date='2025-09-03', academic_year=self.academic_year
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.student_b, status='present',
            institution=self.institution
        )

        client = auth_client(self.admin)
        with mock.patch(
            'utils.whatsapp.send_text_message',
            return_value={'success': True, 'status': 'sent',
                          'message_id': 'wamid-b', 'recipient': '+919876543211'},
        ):
            first = client.post(self.url, {'year': 2025, 'month': 9, 'limit': 1}, format='json')
            self.assertEqual(first.status_code, 200, first.data)
            self.assertEqual(first.data['count'], 1)
            self.assertFalse(first.data['done'])

            second = client.post(self.url, {
                'year': 2025, 'month': 9, 'limit': 1,
                'offset': first.data['next_offset'],
            }, format='json')
            self.assertEqual(second.status_code, 200, second.data)
            self.assertEqual(second.data['count'], 1)
            self.assertTrue(second.data['done'])

    def test_rejects_bad_month(self):
        client = auth_client(self.admin)
        response = client.post(self.url, {'year': 2025, 'month': 13}, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(Notification.objects.filter(notification_type='attendance').count(), 0)

<<<<<<< HEAD
    def test_students_sharing_a_phone_get_one_report(self):
        """Two accounts on one phone (e.g. siblings using a parent's number)
        must receive a single report per run, not one per account."""
        # Give student B records so both A and B are eligible...
        session = Attendance.objects.create(
            section=self.section, date='2025-09-03', academic_year=self.academic_year
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.student_b, status='present',
            institution=self.institution
        )
        # ...and add a third student who shares student A's phone.
        shared_user = CustomUser.objects.create(
            username='mstu_c', email='mstu_c@test.com', phone='9876543210',
            role=self.student_role, institution=self.institution,
            first_name='Mon', last_name='Student'
        )
        student_c = Student.objects.create(
            user=shared_user, student_id='MC9003', department=self.department,
            program=self.program, current_year=self.course_year,
            current_section=self.section, academic_year=self.academic_year,
            admission_type='regular', date_of_birth='2008-01-01',
            gender='female', institution=self.institution
        )
        AttendanceRecord.objects.create(
            attendance=session, student=student_c, status='present',
            institution=self.institution
        )

        client = auth_client(self.admin)
        with mock.patch(
            'utils.whatsapp.send_text_message',
            return_value={'success': True, 'status': 'sent',
                          'message_id': 'wamid-c', 'recipient': '+919876543210'},
        ) as send_text:
            response = client.post(self.url, {'year': 2025, 'month': 9}, format='json')

        self.assertEqual(response.status_code, 200, response.data)
        # Only two inboxes (A and B); C is collapsed into A's phone.
        self.assertEqual(response.data['count'], 2)
        self.assertEqual(response.data['skipped'], 1)
        self.assertEqual(send_text.call_count, 2)

    def test_rerun_skips_already_sent_month_unless_forced(self):
        """A retry after a timed-out request must not re-send the same month's
        report; ``force`` still allows a deliberate re-send."""
        session = Attendance.objects.create(
            section=self.section, date='2025-09-03', academic_year=self.academic_year
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.student_b, status='present',
            institution=self.institution
        )

        client = auth_client(self.admin)
        with mock.patch(
            'utils.whatsapp.send_text_message',
            return_value={'success': True, 'status': 'sent',
                          'message_id': 'wamid-r', 'recipient': '+919876543210'},
        ) as send_text:
            first = client.post(self.url, {'year': 2025, 'month': 9}, format='json')
            self.assertEqual(first.data['count'], 2, first.data)
            self.assertEqual(send_text.call_count, 2)

            # Same month again: everyone was already sent this month -> 0.
            second = client.post(self.url, {'year': 2025, 'month': 9}, format='json')
            self.assertEqual(second.data['count'], 0, second.data)
            self.assertEqual(second.data['skipped'], 2)
            self.assertEqual(send_text.call_count, 2)

            # force=True bypasses the idempotency guard.
            forced = client.post(
                self.url, {'year': 2025, 'month': 9, 'force': True}, format='json'
            )
            self.assertEqual(forced.data['count'], 2, forced.data)
            self.assertTrue(forced.data['forced'])
            self.assertEqual(send_text.call_count, 4)

        set_current_institution(self.institution)
        self.assertEqual(
            Notification.objects.filter(
                title='Attendance Report: September 2025'
            ).count(),
            4,
        )

=======

class AttendanceEditPermissionTests(HindiFacultyScenarioTestMixin, TestCase):
    """Editing attendance must work for the creator faculty on both draft and
    submitted sessions, remain editable once approved for faculty (their own or
    an allocated session) and super admin, and never be allowed for students."""

    def _session(self, status='submitted'):
        session = Attendance.objects.create(
            section=self.section, date=self.today, academic_year=self.section_ay,
            faculty=self.class_teacher, course_subject=self.core_cs, status=status,
            submitted_at=timezone.now() if status == 'submitted' else None,
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.hindi_student,
            status='present', remarks='', institution=self.institution
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.other_student,
            status='absent', remarks='', institution=self.institution
        )
        return session

    def test_creator_edits_submitted_records_and_remarks(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')

        client = auth_client(self.class_teacher)
        response = client.patch(
            f'/api/attendance/{session.id}/',
            {
                'remarks': 'Corrected after parent confirmation',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'absent',
                     'remarks': 'Left early'},
                    {'student': self.other_student.id, 'status': 'late',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        # Status must stay submitted - changing records must not regress to draft.
        self.assertEqual(session.status, 'submitted')
        self.assertEqual(session.remarks, 'Corrected after parent confirmation')
        self.assertEqual(
            session.records.get(student=self.hindi_student).status, 'absent'
        )
        self.assertEqual(
            session.records.get(student=self.hindi_student).remarks, 'Left early'
        )
        self.assertEqual(
            session.records.get(student=self.other_student).status, 'late'
        )

    def test_patch_submitted_without_status_does_not_resubmit(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')
        self.assertIsNotNone(session.submitted_at)

        client = auth_client(self.class_teacher)
        response = client.patch(
            f'/api/attendance/{session.id}/',
            {'records': [
                {'student': self.hindi_student.id, 'status': 'present'},
                {'student': self.other_student.id, 'status': 'absent'},
            ]},
            format='json',
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(session.status, 'submitted')
        # Only the original submission may have produced notifications.
        self.assertLessEqual(
            Notification.objects.filter(notification_type='attendance').count(), 2
        )

    def test_student_edit_denied(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')

        client = auth_client(self.hindi_student.user)
        response = client.patch(
            f'/api/attendance/{session.id}/',
            {'records': [
                {'student': self.hindi_student.id, 'status': 'absent'},
            ]},
            format='json',
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(
            session.records.get(student=self.hindi_student).status, 'present'
        )

    def test_student_delete_denied(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')

        response = auth_client(self.hindi_student.user).delete(
            f'/api/attendance/{session.id}/'
        )
        set_current_institution(self.institution)

        self.assertEqual(response.status_code, 403, response.data)
        self.assertTrue(Attendance.objects.filter(pk=session.pk).exists())

    def test_approved_session_editable_by_creator_faculty(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')

        approve = auth_client(self.super_admin).post(
            f'/api/attendance/{session.id}/approve/'
        )
        self.assertEqual(approve.status_code, 200, approve.data)

        set_current_institution(self.institution)
        client = auth_client(self.class_teacher)
        response = client.patch(
            f'/api/attendance/{session.id}/',
            {'records': [
                {'student': self.hindi_student.id, 'status': 'absent'},
                {'student': self.other_student.id, 'status': 'present'},
            ]},
            format='json',
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(session.status, 'approved')
        self.assertEqual(
            session.records.get(student=self.hindi_student).status, 'absent'
        )

    def test_approved_session_editable_by_super_admin(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')

        approve = auth_client(self.super_admin).post(
            f'/api/attendance/{session.id}/approve/'
        )
        self.assertEqual(approve.status_code, 200, approve.data)

        set_current_institution(self.institution)
        client = auth_client(self.super_admin)
        response = client.patch(
            f'/api/attendance/{session.id}/',
            {'records': [
                {'student': self.hindi_student.id, 'status': 'absent'},
                {'student': self.other_student.id, 'status': 'present'},
            ]},
            format='json',
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(session.status, 'approved')
        self.assertEqual(
            session.records.get(student=self.hindi_student).status, 'absent'
        )

    def test_submitted_delete_denied_by_other_faculty(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')

        response = auth_client(self.hindi_faculty).delete(
            f'/api/attendance/{session.id}/'
        )
        set_current_institution(self.institution)

        # hindi_faculty cannot even resolve the session (not the creator).
        self.assertEqual(response.status_code, 403, response.data)
        self.assertTrue(Attendance.objects.filter(pk=session.pk).exists())

    def test_session_remarks_round_trip_on_list_and_detail(self):
        set_current_institution(self.institution)
        session = self._session(status='submitted')
        session.remarks = 'Special conduct noted'
        session.save(update_fields=['remarks'])

        detail = auth_client(self.super_admin).get(
            f'/api/attendance/{session.id}/'
        )
        self.assertEqual(detail.status_code, 200, detail.data)
        self.assertEqual(detail.data['remarks'], 'Special conduct noted')

        listing = auth_client(self.super_admin).get('/api/attendance/', {
            'section': self.section.id,
            'date': self.today.isoformat(),
            'course_subject': self.core_cs.id,
        })
        self.assertEqual(listing.status_code, 200, listing.data)
        result = next(
            r for r in listing.data['results'] if r['id'] == session.id
        )
        self.assertEqual(result['remarks'], 'Special conduct noted')

    def test_app_shaped_create_then_web_lookup_and_edit(self):
        """A session created the way the mobile app does (subject + submitted
        status) is found by the exact key the website uses
        (section+date+course_subject+academic_year) and can then be edited from
        the website, with records and remarks round-tripping."""
        set_current_institution(self.institution)
        mark_date = (self.today - timezone.timedelta(days=1)).isoformat()

        created = auth_client(self.class_teacher).post(
            '/api/attendance/',
            {
                'section': self.section.id,
                'date': mark_date,
                'academic_year': self.section_ay.id,
                'course_subject': self.core_cs.id,
                'status': 'submitted',
                'remarks': 'Marked on mobile',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'absent',
                     'remarks': 'No show'},
                    {'student': self.other_student.id, 'status': 'present',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        self.assertEqual(created.status_code, 201, created.data)
        session_id = Attendance.objects.get(
            section=self.section, date=mark_date, course_subject=self.core_cs
        ).id

        listing = auth_client(self.class_teacher).get('/api/attendance/', {
            'section': self.section.id,
            'date': mark_date,
            'course_subject': self.core_cs.id,
            'academic_year': self.section_ay.id,
        })
        self.assertEqual(listing.status_code, 200, listing.data)
        match = next(
            (r for r in listing.data['results'] if r['id'] == session_id), None
        )
        self.assertIsNotNone(match)
        self.assertEqual(match['remarks'], 'Marked on mobile')

        edited = auth_client(self.class_teacher).patch(
            f'/api/attendance/{session_id}/',
            {
                'remarks': 'Corrected on website',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'present',
                     'remarks': 'Was actually present'},
                    {'student': self.other_student.id, 'status': 'absent',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        self.assertEqual(edited.status_code, 200, edited.data)

        session = Attendance.objects.get(pk=session_id)
        self.assertEqual(session.remarks, 'Corrected on website')
        self.assertEqual(
            session.records.get(student=self.hindi_student).status, 'present'
        )
        self.assertEqual(
            session.records.get(student=self.hindi_student).remarks,
            'Was actually present',
        )
        self.assertEqual(
            session.records.get(student=self.other_student).status, 'absent'
        )

    def test_web_shaped_create_then_app_shaped_edit(self):
        """A session created the way the website does can be edited with the
        mobile app's PATCH shape (`remarks` + `records` only, no status), which
        must not regress the session to draft."""
        set_current_institution(self.institution)
        session = self._session(status='submitted')

        response = auth_client(self.class_teacher).patch(
            f'/api/attendance/{session.id}/',
            {
                'remarks': 'Updated from app',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'absent',
                     'remarks': 'App remark'},
                    {'student': self.other_student.id, 'status': 'present',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(session.status, 'submitted')
        self.assertEqual(session.remarks, 'Updated from app')
        self.assertEqual(
            session.records.get(student=self.hindi_student).status, 'absent'
        )
        self.assertEqual(
            session.records.get(student=self.hindi_student).remarks, 'App remark'
        )

    def test_faculty_edit_overrides_approved_leave(self):
        """An explicit faculty edit wins over a student's approved leave — the
        record must not be silently forced back to 'leave'."""
        set_current_institution(self.institution)
        session = self._session(status='submitted')
        StudentLeave.objects.create(
            student=self.hindi_student, leave_type='sick',
            from_date=self.today, to_date=self.today, reason='Fever',
            status='approved', institution=self.institution,
        )

        response = auth_client(self.class_teacher).patch(
            f'/api/attendance/{session.id}/',
            {
                'records': [
                    {'student': self.hindi_student.id, 'status': 'present',
                     'remarks': ''},
                    {'student': self.other_student.id, 'status': 'absent',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        session.refresh_from_db()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            session.records.get(student=self.hindi_student).status, 'present'
        )

    def test_lookup_is_academic_year_agnostic(self):
        """The session list is found without an academic_year filter, and a
        duplicate create for the same (section, date, subject) is rejected —
        the reason clients must look up and edit rather than re-create."""
        set_current_institution(self.institution)
        # A legacy/mismatched-AY session: tagged with the *current* year, not
        # the section's own year.
        session = Attendance.objects.create(
            section=self.section, date=self.today, academic_year=self.current_ay,
            faculty=self.class_teacher, course_subject=self.core_cs,
            status='submitted', submitted_at=timezone.now(),
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.hindi_student, status='present',
            remarks='', institution=self.institution,
        )

        listing = auth_client(self.class_teacher).get('/api/attendance/', {
            'section': self.section.id,
            'date': self.today.isoformat(),
            'course_subject': self.core_cs.id,
            # academic_year deliberately omitted.
        })
        self.assertEqual(listing.status_code, 200, listing.data)
        ids = [r['id'] for r in listing.data['results']]
        self.assertIn(session.id, ids)

        duplicate = auth_client(self.class_teacher).post(
            '/api/attendance/',
            {
                'section': self.section.id,
                'date': self.today.isoformat(),
                'academic_year': self.section_ay.id,
                'course_subject': self.core_cs.id,
                'status': 'submitted',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'absent',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        self.assertEqual(duplicate.status_code, 400, duplicate.data)

    def test_faculty_can_view_and_edit_super_admin_created_session(self):
        """A session recorded by the super admin on the web (faculty=super
        admin) for the faculty's allocated section+subject must be visible and
        editable by that faculty — the web change reflects in the app."""
        set_current_institution(self.institution)
        mark_date = self.today.isoformat()

        created = auth_client(self.super_admin).post(
            '/api/attendance/',
            {
                'section': self.section.id,
                'date': mark_date,
                'academic_year': self.section_ay.id,
                'course_subject': self.core_cs.id,
                'status': 'submitted',
                'remarks': 'Marked by super admin on web',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'absent',
                     'remarks': ''},
                    {'student': self.other_student.id, 'status': 'present',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        self.assertEqual(created.status_code, 201, created.data)
        session_id = Attendance.objects.get(
            section=self.section, date=mark_date, course_subject=self.core_cs
        ).id

        listing = auth_client(self.class_teacher).get('/api/attendance/', {
            'section': self.section.id,
            'date': mark_date,
            'course_subject': self.core_cs.id,
        })
        self.assertEqual(listing.status_code, 200, listing.data)
        ids = [r['id'] for r in listing.data['results']]
        self.assertIn(session_id, ids)

        edited = auth_client(self.class_teacher).patch(
            f'/api/attendance/{session_id}/',
            {
                'remarks': 'Corrected by faculty in app',
                'records': [
                    {'student': self.hindi_student.id, 'status': 'present',
                     'remarks': ''},
                ],
            },
            format='json',
        )
        set_current_institution(self.institution)
        self.assertEqual(edited.status_code, 200, edited.data)
        self.assertEqual(
            AttendanceRecord.objects.get(
                attendance_id=session_id, student=self.hindi_student
            ).status,
            'present',
        )

    def test_faculty_cannot_access_foreign_section_session(self):
        """A session in a section the faculty is not allocated to stays hidden
        and is not editable."""
        set_current_institution(self.institution)
        foreign_section = Section.objects.create(
            course_year=self.course_year, name='B'
        )
        session = Attendance.objects.create(
            section=foreign_section, date=self.today,
            academic_year=self.section_ay, faculty=self.super_admin,
            course_subject=self.core_cs, status='submitted',
            submitted_at=timezone.now(),
        )
        AttendanceRecord.objects.create(
            attendance=session, student=self.hindi_student, status='present',
            remarks='', institution=self.institution,
        )

        listing = auth_client(self.class_teacher).get('/api/attendance/', {
            'section': foreign_section.id,
            'date': self.today.isoformat(),
            'course_subject': self.core_cs.id,
        })
        self.assertEqual(listing.status_code, 200, listing.data)
        ids = [r['id'] for r in listing.data['results']]
        self.assertNotIn(session.id, ids)

        detail = auth_client(self.class_teacher).get(
            f'/api/attendance/{session.id}/'
        )
        self.assertEqual(detail.status_code, 403, detail.data)

    def test_daily_summary_shows_latest_updated_status(self):
        """When a student has two subject sessions the same day, the daily
        summary shows a SINGLE status - the record most recently updated -
        so a later edit (here, the core session marked absent) wins over the
        older Hindi session (present)."""
        set_current_institution(self.institution)
        core_session = Attendance.objects.create(
            section=self.section, date=self.today, academic_year=self.section_ay,
            faculty=self.class_teacher, course_subject=self.core_cs,
            status='submitted',
        )
        AttendanceRecord.objects.create(
            attendance=core_session, student=self.hindi_student,
            status='absent', institution=self.institution,
        )
        AttendanceRecord.objects.create(
            attendance=core_session, student=self.other_student,
            status='present', institution=self.institution,
        )

        response = auth_client(self.super_admin).get(
            '/api/attendance/daily-summary/',
            {'date': self.today.isoformat(), 'academic_year_id': self.section_ay.id},
        )
        self.assertEqual(response.status_code, 200, response.data)

        # No subject-wise payload is emitted anymore.
        self.assertNotIn('subjects', response.data)

        hindi_row = next(
            r for r in response.data['results']
            if r['student_id'] == self.hindi_student.student_id
        )
        # Core session was written after the Hindi session, so its record is
        # the most recently updated one.
        self.assertEqual(hindi_row['daily_status'], 'absent')
        self.assertNotIn('subject_statuses', hindi_row)

        other_row = next(
            r for r in response.data['results']
            if r['student_id'] == self.other_student.student_id
        )
        self.assertEqual(other_row['daily_status'], 'present')

        # Stats count each student's single displayed status.
        self.assertEqual(response.data['stats']['present'], 1)
        self.assertEqual(response.data['stats']['absent'], 1)
        self.assertEqual(response.data['stats']['not_marked'], 0)

    def test_monthly_report_shows_latest_updated_status(self):
        """With several subjects on one day the monthly report shows the most
        recently updated record's status (no 'mixed' sentinel, no per-subject
        map)."""
        set_current_institution(self.institution)
        core_session = Attendance.objects.create(
            section=self.section, date=self.today, academic_year=self.section_ay,
            faculty=self.class_teacher, course_subject=self.core_cs,
            status='submitted',
        )
        AttendanceRecord.objects.create(
            attendance=core_session, student=self.hindi_student,
            status='absent', institution=self.institution,
        )
        # setUp already created a Hindi session for this date (present), but the
        # core session above is newer, so it wins.

        params = {
            'month': self.today.month,
            'year': self.today.year,
            'academic_year_id': self.section_ay.id,
        }

        response = auth_client(self.super_admin).get(
            '/api/attendance/monthly-report/', params
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotIn('subjects', response.data)

        row = next(
            r for r in response.data['results']
            if r['student_id'] == self.hindi_student.student_id
        )
        self.assertEqual(row['daily_attendance'][self.today.isoformat()], 'absent')
        self.assertNotIn('daily_subject_attendance', row)
>>>>>>> b3cd2c942d7182ffacf9f045061aba90ac1f1fd5
