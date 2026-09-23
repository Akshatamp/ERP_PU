from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear, Section,
    SubjectMaster, CourseSubject
)
from student.models import Student, StudentSubjectRegistration
from result.models import StudentPromotion
from fees.models import FeeComponent, FeeStructure, FeeAssignment


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class StudentResultsLanguageFilterTests(TestCase):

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

    def test_language_filter_returns_only_matching_students(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/result/grade-cards/student-results/', {
            'course_year': self.course_year.id,
            'language': 'KAN'
        })
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_details']['student_id'] for item in response.data]
        self.assertIn(self.kannada_student.student_id, ids)
        self.assertNotIn(self.no_language_student.student_id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/result/grade-cards/student-results/', {
            'course_year': self.course_year.id,
            'language': 'ENG'
        })
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_details']['student_id'] for item in response.data]
        self.assertNotIn(self.kannada_student.student_id, ids)


class PromotionListLanguageFilterTests(TestCase):

    def setUp(self):
        from result.models import StudentPromotion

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
        self.next_course_year = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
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

        for student in [self.kannada_student, self.no_language_student]:
            StudentPromotion.objects.create(
                student=student, from_year=self.course_year, to_year=self.next_course_year,
                academic_year=self.academic_year, institution=self.institution
            )

    def test_language_filter_returns_only_matching_promotions(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/result/promotions/', {'language': 'KAN'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertIn(self.kannada_student.student_id, ids)
        self.assertNotIn(self.no_language_student.student_id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/result/promotions/', {'language': 'ENG'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data['results']]
        self.assertNotIn(self.kannada_student.student_id, ids)


class PromotionUpcomingAcademicYearTests(TestCase):
    """
    Promotions are processed at the end of the current academic year, so the
    promotion target must be the UPCOMING academic year, and students must be
    fully paid (across all years) to be promoted.
    """

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Promotion College', short_name='PC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='promo_super', email='promo_super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        # Dates are relative to today so the suite stays wall-clock
        # independent: the current AY has already ENDED (30 days ago) and the
        # upcoming AY starts in 2 months
        today = timezone.now().date()
        self.current_ay = AcademicYear.objects.create(
            year='2025-26',
            start_date=today - timedelta(days=395),
            end_date=today - timedelta(days=30),
            is_current=True, status='active'
        )
        self.upcoming_ay = AcademicYear.objects.create(
            year='2026-27',
            start_date=today + timedelta(days=60),
            end_date=today + timedelta(days=425),
            is_current=False, status='upcoming'
        )

        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.current_ay, is_current=True
        )
        # Year-II of the slot the promoted batch moves into belongs to the
        # UPCOMING session (each session hosts its own Year-1 and Year-2 rows).
        self.year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
            academic_year=self.upcoming_ay
        )

        user = CustomUser.objects.create(
            username='promo_stu', email='promo_stu@test.com', role=self.student_role,
            institution=self.institution, first_name='Promo', last_name='Student'
        )
        self.student = Student.objects.create(
            user=user, student_id='PC7001', department=self.department,
            program=self.program, current_year=self.year1,
            academic_year=self.current_ay, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

    def process_payload(self):
        return {
            'from_course_year_id': self.year1.id,
            'to_course_year_id': self.year2.id,
            'academic_year_id': self.current_ay.id,  # deliberately wrong: server must ignore it
            'students': [{'student_id': self.student.id, 'promotion_status': 'promoted'}]
        }

    def make_fee_assignment(self, academic_year, year_number, amount, status='pending'):
        component = FeeComponent.objects.create(
            name=f'Tuition {academic_year.year}', code=f'TUIT{year_number}{academic_year.year[:4]}',
            institution=self.institution
        )
        structure = FeeStructure.objects.create(
            academic_year=academic_year, program=self.program, year_number=year_number,
            fee_component=component, amount=amount, institution=self.institution
        )
        return FeeAssignment.objects.create(
            student=self.student, fee_structure=structure,
            amount=amount, original_amount=amount, status=status,
            institution=self.institution
        )

    def test_process_targets_upcoming_academic_year(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['academic_year_id'], self.upcoming_ay.id)
        promo = StudentPromotion.objects.get(student=self.student)
        self.assertEqual(promo.academic_year, self.upcoming_ay)
        self.assertEqual(promo.status, 'pending')

    def test_process_blocked_before_current_year_ends(self):
        self.current_ay.end_date = timezone.now().date() + timedelta(days=5)
        self.current_ay.save()
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('still in progress', str(response.data['detail']))
        self.assertFalse(StudentPromotion.objects.filter(student=self.student).exists())

    def test_process_allowed_on_current_year_end_date(self):
        self.current_ay.end_date = timezone.now().date()
        self.current_ay.save()
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(StudentPromotion.objects.filter(student=self.student).exists())

    def test_process_blocked_without_current_academic_year(self):
        self.current_ay.is_current = False
        self.current_ay.save()
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('No current academic year', str(response.data['detail']))
        self.assertFalse(StudentPromotion.objects.filter(student=self.student).exists())

    def test_process_fails_without_upcoming_academic_year(self):
        # A college without a planned next session hosts its Year-II inside
        # the current session - so re-tag before removing the upcoming year
        # (academic years are PROTECTED once course years reference them).
        self.year2.academic_year = self.current_ay
        self.year2.save()
        self.upcoming_ay.delete()
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('upcoming', str(response.data['detail']).lower())
        self.assertFalse(StudentPromotion.objects.filter(student=self.student).exists())

    def test_process_blocks_student_with_outstanding_fees(self):
        self.make_fee_assignment(self.current_ay, 1, 10000, status='pending')
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.data.get('students_with_pending_fees'))
        self.assertFalse(StudentPromotion.objects.filter(student=self.student).exists())

    def test_process_allows_fees_preassigned_for_upcoming_year(self):
        # Fees already assigned for the promotion target year must not block
        self.make_fee_assignment(self.upcoming_ay, 2, 12000, status='pending')
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(StudentPromotion.objects.filter(student=self.student).exists())

    def test_approve_moves_student_into_upcoming_academic_year(self):
        client = auth_client(self.super_admin)
        client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        promo = StudentPromotion.objects.get(student=self.student)

        response = client.post('/api/result/promotions/approve/', {'promotion_ids': [promo.id]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)

        self.student.refresh_from_db()
        self.assertEqual(self.student.academic_year, self.upcoming_ay)
        self.assertEqual(self.student.current_year, self.year2)
        promo.refresh_from_db()
        self.assertEqual(promo.status, 'approved')

    def test_approve_skips_student_with_fees_added_after_processing(self):
        client = auth_client(self.super_admin)
        client.post('/api/result/promotions/process/', self.process_payload(), format='json')
        promo = StudentPromotion.objects.get(student=self.student)

        # Dues appear between processing and approval
        self.make_fee_assignment(self.current_ay, 1, 5000, status='pending')

        response = client.post('/api/result/promotions/approve/', {'promotion_ids': [promo.id]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data.get('skipped_with_pending_fees'))

        promo.refresh_from_db()
        self.assertEqual(promo.status, 'pending')
        self.student.refresh_from_db()
        self.assertEqual(self.student.academic_year, self.current_ay)
        self.assertEqual(self.student.current_year, self.year1)

class GraduationPromotionTests(TestCase):
    """When the FROM year is the program's final year, students graduate:
    submission creates 'passed' records (from == to) and approval sets the
    student's status to 'passed' without moving them anywhere."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Grad College', short_name='GC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='grad_super', email='grad_super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        today = timezone.now().date()
        self.current_ay = AcademicYear.objects.create(
            year='2025-26',
            start_date=today - timedelta(days=395),
            end_date=today - timedelta(days=30),
            is_current=True, status='active'
        )
        self.upcoming_ay = AcademicYear.objects.create(
            year='2026-27',
            start_date=today + timedelta(days=60),
            end_date=today + timedelta(days=425),
            is_current=False, status='upcoming'
        )

        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.current_ay, is_current=True
        )
        self.year2 = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
            academic_year=self.current_ay
        )

        user = CustomUser.objects.create(
            username='grad_stu', email='grad_stu@test.com', role=self.student_role,
            institution=self.institution, first_name='Grad', last_name='Student'
        )
        self.student = Student.objects.create(
            user=user, student_id='GC8001', department=self.department,
            program=self.program, current_year=self.year2,
            academic_year=self.current_ay, admission_type='regular',
            date_of_birth='2007-01-01', gender='female', institution=self.institution
        )
        from student.models import StudentAcademicRecord
        self.final_record = StudentAcademicRecord.objects.create(
            student=self.student, course_year=self.year2,
            academic_year=self.current_ay, institution=self.institution
        )

    def graduation_payload(self, to_year_id=None):
        return {
            'from_course_year_id': self.year2.id,
            'to_course_year_id': to_year_id if to_year_id is not None else self.year2.id,
            'students': [{'student_id': self.student.id, 'promotion_status': 'promoted'}]
        }

    def test_graduation_submission_creates_passed_record(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.graduation_payload(), format='json')
        self.assertEqual(response.status_code, 200, response.data)

        promo = StudentPromotion.objects.get(student=self.student)
        self.assertEqual(promo.promotion_status, 'passed')
        self.assertEqual(promo.from_year, self.year2)
        self.assertEqual(promo.to_year, self.year2)
        self.assertEqual(promo.academic_year, self.upcoming_ay)
        self.assertEqual(promo.status, 'pending')

    def test_graduation_defaults_to_year_when_omitted(self):
        client = auth_client(self.super_admin)
        payload = self.graduation_payload()
        payload['to_course_year_id'] = None
        response = client.post('/api/result/promotions/process/', payload, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        promo = StudentPromotion.objects.get(student=self.student)
        self.assertEqual(promo.to_year, self.year2)

    def test_graduation_rejects_different_to_year(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.graduation_payload(to_year_id=self.year1.id), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('final year', str(response.data['detail']))
        self.assertFalse(StudentPromotion.objects.filter(student=self.student).exists())

    def test_normal_promotion_rejects_from_equal_to(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', {
            'from_course_year_id': self.year1.id,
            'to_course_year_id': self.year1.id,
            'students': [{'student_id': self.student.id, 'promotion_status': 'promoted'}]
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('must differ', str(response.data['detail']))

    def test_approve_graduation_sets_passed_status(self):
        client = auth_client(self.super_admin)
        client.post('/api/result/promotions/process/', self.graduation_payload(), format='json')
        promo = StudentPromotion.objects.get(student=self.student)

        response = client.post('/api/result/promotions/approve/', {'promotion_ids': [promo.id]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)

        self.student.refresh_from_db()
        promo.refresh_from_db()
        self.assertEqual(self.student.status, 'passed')
        self.assertTrue(self.student.is_active)
        # Placement is unchanged - graduation does not move the student
        self.assertEqual(self.student.current_year, self.year2)
        self.assertEqual(self.student.academic_year, self.current_ay)
        self.assertEqual(promo.status, 'approved')

        self.final_record.refresh_from_db()
        self.assertEqual(self.final_record.result_status, 'completed')

    def test_approve_year1_promotion_is_not_graduation(self):
        """Regression: Year 1 -> Year 2 must NOT be treated as graduation
        (the old to_year-based check did). The student moves to Year 2 and
        their status must not become 'passed'."""
        # Put the student back in Year 1 for this scenario
        self.student.current_year = self.year1
        self.student.status = 'enrolled'
        self.student.save()

        promo = StudentPromotion.objects.create(
            student=self.student, from_year=self.year1, to_year=self.year2,
            academic_year=self.upcoming_ay, promotion_status='promoted',
            status='pending', institution=self.institution
        )

        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/approve/', {'promotion_ids': [promo.id]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)

        self.student.refresh_from_db()
        self.assertEqual(self.student.current_year, self.year2)
        self.assertEqual(self.student.academic_year, self.upcoming_ay)
        # Not graduation: status unchanged, NOT 'passed'
        self.assertEqual(self.student.status, 'enrolled')

        # No graduation alert notifications created
        from notification.models import Notification
        self.assertFalse(
            Notification.objects.filter(title__contains='Graduation').exists()
        )

    def test_graduation_without_upcoming_academic_year_uses_current(self):
        """Graduation completes the CURRENT year - it must not require an
        upcoming academic year to exist."""
        self.upcoming_ay.delete()

        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.graduation_payload(), format='json')
        self.assertEqual(response.status_code, 200, response.data)

        promo = StudentPromotion.objects.get(student=self.student)
        self.assertEqual(promo.promotion_status, 'passed')
        self.assertEqual(promo.academic_year, self.current_ay)

    def test_graduation_fee_hard_block_without_upcoming(self):
        """Even without an upcoming AY, outstanding dues still block
        graduation (no academic-year exclusion for graduation)."""
        self.upcoming_ay.delete()

        from fees.models import FeeComponent, FeeStructure, FeeAssignment
        structure = FeeStructure.objects.create(
            academic_year=self.current_ay, program=self.program, year_number=2,
            fee_component=FeeComponent.objects.create(
                name='Tuition', code='GC_TUIT_NU', institution=self.institution
            ),
            amount=5000, institution=self.institution
        )
        FeeAssignment.objects.create(
            student=self.student, fee_structure=structure,
            amount=5000, original_amount=5000, concession_amount=0,
            status='pending', institution=self.institution
        )

        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/process/', self.graduation_payload(), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.data.get('students_with_pending_fees'))
        self.assertFalse(StudentPromotion.objects.filter(student=self.student).exists())

    def test_approve_graduation_with_dues_left_pending(self):
        """Approval-time re-check: a graduation record whose dues were left
        unpaid is skipped, the student does not become 'passed'."""
        promo = StudentPromotion.objects.create(
            student=self.student, from_year=self.year2, to_year=self.year2,
            academic_year=self.current_ay, promotion_status='passed',
            status='pending', institution=self.institution
        )

        from fees.models import FeeComponent, FeeStructure, FeeAssignment
        structure = FeeStructure.objects.create(
            academic_year=self.current_ay, program=self.program, year_number=2,
            fee_component=FeeComponent.objects.create(
                name='Lab', code='GC_LAB_NU', institution=self.institution
            ),
            amount=1500, institution=self.institution
        )
        FeeAssignment.objects.create(
            student=self.student, fee_structure=structure,
            amount=1500, original_amount=1500, concession_amount=0,
            status='pending', institution=self.institution
        )

        client = auth_client(self.super_admin)
        response = client.post('/api/result/promotions/approve/', {'promotion_ids': [promo.id]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data.get('skipped_with_pending_fees'))

        promo.refresh_from_db()
        self.student.refresh_from_db()
        self.assertEqual(promo.status, 'pending')
        self.assertNotEqual(self.student.status, 'passed')
