from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import (
    Institution,
    clear_institution,
    set_current_institution,
    set_allow_all,
)
from accounts.models import CustomUser, Role

def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class UserStatusAndResetPasswordTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TCU')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)

        self.super_admin = CustomUser.objects.create(
            username='admin1', email='admin1@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Admin', last_name='One'
        )
        self.faculty = CustomUser.objects.create(
            username='fac1', email='fac1@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Fac', last_name='Ulti'
        )
        self.faculty.set_password('OldPass@123')
        self.faculty.save()

    def test_super_admin_can_deactivate_user_via_patch(self):
        client = auth_client(self.super_admin)
        response = client.patch(f'/api/auth/users/{self.faculty.id}/', {'is_active': False}, format='json')
        self.assertEqual(response.status_code, 200)
        self.faculty.refresh_from_db()
        self.assertFalse(self.faculty.is_active)

    def test_super_admin_can_reactivate_user_via_patch(self):
        self.faculty.is_active = False
        self.faculty.save()
        client = auth_client(self.super_admin)
        response = client.patch(f'/api/auth/users/{self.faculty.id}/', {'is_active': True}, format='json')
        self.assertEqual(response.status_code, 200)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.is_active)

    def test_non_admin_cannot_toggle_is_active(self):
        client = auth_client(self.faculty)
        response = client.patch(f'/api/auth/users/{self.faculty.id}/', {'is_active': False}, format='json')
        self.assertEqual(response.status_code, 403)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.is_active)

    def test_super_admin_can_reset_faculty_password(self):
        client = auth_client(self.super_admin)
        response = client.post(f'/api/auth/users/{self.faculty.id}/reset-password/', {}, format='json')
        self.assertEqual(response.status_code, 200)
        new_password = response.data['password']
        self.assertTrue(new_password)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.check_password(new_password))
        self.assertFalse(self.faculty.check_password('OldPass@123'))

    def test_faculty_cannot_reset_password(self):
        client = auth_client(self.faculty)
        response = client.post(f'/api/auth/users/{self.faculty.id}/reset-password/', {}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_me_serializer_exposes_institution_logo(self):
        self.institution.logo = None
        client = auth_client(self.faculty)
        response = client.get('/api/auth/me/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('institution_logo', response.data['user'])
        self.assertIsNone(response.data['user']['institution_logo'])


class ForgotPasswordFlowTests(TestCase):
    """Self-service password reset verified by email + date of birth."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TFP')
        set_current_institution(self.institution)

        # Reset throttle counters so rate limiting never fails the tests
        from django.core.cache import cache
        cache.clear()

        from academic.models import Department, Program, CourseYear, AcademicYear
        from student.models import Student
        from hr.models import Employee

        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)

        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year
        )

        self.student_user = CustomUser.objects.create(
            username='stu1', email='stu1@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Dent'
        )
        self.student_user.set_password('OldPass@123')
        self.student_user.save()
        Student.objects.create(
            user=self.student_user, student_id='TFP1001',
            department=self.department, program=self.program,
            current_year=self.course_year, academic_year=self.academic_year,
            admission_type='regular', date_of_birth='2008-05-20', gender='female',
            institution=self.institution
        )

        self.faculty_user = CustomUser.objects.create(
            username='fac1', email='fac1@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Fac', last_name='Ulti'
        )
        self.faculty_user.set_password('OldPass@123')
        self.faculty_user.save()
        Employee.objects.create(
            user=self.faculty_user, employee_id='EMP001',
            date_of_joining='2020-06-01', date_of_birth='1985-03-15',
            institution=self.institution
        )

        self.reset_url = '/api/auth/forgot-password/'
        self.client = APIClient()

    def test_student_can_reset_with_email_and_dob(self):
        response = self.client.post(self.reset_url, {
            'email': 'stu1@test.com',
            'date_of_birth': '2008-05-20',
            'new_password': 'NewPass@123',
            'new_password_confirm': 'NewPass@123',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.student_user.refresh_from_db()
        self.assertTrue(self.student_user.check_password('NewPass@123'))
        self.assertFalse(self.student_user.check_password('OldPass@123'))

    def test_faculty_can_reset_with_employee_dob(self):
        response = self.client.post(self.reset_url, {
            'email': 'fac1@test.com',
            'date_of_birth': '1985-03-15',
            'new_password': 'NewPass@123',
            'new_password_confirm': 'NewPass@123',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.faculty_user.refresh_from_db()
        self.assertTrue(self.faculty_user.check_password('NewPass@123'))

    def test_wrong_dob_rejected_with_generic_error(self):
        response = self.client.post(self.reset_url, {
            'email': 'stu1@test.com',
            'date_of_birth': '2008-01-01',
            'new_password': 'NewPass@123',
            'new_password_confirm': 'NewPass@123',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('Invalid email or date of birth', str(response.data))
        self.student_user.refresh_from_db()
        self.assertTrue(self.student_user.check_password('OldPass@123'))

    def test_unknown_email_rejected_with_same_generic_error(self):
        response = self.client.post(self.reset_url, {
            'email': 'nobody@test.com',
            'date_of_birth': '2008-05-20',
            'new_password': 'NewPass@123',
            'new_password_confirm': 'NewPass@123',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('Invalid email or date of birth', str(response.data))

    def test_weak_password_rejected(self):
        response = self.client.post(self.reset_url, {
            'email': 'stu1@test.com',
            'date_of_birth': '2008-05-20',
            'new_password': 'short',
            'new_password_confirm': 'short',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('new_password', response.data)

    def test_can_login_with_new_password_after_reset(self):
        reset = self.client.post(self.reset_url, {
            'email': 'stu1@test.com',
            'date_of_birth': '2008-05-20',
            'new_password': 'NewPass@123',
            'new_password_confirm': 'NewPass@123',
        }, format='json')
        self.assertEqual(reset.status_code, 200, reset.data)

        login = self.client.post('/api/auth/login/', {
            'email': 'stu1@test.com',
            'password': 'NewPass@123',
        }, format='json')
        self.assertEqual(login.status_code, 200, login.data)
        self.assertIn('access', login.data)

        old_login = self.client.post('/api/auth/login/', {
            'email': 'stu1@test.com',
            'password': 'OldPass@123',
        }, format='json')
        self.assertNotEqual(old_login.status_code, 200)
        self.assertNotIn('access', old_login.data)


class DeactivatedUserBlockedFromListsTests(TestCase):
    """Deactivating a user hides them from every list and mirrors the state
    onto Student/Employee profiles; re-activating restores them."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Block College', short_name='BCL')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)

        self.super_admin = CustomUser.objects.create(
            username='b_admin', email='b_admin@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='B', last_name='Admin'
        )

        from academic.models import Department, Program, CourseYear, AcademicYear
        from student.models import Student
        from hr.models import Employee

        department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        program = Program.objects.create(department=department, code='PCMB', name='PCMB', short_name='PCMB')
        academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        course_year = CourseYear.objects.create(
            program=program, year_number=1, name='Year I', academic_year=academic_year
        )

        self.student_user = CustomUser.objects.create(
            username='b_stu', email='b_stu@test.com', role=self.student_role,
            institution=self.institution, first_name='Block', last_name='Student'
        )
        self.student = Student.objects.create(
            user=self.student_user, student_id='BCL1001',
            department=department, program=program,
            current_year=course_year, academic_year=academic_year,
            admission_type='regular', date_of_birth='2008-05-20', gender='female',
            institution=self.institution
        )

        self.faculty_user = CustomUser.objects.create(
            username='b_fac', email='b_fac@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Block', last_name='Faculty'
        )
        self.employee = Employee.objects.create(
            user=self.faculty_user, employee_id='BCLEMP001',
            date_of_joining='2020-06-01', date_of_birth='1985-03-15',
            institution=self.institution
        )

    def test_default_user_list_hides_deactivated_users(self):
        self.student_user.is_active = False
        self.student_user.save()
        response = auth_client(self.super_admin).get('/api/auth/users/')
        self.assertEqual(response.status_code, 200)
        ids = [u['id'] for u in response.data['results']]
        self.assertNotIn(self.student_user.id, ids)
        self.assertIn(self.faculty_user.id, ids)

    def test_inactive_filter_still_lists_deactivated_users(self):
        self.student_user.is_active = False
        self.student_user.save()
        response = auth_client(self.super_admin).get('/api/auth/users/', {'is_active': 'false'})
        self.assertEqual(response.status_code, 200)
        ids = [u['id'] for u in response.data['results']]
        self.assertIn(self.student_user.id, ids)

    def test_deactivation_cascades_to_student_and_employee(self):
        client = auth_client(self.super_admin)
        for user, profile in ((self.student_user, self.student), (self.faculty_user, self.employee)):
            client.patch(f'/api/auth/users/{user.id}/', {'is_active': False}, format='json')
            profile.refresh_from_db()
        self.assertFalse(self.student.is_active)
        self.assertFalse(self.employee.is_active)
        self.assertEqual(self.employee.status, 'inactive')

    def test_reactivation_mirrors_profiles_back(self):
        client = auth_client(self.super_admin)
        for user, profile in ((self.student_user, self.student), (self.faculty_user, self.employee)):
            client.patch(f'/api/auth/users/{user.id}/', {'is_active': False}, format='json')
            client.patch(f'/api/auth/users/{user.id}/', {'is_active': True}, format='json')
            profile.refresh_from_db()
        self.assertTrue(self.student.is_active)
        self.assertTrue(self.employee.is_active)
        self.assertEqual(self.employee.status, 'active')

    def test_deactivated_student_hidden_from_default_student_list(self):
        self.student_user.is_active = False
        self.student_user.save()
        response = auth_client(self.super_admin).get('/api/student/students/')
        self.assertEqual(response.status_code, 200)
        ids = [s['id'] for s in response.data['results']]
        self.assertNotIn(self.student.id, ids)


class SeedPermissionsTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.addCleanup(set_allow_all, True)
        self.inst_a = Institution.objects.create(name='Seed A', short_name='SA')
        self.inst_b = Institution.objects.create(name='Seed B', short_name='SB')
        for name, level in (('super_admin', 0), ('student', 8), ('faculty', 5)):
            Role.objects.create(name=name, hierarchy_level=level)

    def test_seed_assigns_institution_to_every_permission(self):
        from django.core.management import call_command
        from io import StringIO

        out = StringIO()
        call_command('seed_permissions', stdout=out)

        from accounts.models import ModulePermission
        self.assertEqual(ModulePermission.objects.filter(institution=None).count(), 0)
        for institution in (self.inst_a, self.inst_b):
            perms = ModulePermission.objects.filter(institution=institution)
            self.assertTrue(perms.exists(), institution.short_name)
            self.assertTrue(perms.filter(module='events').exists(), institution.short_name)

        student = Role.objects.get(name='student')
        inst_a_events = ModulePermission.objects.get(
            role=student, institution=self.inst_a, module='events'
        )
        self.assertTrue(inst_a_events.can_view)
        self.assertFalse(inst_a_events.can_create)

    def test_seed_is_idempotent(self):
        from django.core.management import call_command
        from io import StringIO

        call_command('seed_permissions', stdout=StringIO())
        from accounts.models import ModulePermission
        first = ModulePermission.objects.count()
        call_command('seed_permissions', stdout=StringIO())
        self.assertEqual(ModulePermission.objects.count(), first)

    def test_seed_without_institutions_reports_error(self):
        from django.core.management import call_command
        from io import StringIO

        Institution.objects.all().delete()
        out = StringIO()
        call_command('seed_permissions', stdout=out)
        self.assertIn('No institution found', out.getvalue())


class UserPermanentDeleteTests(TestCase):
    """The permanent-delete endpoint must be super-admin-only and irreversible."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Delete College', short_name='DC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.platform_admin_role = Role.objects.create(name='platform_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)

        self.super_admin = CustomUser.objects.create(
            username='perm_admin', email='perm_admin@test.com',
            role=self.super_admin_role, institution=self.institution,
        )
        self.platform_admin = CustomUser.objects.create(
            username='perm_platform', email='perm_platform@test.com',
            role=self.platform_admin_role, institution=self.institution,
        )
        self.faculty = CustomUser.objects.create(
            username='perm_fac', email='perm_fac@test.com',
            role=self.faculty_role, institution=self.institution,
        )

    def _url(self, user):
        return f'/api/auth/users/{user.id}/permanent-delete/'

    def test_super_admin_can_permanently_delete_user(self):
        from audit.models import AuditLog

        client = auth_client(self.super_admin)
        response = client.post(self._url(self.faculty))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['message'], 'User permanently deleted')
        self.assertFalse(CustomUser.objects.filter(id=self.faculty.id).exists())
        # The middleware clears the institution thread-local after the request,
        # so the default (institution-scoped) manager no longer sees the row.
        self.assertTrue(AuditLog._base_manager.filter(
            action='PERMANENT_DELETE', module='user',
            description__contains='perm_fac@test.com',
        ).exists())

    def test_non_super_admin_cannot_permanently_delete_user(self):
        for actor in (self.faculty, self.platform_admin):
            response = auth_client(actor).post(self._url(self.faculty))
            self.assertEqual(response.status_code, 403)

        self.assertTrue(CustomUser.objects.filter(id=self.faculty.id).exists())

    def test_cannot_permanently_delete_own_account(self):
        response = auth_client(self.super_admin).post(self._url(self.super_admin))
        self.assertEqual(response.status_code, 400)
        self.assertTrue(CustomUser.objects.filter(id=self.super_admin.id).exists())

    def test_protected_records_are_cleaned_up(self):
        from academic.models import AcademicYear
        from attendance.models import FacultyDailyAttendance

        academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31'
        )
        FacultyDailyAttendance.objects.create(
            faculty=self.faculty, date='2026-07-01',
            academic_year=academic_year, status='present',
        )

        response = auth_client(self.super_admin).post(self._url(self.faculty))

        self.assertEqual(response.status_code, 200)
        self.assertIn('daily attendance records', response.data['deleted_related'])
        self.assertFalse(FacultyDailyAttendance.objects.exists())
        self.assertFalse(CustomUser.objects.filter(id=self.faculty.id).exists())


class ImportedAlumniLoginTests(TestCase):
    """Regression tests for accounts created by the Approved Alumni import."""

    LOGIN_URL = '/api/auth/login/'
    RESET_URL = '/api/auth/forgot-password/'

    def setUp(self):
        from alumni.models import AlumniProfile
        from django.core.cache import cache

        cache.clear()
        set_allow_all(True)
        self.institution = Institution.objects.create(
            name='Alumni Login College', short_name='ALC'
        )
        set_current_institution(self.institution)

        self.alumni_role = Role.objects.create(
            name='alumni', display_name='Alumni', hierarchy_level=6
        )
        self.user = CustomUser.objects.create_user(
            email='imported.alumni@example.com',
            username='alumni.imported1234',
            first_name='Imported',
            last_name='Alumnus',
            role=self.alumni_role,
            password='12092008',
            institution=self.institution,
            is_active=True,
            is_verified=True,
        )
        AlumniProfile.objects.create(
            institution=self.institution,
            user=self.user,
            date_of_birth=date(2008, 9, 12),
            status='approved',
        )
        self.client = APIClient()

    def tearDown(self):
        clear_institution()
        set_allow_all(False)

    def login(self, password):
        return self.client.post(
            self.LOGIN_URL,
            {'email': 'imported.alumni@example.com', 'password': password},
            format='json',
        )

    def test_imported_alumni_can_login_with_compact_dob_password(self):
        response = self.login('12092008')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertEqual(response.data['user']['role'], 'alumni')
        self.assertEqual(response.data['user']['role_name'], 'Alumni')

    def test_login_accepts_common_dob_formats_for_alumni(self):
        for password in ('12-09-2008', '2008-09-12', '12092008'):
            with self.subTest(password=password):
                response = self.login(password)
                self.assertEqual(response.status_code, 200, response.data)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('12092008'))

    def test_wrong_dob_from_student_sheet_is_rejected(self):
        response = self.login('16062010')

        self.assertEqual(response.status_code, 400)
        self.assertIn('Invalid email or password', str(response.data))

    def test_imported_alumni_can_reset_password_using_profile_dob(self):
        response = self.client.post(
            self.RESET_URL,
            {
                'email': 'imported.alumni@example.com',
                'date_of_birth': '2008-09-12',
                'new_password': 'NewAlumni@123',
                'new_password_confirm': 'NewAlumni@123',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewAlumni@123'))
        self.assertEqual(self.login('NewAlumni@123').status_code, 200)
