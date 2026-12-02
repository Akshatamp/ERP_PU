from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from unittest import mock

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear,
    SubjectMaster, CourseSubject
)
from student.models import Student, StudentSubjectRegistration
from notification.models import Notification


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class FeeAssignmentLanguageFilterTests(TestCase):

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

    def test_language_filter_returns_only_matching_students(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/fees/fee-assignments/student-assignments/', {'language': 'KAN'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data]
        self.assertIn(self.kannada_student.student_id, ids)
        self.assertNotIn(self.no_language_student.student_id, ids)

    def test_language_filter_ignores_non_elective_core_subject(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/fees/fee-assignments/student-assignments/', {'language': 'ENG'})
        self.assertEqual(response.status_code, 200, response.data)
        ids = [item['student_id'] for item in response.data]
        self.assertNotIn(self.kannada_student.student_id, ids)


class PromotedStudentFeeAssignmentTests(TestCase):
    """
    Fee totals on the Fee Assignment page must be scoped to the selected
    course year, and bulk assignment must skip promoted students.
    """

    def setUp(self):
        from fees.models import FeeComponent, FeeStructure, FeeAssignment, FeePayment

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Fee College', short_name='FC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@fee.com', role=self.super_admin_role,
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

        self.tuition = FeeComponent.objects.create(name='Tuition Fee', code='TUT')
        self.fs_year1 = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=self.tuition, amount=50000
        )
        self.fs_year2 = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=2,
            fee_component=self.tuition, amount=55000
        )

        def make_student(username, email, sid, current_year):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Fee', last_name='Test'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=current_year,
                academic_year=self.academic_year, admission_type='regular',
                date_of_birth='2008-01-01', gender='female', institution=self.institution
            )

        # Promoted student: now in Year 2, Year-1 fees fully paid, no Year-2 fees
        self.promoted_student = make_student('promoted', 'promoted@fee.com', 'FC2001', self.year2)
        paid_assignment = FeeAssignment.objects.create(
            student=self.promoted_student, fee_structure=self.fs_year1,
            amount=50000, original_amount=50000, status='paid',
            institution=self.institution
        )
        FeePayment.objects.create(
            receipt_number='RCP-PROM-001', student=self.promoted_student,
            fee_assignment=paid_assignment, amount_paid=50000,
            institution=self.institution
        )
        # Promoted students keep their Year-1 academic record (and get a Year-2 one)
        from student.models import StudentAcademicRecord
        StudentAcademicRecord.objects.create(
            student=self.promoted_student, course_year=self.year1,
            academic_year=self.academic_year, institution=self.institution
        )
        StudentAcademicRecord.objects.create(
            student=self.promoted_student, course_year=self.year2,
            academic_year=self.academic_year, institution=self.institution
        )

        # Another promoted student with NO fees at all
        self.promoted_no_fees = make_student('promoted2', 'promoted2@fee.com', 'FC2002', self.year2)

        # Regular Year-1 student (control)
        self.year1_student = make_student('regular', 'regular@fee.com', 'FC2003', self.year1)
        StudentAcademicRecord.objects.create(
            student=self.year1_student, course_year=self.year1,
            academic_year=self.academic_year, institution=self.institution
        )

    def _get_row(self, response, student):
        return next(item for item in response.data if item['id'] == student.id)

    def test_year2_view_shows_promoted_student_as_not_assigned(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/fees/fee-assignments/student-assignments/', {
            'course_year': self.year2.id,
            'academic_year': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)

        row = self._get_row(response, self.promoted_student)
        # Year-1 totals must NOT leak into the Year-2 view
        self.assertEqual(row['total_assigned'], 0)
        self.assertEqual(row['total_paid'], 0)
        self.assertEqual(row['current_year'], self.year2.id)

    def test_year1_view_shows_scoped_year1_totals_for_promoted_student(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/fees/fee-assignments/student-assignments/', {
            'course_year': self.year1.id,
            'academic_year': self.academic_year.id,
        })
        self.assertEqual(response.status_code, 200, response.data)

        row = self._get_row(response, self.promoted_student)
        self.assertEqual(row['total_assigned'], 50000)
        self.assertEqual(row['total_paid'], 50000)
        # current_year still Year 2 → frontend disables the assign button
        self.assertEqual(row['current_year'], self.year2.id)

    def test_bulk_year1_assign_skips_promoted_students(self):
        from fees.models import FeeAssignment

        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-assignments/bulk-assign/', {
            'program_id': self.program.id,
            'year_number': 1,
            'academic_year_id': self.academic_year.id,
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        # The institution-aware middleware clears the context after the
        # request; restore it for ORM assertions below.
        set_current_institution(self.institution)

        # Regular Year-1 student gets the Year-1 fee
        self.assertTrue(
            FeeAssignment.objects.filter(
                student=self.year1_student, fee_structure=self.fs_year1
            ).exists()
        )
        # Promoted students (now in Year 2) are NOT targeted by Year-1 bulk assign
        self.assertFalse(
            FeeAssignment.objects.filter(
                student=self.promoted_no_fees, fee_structure=self.fs_year1
            ).exists()
        )

    def test_student_summary_includes_year_fields(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/fees/fee-payments/student-summary/', {
            'student_id': self.promoted_student.id
        })
        self.assertEqual(response.status_code, 200, response.data)

        # Toggle default comes from the student's current year
        self.assertEqual(response.data['current_year_number'], 2)

        # Each assignment is tagged with its fee year
        assignments = response.data['fee_assignments']
        self.assertTrue(len(assignments) > 0)
        self.assertEqual(assignments[0]['year_number'], 1)
        self.assertEqual(assignments[0]['year_label'], 'Year I')

        # Per-year stats drive the Year 1 / Year 2 summary-card toggle
        year_stats = response.data['year_stats']
        self.assertEqual(year_stats['1']['total_assigned'], 50000)
        self.assertEqual(year_stats['1']['total_paid'], 50000)
        self.assertEqual(year_stats['1']['total_balance'], 0)
        self.assertEqual(year_stats['1']['total_refunded'], 0)
        self.assertNotIn('2', year_stats)

    def test_fee_assignment_list_includes_year_fields(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/fees/fee-assignments/', {'student': self.promoted_student.id})
        self.assertEqual(response.status_code, 200, response.data)

        results = response.data['results'] if isinstance(response.data, dict) else response.data
        self.assertTrue(len(results) > 0)
        for row in results:
            self.assertIn('year_number', row)
            self.assertIn('year_label', row)
        self.assertEqual({row['year_number'] for row in results}, {1})


class ConcessionClampTests(TestCase):
    """
    Concessions must reduce the fee amount on create AND edit, and can
    never exceed the fee structure amount (clamped, never negative).
    """

    def setUp(self):
        from fees.models import FeeComponent, FeeStructure

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Clamp College', short_name='CL')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.accountant_role = Role.objects.create(name='accountant', hierarchy_level=3)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super', email='super@clamp.com', role=self.super_admin_role,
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
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )

        tuition = FeeComponent.objects.create(name='Tuition Fee', code='TUT')
        self.fs = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=tuition, amount=50000
        )

        user = CustomUser.objects.create(
            username='student', email='student@clamp.com', role=self.student_role,
            institution=self.institution, first_name='Fee', last_name='Student'
        )
        self.student = Student.objects.create(
            user=user, student_id='CL2001', department=self.department,
            program=self.program, current_year=self.course_year,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

    def _payload(self, **overrides):
        payload = {
            'student': self.student.id,
            'fee_structure': self.fs.id,
            'concession_amount': 0,
            'concession_reason': '',
        }
        payload.update(overrides)
        return payload

    def test_create_with_valid_concession_reduces_amount(self):
        from fees.models import FeeAssignment

        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-assignments/', self._payload(
            concession_amount=10000, concession_reason='Merit scholarship'
        ), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        # The institution-aware middleware clears the context after the
        # request; restore it for ORM assertions below.
        set_current_institution(self.institution)

        assignment = FeeAssignment.objects.get(student=self.student, fee_structure=self.fs)
        self.assertEqual(float(assignment.original_amount), 50000)
        self.assertEqual(float(assignment.concession_amount), 10000)
        self.assertEqual(float(assignment.amount), 40000)

    def test_create_clamps_concession_exceeding_fee_amount(self):
        from fees.models import FeeAssignment

        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-assignments/', self._payload(
            concession_amount=60000
        ), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        set_current_institution(self.institution)

        assignment = FeeAssignment.objects.get(student=self.student, fee_structure=self.fs)
        # Clamped to the fee amount; final amount floors at 0, never negative
        self.assertEqual(float(assignment.concession_amount), 50000)
        self.assertEqual(float(assignment.amount), 0)

    def test_edit_concession_rejected_after_assignment(self):
        """Fee heads are frozen once assigned — concession edits are refused."""
        from fees.models import FeeAssignment

        assignment = FeeAssignment.objects.create(
            student=self.student, fee_structure=self.fs,
            amount=50000, original_amount=50000, status='paid',
            institution=self.institution
        )

        client = auth_client(self.super_admin)
        response = client.put(
            f'/api/fees/fee-assignments/{assignment.id}/',
            self._payload(concession_amount=15000), format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)

        assignment.refresh_from_db()
        self.assertEqual(float(assignment.concession_amount), 0)
        self.assertEqual(float(assignment.amount), 50000)
        self.assertEqual(assignment.status, 'paid')

    def test_edit_clamps_over_limit_concession_blocked(self):
        from fees.models import FeeAssignment

        assignment = FeeAssignment.objects.create(
            student=self.student, fee_structure=self.fs,
            amount=50000, original_amount=50000,
            institution=self.institution
        )

        client = auth_client(self.super_admin)
        response = client.put(f'/api/fees/fee-assignments/{assignment.id}/',
                              self._payload(concession_amount=80000), format='json')
        self.assertEqual(response.status_code, 400, response.data)

        assignment.refresh_from_db()
        self.assertEqual(float(assignment.concession_amount), 0)
        self.assertEqual(float(assignment.amount), 50000)

    def test_negative_concession_rejected(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-assignments/', self._payload(
            concession_amount=-500
        ), format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('concession_amount', response.data)

    def test_format_rs(self):
        from fees.views import _format_rs
        self.assertEqual(_format_rs(50000), 'Rs. 50,000.00')
        self.assertEqual(_format_rs(1234567.8), 'Rs. 12,34,567.80')
        self.assertEqual(_format_rs(0), 'Rs. 0.00')
        self.assertEqual(_format_rs(-25000), 'Rs. -25,000.00')


class FeePaymentMinimumTests(TestCase):
    """
    Minimum payment on fee collection is Total Due / 4:

    - base = the PENDING balance (remaining due) of the fee year(s) being
      paid, not the gross assigned amount, so the minimum shrinks with each
      installment and paying off a small final balance always passes
    - scope = the fee year(s) the payment targets, matching the Year 1 /
      Year 2 toggle of the collection screen
    - applies to both the bulk payment_components path and the legacy
      single-assignment path
    """

    def setUp(self):
        from fees.models import FeeComponent, FeeStructure, FeeAssignment

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Payment College', short_name='PC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='pay_super', email='pay_super@fee.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31', is_current=True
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

        self.tuition = FeeComponent.objects.create(name='Tuition Fee', code='TUT')
        self.exam = FeeComponent.objects.create(name='Exam Fee', code='EXAM')

        # Year 1: total assigned/due 24000 -> minimum payment 6000
        self.fs1_tuition = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=self.tuition, amount=20000
        )
        self.fs1_exam = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=self.exam, amount=4000
        )
        # Year 2: total due 8000 -> minimum payment 2000
        self.fs2_tuition = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=2,
            fee_component=self.tuition, amount=8000
        )

        user = CustomUser.objects.create(
            username='pay_stu', email='pay_stu@fee.com', role=self.student_role,
            institution=self.institution, first_name='Pay', last_name='Student'
        )
        self.student = Student.objects.create(
            user=user, student_id='PC8001', department=self.department,
            program=self.program, current_year=self.year1,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

        self.a1_tuition = FeeAssignment.objects.create(
            student=self.student, fee_structure=self.fs1_tuition,
            amount=20000, original_amount=20000, institution=self.institution
        )
        self.a1_exam = FeeAssignment.objects.create(
            student=self.student, fee_structure=self.fs1_exam,
            amount=4000, original_amount=4000, institution=self.institution
        )
        self.a2_tuition = FeeAssignment.objects.create(
            student=self.student, fee_structure=self.fs2_tuition,
            amount=8000, original_amount=8000, institution=self.institution
        )

    def bulk_payload(self, components):
        return {
            'student': self.student.id,
            'payment_mode': 'cash',
            'payment_components': [
                {'fee_assignment': assignment_id, 'amount_paid': str(amount)}
                for assignment_id, amount in components
            ]
        }

    def legacy_payload(self, assignment_id, amount):
        return {
            'student': self.student.id,
            'fee_assignment': assignment_id,
            'amount_paid': str(amount),
            'payment_mode': 'cash'
        }

    def test_bulk_payment_below_minimum_rejected(self):
        # Year 1 due 24000 -> min 6000; paying 5999 must fail
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.bulk_payload([(self.a1_tuition.id, 5999)]), format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Minimum payment amount', str(response.data))

    def test_bulk_payment_at_minimum_succeeds(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.bulk_payload([(self.a1_tuition.id, 6000)]), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.a1_tuition.refresh_from_db()
        self.assertEqual(self.a1_tuition.status, 'partially_paid')

    def test_minimum_uses_full_year_due_not_selected_rows(self):
        # Selecting only the 4000 exam row cannot lower the minimum below
        # 24000 / 4 = 6000
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.bulk_payload([(self.a1_exam.id, 4000)]), format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Minimum payment amount', str(response.data))

    def test_minimum_scoped_to_year_being_paid(self):
        # Year 2 due 8000 -> min 2000 (NOT all-years 32000 / 4 = 8000)
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.bulk_payload([(self.a2_tuition.id, 1500)]), format='json')
        self.assertEqual(response.status_code, 400, response.data)

        response = client.post('/api/fees/fee-payments/',
                               self.bulk_payload([(self.a2_tuition.id, 2000)]), format='json')
        self.assertEqual(response.status_code, 201, response.data)

    def test_final_small_balance_full_payoff_allowed(self):
        from fees.models import FeePayment, FeeAssignment

        # First installment: 20000 clears tuition, leaving only 4000 due
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.bulk_payload([(self.a1_tuition.id, 20000)]), format='json')
        self.assertEqual(response.status_code, 201, response.data)

        # Remaining year-1 due is 4000 (min would be 1000): paying the whole
        # 4000 balance must succeed
        response = client.post('/api/fees/fee-payments/',
                               self.bulk_payload([(self.a1_exam.id, 4000)]), format='json')
        self.assertEqual(response.status_code, 201, response.data)

        self.a1_exam.refresh_from_db()
        self.assertEqual(self.a1_exam.status, 'paid')

    def test_legacy_payment_below_minimum_rejected(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.legacy_payload(self.a1_tuition.id, 5000), format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Minimum payment amount', str(response.data))

    def test_legacy_payment_overpayment_rejected(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.legacy_payload(self.a1_tuition.id, 25000), format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('exceeds remaining balance', str(response.data))

    def test_legacy_payment_at_minimum_succeeds(self):
        client = auth_client(self.super_admin)
        response = client.post('/api/fees/fee-payments/',
                               self.legacy_payload(self.a1_tuition.id, 6000), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.a1_tuition.refresh_from_db()
        self.assertEqual(self.a1_tuition.status, 'partially_paid')


class PaymentHistoryYearNumberTests(TestCase):
    """
    The student-summary payments must carry the course year (year_number) so
    the Fee Collection / Fee Summary Year 1 / Year 2 toggle can filter the
    payment history.
    """

    def setUp(self):
        from fees.models import FeeComponent, FeeStructure, FeeAssignment, FeePayment

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Year College', short_name='YC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='super_y', email='super@year.com', role=self.super_admin_role,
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

        self.tuition = FeeComponent.objects.create(name='Tuition Fee', code='TUT')
        self.fs_year1 = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=self.tuition, amount=50000
        )
        self.fs_year2 = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=2,
            fee_component=self.tuition, amount=55000
        )

        user = CustomUser.objects.create(
            username='year_stu', email='yearstu@test.com', role=self.student_role,
            institution=self.institution, first_name='Year', last_name='Student'
        )
        self.student = Student.objects.create(
            user=user, student_id='YC1001', department=self.department,
            program=self.program, current_year=self.year2,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

        self.a_year1 = FeeAssignment.objects.create(
            student=self.student, fee_structure=self.fs_year1,
            amount=50000, original_amount=50000, status='paid',
            institution=self.institution
        )
        self.a_year2 = FeeAssignment.objects.create(
            student=self.student, fee_structure=self.fs_year2,
            amount=55000, original_amount=55000, status='pending',
            institution=self.institution
        )
        self.p_year1 = FeePayment.objects.create(
            receipt_number='RCP-Y1-001', student=self.student,
            fee_assignment=self.a_year1, amount_paid=50000,
            institution=self.institution
        )
        self.p_year2 = FeePayment.objects.create(
            receipt_number='RCP-Y2-001', student=self.student,
            fee_assignment=self.a_year2, amount_paid=20000,
            institution=self.institution
        )

    def test_summary_payments_expose_year_number(self):
        client = auth_client(self.super_admin)
        response = client.get('/api/fees/fee-payments/student-summary/', {'student_id': self.student.id})
        self.assertEqual(response.status_code, 200, response.data)

        payments = response.data['payments']
        by_receipt = {p['receipt_number']: p for p in payments}
        self.assertEqual(by_receipt['RCP-Y1-001']['year_number'], 1)
        self.assertEqual(by_receipt['RCP-Y2-001']['year_number'], 2)

    def test_fee_payment_detail_exposes_year_number(self):
        client = auth_client(self.super_admin)
        response = client.get(f'/api/fees/fee-payments/{self.p_year1.id}/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['year_number'], 1)


class FeeAssignmentNotificationTests(TestCase):
    """Assigning/reassigning fees notifies the student + finance roles."""

    def setUp(self):
        from fees.models import FeeComponent, FeeStructure

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Notify College', short_name='NC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.admin_staff_role = Role.objects.create(name='admin_staff', hierarchy_level=2)
        self.accountant_role = Role.objects.create(name='accountant', hierarchy_level=3)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='notify_super', email='notify_super@fee.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.admin_staff = CustomUser.objects.create(
            username='notify_staff', email='notify_staff@fee.com', role=self.admin_staff_role,
            institution=self.institution, first_name='Staff', last_name='Finance'
        )
        self.accountant = CustomUser.objects.create(
            username='notify_acct', email='notify_acct@fee.com', role=self.accountant_role,
            institution=self.institution, first_name='Acct', last_name='Finance'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.year1 = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        self.tuition = FeeComponent.objects.create(name='Tuition Fee', code='TUT')
        self.fs_tuition = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=self.tuition, amount=20000, due_date='2025-09-30'
        )

        user = CustomUser.objects.create(
            username='notify_stu', email='notify_stu@fee.com', role=self.student_role,
            institution=self.institution, first_name='Note', last_name='Student'
        )
        self.student = Student.objects.create(
            user=user, student_id='NC8001', department=self.department,
            program=self.program, current_year=self.year1,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )

    def _post_assignment(self, client, payload):
        """POST an assignment, then restore the test's institution context
        (InstitutionMiddleware clears it after every request)."""
        response = client.post('/api/fees/fee-assignments/', payload, format='json')
        set_current_institution(self.institution)
        return response

    def _fee_notifications(self):
        from notification.models import Notification
        return Notification.objects.filter(notification_type='fee').order_by('id')

    def test_assigning_fee_notifies_student_and_finance_roles(self):
        from notification.models import EmailMessage

        client = auth_client(self.super_admin)
        response = self._post_assignment(client, {
            'student': self.student.id,
            'fee_structure': self.fs_tuition.id,
        })
        self.assertEqual(response.status_code, 201, response.data)

        notifications = self._fee_notifications()
        self.assertEqual(notifications.count(), 1)
        notification = notifications.first()
        self.assertTrue(notification.title.startswith('Fee Assigned'))
        self.assertEqual(notification.target_users, [self.student.user_id])
        for role in ('super_admin', 'admin_staff', 'accountant'):
            self.assertIn(role, notification.target_roles)
        self.assertEqual(notification.sent_by_id, self.super_admin.id)

        # Student + the three finance roles all got an email copy
        emails = set(EmailMessage.objects.filter(notification=notification).values_list('email', flat=True))
        self.assertEqual(
            emails,
            {'notify_stu@fee.com', 'notify_super@fee.com', 'notify_staff@fee.com', 'notify_acct@fee.com'},
        )

    def test_reassign_same_terms_is_rejected(self):
        client = auth_client(self.super_admin)
        payload = {'student': self.student.id, 'fee_structure': self.fs_tuition.id}
        self.assertEqual(self._post_assignment(client, payload).status_code, 201)
        self.assertEqual(self._fee_notifications().count(), 1)

        # Re-assigning an existing (student, head) pair is now refused
        self.assertEqual(self._post_assignment(client, payload).status_code, 400)
        self.assertEqual(self._fee_notifications().count(), 1)

    def test_reassign_with_concession_is_rejected(self):
        client = auth_client(self.super_admin)
        payload = {'student': self.student.id, 'fee_structure': self.fs_tuition.id}
        self.assertEqual(self._post_assignment(client, payload).status_code, 201)

        payload['concession_amount'] = '2000.00'
        payload['concession_reason'] = 'Sports quota'
        self.assertEqual(self._post_assignment(client, payload).status_code, 400)
        self.assertEqual(self._fee_notifications().count(), 1)

    def test_status_only_update_does_not_notify(self):
        from fees.models import FeeAssignment

        client = auth_client(self.super_admin)
        payload = {'student': self.student.id, 'fee_structure': self.fs_tuition.id}
        self.assertEqual(self._post_assignment(client, payload).status_code, 201)

        assignment = FeeAssignment.objects.get(student=self.student, fee_structure=self.fs_tuition)
        assignment.status = 'paid'
        assignment.save(update_fields=['status'])
        self.assertEqual(self._fee_notifications().count(), 1)


class PaymentReceiptNotificationTests(TestCase):
    """The payment receipt notification must never silently drop the PDF.

    The bytes generated by generate_fee_receipt_pdf are handed directly to the
    WhatsApp + email senders (bypassing the media FileField), so a media-dir
    write failure on the host can no longer strip the receipt from every
    channel; any storage failure is recorded on the notification as
    attachment_error instead of being swallowed."""

    def setUp(self):
        from fees.models import FeeComponent, FeeStructure, FeeAssignment

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Receipt College', short_name='RC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.super_admin = CustomUser.objects.create(
            username='rc_super', email='rc_super@fee.com', role=self.super_admin_role,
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
        user = CustomUser.objects.create(
            username='rc_stu', email='rc_stu@fee.com', role=self.student_role,
            institution=self.institution, first_name='Receipt', last_name='Student'
        )
        self.student = Student.objects.create(
            user=user, student_id='RC8001', department=self.department,
            program=self.program, current_year=self.course_year,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )
        fee_structure = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=FeeComponent.objects.create(name='Tuition Fee', code='RC-TUT'),
            amount=20000
        )
        self.assignment = FeeAssignment.objects.create(
            student=self.student, fee_structure=fee_structure,
            amount=20000, original_amount=20000, institution=self.institution
        )

    def _make_payment(self, amount=20000):
        from fees.models import FeePayment
        return FeePayment.objects.create(
            student=self.student, fee_assignment=self.assignment, amount_paid=amount,
            payment_mode='cash', status='successful', receipt_number='RCP-RC-001',
            collected_by=self.super_admin
        )

    @mock.patch('fees.views.generate_fee_receipt_pdf',
                return_value=(b'%PDF-RECEIPT', 'fee_receipt_RCP-RC-001.pdf'))
    @mock.patch('fees.signals._send_email_for_notification',
                return_value={'success': True})
    def test_pdf_rides_along_in_memory_even_if_media_save_fails(
            self, send_em, gen_pdf):
        """A media disk write failure must not strip the receipt: the in-memory
        bytes are still handed to the email sender and the failure is recorded."""
        from django.db.models.fields.files import FieldFile

        with mock.patch.object(FieldFile, 'save',
                               side_effect=OSError('disk full')):
            self._make_payment()

        notification = Notification.objects.get(title__startswith='Payment Received')
        notification.refresh_from_db()
        self.assertIn('PDF saved to media failed', notification.attachment_error)

        # A "Fee Settled" alert also fires for the fully-paid head, so the
        # receipt notification is just one of the email sends.
        self.assertTrue(Notification.objects.filter(title__startswith='Fee Settled').exists())
        send_em.assert_any_call(
            notification, attachment=('fee_receipt_RCP-RC-001.pdf', b'%PDF-RECEIPT'),
            template_name='emails/payment_receipt_email.html',
            context=mock.ANY,
        )
        # Student-facing notifications never get the two-page print version.
        gen_pdf.assert_called_once_with(mock.ANY, self.institution, student_only=True)

    @mock.patch('fees.views.generate_fee_receipt_pdf',
                side_effect=RuntimeError('boom'))
    @mock.patch('fees.signals._send_email_for_notification',
                return_value={'success': True})
    def test_pdf_generation_failure_recorded_and_sends_still_attempted(
            self, send_em, gen_pdf):
        """Even if PDF generation itself fails, the email still fires
        (without an attachment) and the error is recorded."""
        self._make_payment()

        notification = Notification.objects.get(title__startswith='Payment Received')
        notification.refresh_from_db()
        self.assertIn('PDF generation failed', notification.attachment_error)
        self.assertTrue(Notification.objects.filter(title__startswith='Fee Settled').exists())
        send_em.assert_any_call(
            notification, attachment=None,
            template_name='emails/payment_receipt_email.html',
            context=mock.ANY,
        )

    def _receipt_story(self, student_only):
        """Capture the ReportLab story for a generated receipt."""
        from reportlab.platypus import SimpleDocTemplate
        from fees.views import generate_fee_receipt_pdf

        with mock.patch('fees.signals._send_email_for_notification',
                        return_value={'success': True}):
            payment = self._make_payment()

        stories = []
        with mock.patch.object(
            SimpleDocTemplate, 'build',
            side_effect=lambda story: stories.append(story),
        ):
            generate_fee_receipt_pdf(
                payment, self.institution, student_only=student_only
            )

        self.assertEqual(len(stories), 1)
        return stories[0]

    def test_download_pdf_keeps_student_and_office_copies(self):
        from reportlab.platypus import PageBreak, Paragraph

        story = self._receipt_story(student_only=False)
        texts = [str(p.text) for p in story if isinstance(p, Paragraph)]

        self.assertTrue(any('Student Copy' in text for text in texts))
        self.assertTrue(any('Office Copy' in text for text in texts))
        self.assertEqual(len([p for p in story if isinstance(p, PageBreak)]), 1)

    def test_student_pdf_has_student_copy_only(self):
        from reportlab.platypus import PageBreak, Paragraph

        story = self._receipt_story(student_only=True)
        texts = [str(p.text) for p in story if isinstance(p, Paragraph)]

        self.assertTrue(any('Student Copy' in text for text in texts))
        self.assertFalse(any('Office Copy' in text for text in texts))
        self.assertEqual(len([p for p in story if isinstance(p, PageBreak)]), 0)


class FeeReminderFlowTests(TestCase):
    """Per-student and bulk pending-fee reminders must carry the total
    outstanding and create one notification per student."""

    def setUp(self):
        from fees.models import FeeComponent, FeeStructure, FeeAssignment

        set_allow_all(True)
        self.institution = Institution.objects.create(name='Remind College', short_name='RC')
        set_current_institution(self.institution)

        self.admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.admin = CustomUser.objects.create(
            username='radmin', email='radmin@test.com', role=self.admin_role,
            institution=self.institution, first_name='Rem', last_name='Admin'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )
        self.tuition = FeeComponent.objects.create(name='Tuition Fee', code='TUT')
        self.structure = FeeStructure.objects.create(
            academic_year=self.academic_year, program=self.program, year_number=1,
            fee_component=self.tuition, amount=50000
        )

        def make_student(username, email, sid):
            user = CustomUser.objects.create(
                username=username, email=email, phone='9876543210', role=self.student_role,
                institution=self.institution, first_name='Rem', last_name='Student'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=None, academic_year=self.academic_year,
                admission_type='regular', date_of_birth='2008-01-01',
                gender='female', institution=self.institution
            )

        self.owing_student = make_student('owing', 'owing@test.com', 'RC9001')
        FeeAssignment.objects.create(
            student=self.owing_student, fee_structure=self.structure,
            amount=50000, original_amount=50000, status='pending',
            institution=self.institution
        )
        self.clear_student = make_student('clear', 'clear@test.com', 'RC9002')

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-fee', 'recipient': '+919876543210'})
    def test_remind_includes_total_outstanding(self, send_text, send_email):
        client = auth_client(self.admin)
        response = client.post('/api/fees/fee-payments/remind/', {
            'student_id': self.owing_student.id,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNotNone(response.data['notification_id'])
        self.assertEqual(response.data['total_remaining'], 50000.0)

        set_current_institution(self.institution)
        notification = Notification.objects.get(id=response.data['notification_id'])
        self.assertIn('Total outstanding: ₹50,000', notification.message)
        self.assertEqual(notification.target_users, [self.owing_student.user_id])
        self.assertEqual(notification.whatsapp_audience, 'target_users_only')

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp._is_configured', return_value=True)
    @mock.patch('utils.whatsapp.send_whatsapp_template',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-fee', 'recipient': '+919876543210'})
    def test_remind_sends_matching_fee_due_template_params(
            self, send_template, _configured, send_email):
        """The approved ``fee_due_reminder`` template has three body variables;
        sending four makes Meta reject every message with error 132000."""
        client = auth_client(self.admin)
        response = client.post('/api/fees/fee-payments/remind/', {
            'student_id': self.owing_student.id,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data['whatsapp']['success'])
        self.assertEqual(response.data['whatsapp']['sent'], 1)

        self.assertEqual(send_template.call_count, 1)
        kwargs = send_template.call_args.kwargs
        self.assertEqual(kwargs['template_name'], 'fee_due_reminder')
        self.assertEqual(kwargs['params'], ['Rem Student', '₹50,000', 'soon'])

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    @mock.patch('utils.whatsapp._is_configured', return_value=True)
    @mock.patch('utils.whatsapp.send_whatsapp_template',
                return_value={'success': False,
                              'error': '(#132000) Number of parameters does not match'})
    def test_remind_surfaces_whatsapp_failure(
            self, send_template, _configured, send_email):
        """A fan-out where every send failed must not report success, and the
        Meta error must reach the caller so the UI can show it."""
        client = auth_client(self.admin)
        response = client.post('/api/fees/fee-payments/remind/', {
            'student_id': self.owing_student.id,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        whatsapp = response.data['whatsapp']
        self.assertFalse(whatsapp['success'])
        self.assertEqual(whatsapp['sent'], 0)
        self.assertEqual(whatsapp['failed'], 1)
        self.assertIn('132000', whatsapp['error'])

    def test_remind_student_without_dues_returns_no_notification(self):
        client = auth_client(self.admin)
        response = client.post('/api/fees/fee-payments/remind/', {
            'student_id': self.clear_student.id,
        }, format='json')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data['notification_id'])

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-fee', 'recipient': '+919876543210'})
    def test_bulk_reminds_students_with_dues(self, send_text):
        client = auth_client(self.admin)
        response = client.post('/api/fees/fee-payments/remind-bulk/', {
            'limit': 20,
        }, format='json')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['done'])
        self.assertEqual(len(response.data['notification_ids']), 1)

        set_current_institution(self.institution)
        notification = Notification.objects.get(id=response.data['notification_ids'][0])
        self.assertIn('Total outstanding: ₹50,000', notification.message)

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-cmd', 'recipient': '+919876543210'})
    def test_command_skips_recently_reminded_unless_forced(self, send_text):
        """The cron command must be idempotent within its cooldown window so a
        double-run cannot spam students, while --force still re-sends."""
        from django.core.management import call_command

        def reminder_count():
            set_current_institution(self.institution)
            return Notification.objects.filter(title='Pending Fees Reminder').count()

        call_command('send_fee_reminders')
        self.assertEqual(reminder_count(), 1)

        # A second run inside the 7-day cooldown reminds nobody new.
        call_command('send_fee_reminders')
        self.assertEqual(reminder_count(), 1)

        # --force ignores the cooldown and reminds again.
        call_command('send_fee_reminders', force=True)
        self.assertEqual(reminder_count(), 2)

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-bulk2', 'recipient': '+919876543210'})
    def test_bulk_skips_within_cooldown_unless_forced(self, send_text):
        """The bulk endpoint is idempotent within its cooldown so a retry after
        a timed-out request cannot spam families; ``force`` bypasses it."""
        client = auth_client(self.admin)
        first = client.post('/api/fees/fee-payments/remind-bulk/', {'limit': 5}, format='json')
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(len(first.data['notification_ids']), 1)

        # Same request again inside the 7-day cooldown: nobody new.
        second = client.post('/api/fees/fee-payments/remind-bulk/', {'limit': 5}, format='json')
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(len(second.data['notification_ids']), 0)
        self.assertEqual(second.data['skipped'], 1)

        # force=True re-sends.
        forced = client.post(
            '/api/fees/fee-payments/remind-bulk/', {'limit': 5, 'force': True}, format='json'
        )
        self.assertEqual(len(forced.data['notification_ids']), 1)

        set_current_institution(self.institution)
        self.assertEqual(
            Notification.objects.filter(title='Pending Fees Reminder').count(), 2
        )
