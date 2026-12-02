from django.test import TestCase
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.utils import override_settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from datetime import date
import tempfile
from io import BytesIO

from PIL import Image
from openpyxl import Workbook, load_workbook
from accounts.models import CustomUser, Role
from academic.models import AcademicYear, Department, Program
from alumni.models import (
    AlumniAnnouncement,
    AlumniJob,
    AlumniProfile,
    AlumniRegistrationRequest,
)
from alumni.imports import ALUMNI_TEMPLATE_FIELDS
from event.models import Event
from institution.models import (
    Institution,
    clear_institution,
    set_allow_all,
    set_current_institution,
)
from student.models import Student


class AlumniAdminPortalAccessTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(
            name='Alumni Portal College',
            short_name='APC',
        )
        self.super_admin_role = Role.objects.create(
            name='super_admin',
            display_name='Super Admin',
            hierarchy_level=1,
        )
        self.platform_admin_role = Role.objects.create(
            name='platform_admin',
            display_name='Platform Admin',
            hierarchy_level=0,
        )
        self.super_admin = CustomUser.objects.create_user(
            email='superadmin@apc.example',
            username='superadmin_apc',
            first_name='Super',
            last_name='Admin',
            role=self.super_admin_role,
            password='PortalPass@123',
            institution=self.institution,
        )
        self.platform_admin = CustomUser.objects.create_user(
            email='platform@apc.example',
            username='platform_apc',
            first_name='Platform',
            last_name='Admin',
            role=self.platform_admin_role,
            password='PortalPass@123',
        )
        self.event = Event.objects.create(
            institution=self.institution,
            title='Alumni Networking Evening',
            description='Meet fellow alumni.',
            start_at=timezone.now(),
            status='published',
            is_active=True,
        )

    def test_public_student_verification_ignores_student_id_case_and_outer_spaces(self):
        academic_year = AcademicYear.objects.create(
            institution=self.institution,
            year='2025-26',
            start_date=date(2025, 6, 1),
            end_date=date(2026, 3, 31),
            is_current=True,
            created_by=self.super_admin,
        )
        department = Department.objects.create(
            institution=self.institution,
            code='VERIFY',
            name='Verification',
            short_name='VERIFY',
            created_by=self.super_admin,
        )
        program = Program.objects.create(
            institution=self.institution,
            department=department,
            code='VERIFY-PROGRAM',
            name='Verification Program',
            short_name='VERIFY',
            created_by=self.super_admin,
        )
        Student.objects.create(
            institution=self.institution,
            user=self.super_admin,
            student_id='APC-VERIFY-01',
            department=department,
            program=program,
            admission_type='regular',
            date_of_birth=date(2000, 1, 1),
            gender='other',
            academic_year=academic_year,
            status='passed',
        )
        client = APIClient()

        response = client.post(
            '/api/alumni/verify-student/',
            {
                'student_id': '  apc-verify-01  ',
                'date_of_birth': '2000-01-01',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data['success'])
        self.assertEqual(response.data['student']['student_id'], 'APC-VERIFY-01')

    def test_public_student_verification_returns_actionable_mismatch_message(self):
        response = APIClient().post(
            '/api/alumni/verify-student/',
            {
                'student_id': 'UNKNOWN-STUDENT',
                'date_of_birth': '2000-01-01',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('No student record matched', response.data['message'])

    def test_standalone_alumni_application_is_pending_until_admin_approval(self):
        client = APIClient()
        application = client.post(
            '/api/alumni/register/',
            {
                'institution': self.institution.id,
                'first_name': 'Alumni',
                'last_name': 'Applicant',
                'submitted_student_id': 'APC-ALUMNI-01',
                'department': 'Computer Science',
                'program': 'Bachelor of Computer Applications',
                'academic_year': '2025-26',
                'email': 'applicant@apc.example',
                'phone': '9876543210',
                'date_of_birth': '2004-04-05',
                'current_company': 'Example Company',
                'designation': 'Engineer',
                'current_city': 'Bengaluru',
            },
            format='json',
        )

        self.assertEqual(application.status_code, 201, application.data)
        self.assertNotIn('date_of_birth', application.data)
        registration = AlumniRegistrationRequest._base_manager.get(
            id=application.data['registration_id'],
        )
        applicant = registration.applicant_user
        self.assertRegex(
            applicant.username,
            r'^alumni\.alumni\d{4}$',
        )
        self.assertIsNone(registration.student)
        self.assertEqual(registration.first_name, 'Alumni')
        self.assertEqual(registration.submitted_department, 'Computer Science')
        self.assertEqual(
            registration.submitted_program,
            'Bachelor of Computer Applications',
        )
        self.assertEqual(registration.academic_year, '2025-2026')
        self.assertEqual(registration.status, 'pending')
        self.assertFalse(applicant.is_active)
        self.assertTrue(applicant.check_password('05042004'))
        applicant.set_password('2004-04-05')
        applicant.save(update_fields=['password'])

        admin_client = APIClient()
        admin_client.force_authenticate(user=self.super_admin)
        pending_response = admin_client.get('/api/alumni/admin/registrations/?status=pending')
        self.assertEqual(pending_response.status_code, 200, pending_response.data)
        self.assertEqual(pending_response.data[0]['student_name'], 'Alumni Applicant')
        self.assertEqual(pending_response.data[0]['student_id'], 'APC-ALUMNI-01')
        self.assertEqual(
            pending_response.data[0]['submitted_student_id'],
            'APC-ALUMNI-01',
        )
        self.assertEqual(pending_response.data[0]['department'], 'Computer Science')
        self.assertEqual(
            pending_response.data[0]['program'],
            'Bachelor of Computer Applications',
        )
        self.assertEqual(pending_response.data[0]['academic_year'], '2025-2026')

        year_filtered = admin_client.get(
            '/api/alumni/admin/registrations/?status=pending&academic_year=2025-2026'
        )
        self.assertEqual(year_filtered.status_code, 200, year_filtered.data)
        self.assertEqual(len(year_filtered.data), 1)

        pending_login = client.post(
            '/api/auth/login/',
            {'email': application.data['username'], 'password': '05042004'},
            format='json',
        )
        self.assertEqual(pending_login.status_code, 400)

        approval = admin_client.post(
            f'/api/alumni/admin/registrations/{registration.id}/approve/',
            {},
            format='json',
        )
        self.assertEqual(approval.status_code, 200, approval.data)
        registration.refresh_from_db()
        applicant.refresh_from_db()
        self.assertEqual(registration.status, 'approved')
        self.assertTrue(applicant.is_active)

        profile = AlumniProfile._base_manager.get(user=applicant)
        self.assertIsNone(profile.student)
        self.assertEqual(profile.submitted_department, 'Computer Science')
        self.assertEqual(
            profile.submitted_program,
            'Bachelor of Computer Applications',
        )
        self.assertEqual(profile.academic_year, '2025-2026')
        self.assertEqual(profile.status, 'approved')
        self.assertIsNone(approval.data['alumni']['student'])

        approved_login = client.post(
            '/api/auth/login/',
            {'email': 'applicant@apc.example', 'password': '05042004'},
            format='json',
        )
        self.assertEqual(approved_login.status_code, 200, approved_login.data)
        applicant.refresh_from_db()
        self.assertTrue(applicant.check_password('05042004'))
        self.assertFalse(applicant.check_password('2004-04-05'))

        reset = client.post(
            '/api/auth/forgot-password/',
            {
                'email': 'applicant@apc.example',
                'date_of_birth': '2004-04-05',
                'new_password': 'UpdatedPass@123',
                'new_password_confirm': 'UpdatedPass@123',
            },
            format='json',
        )
        self.assertEqual(reset.status_code, 200, reset.data)
        applicant.refresh_from_db()
        self.assertTrue(applicant.check_password('UpdatedPass@123'))

    def test_registration_rejects_invalid_indian_mobile_number(self):
        for phone in ('12345', '+917411484528', '98765432ab'):
            with self.subTest(phone=phone):
                response = APIClient().post(
                    '/api/alumni/register/',
                    {
                        'institution': self.institution.id,
                        'first_name': 'Invalid',
                        'last_name': 'Phone',
                        'email': 'invalid-phone@apc.example',
                        'phone': phone,
                        'date_of_birth': '2000-01-02',
                    },
                    format='json',
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn('phone', response.data)

    def test_registration_accepts_exactly_ten_phone_digits(self):
        response = APIClient().post(
            '/api/alumni/register/',
            {
                'institution': self.institution.id,
                'first_name': 'Valid',
                'last_name': 'Phone',
                'email': 'valid-phone@apc.example',
                'phone': '7411484528',
                'date_of_birth': '2000-01-02',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_legacy_alumni_can_reset_password_using_initial_dob(self):
        client = APIClient()
        application = client.post(
            '/api/alumni/register/',
            {
                'institution': self.institution.id,
                'first_name': 'Legacy',
                'last_name': 'Applicant',
                'email': 'legacy-applicant@apc.example',
                'date_of_birth': '2001-02-03',
            },
            format='json',
        )
        self.assertEqual(application.status_code, 201, application.data)
        registration = AlumniRegistrationRequest._base_manager.get(
            pk=application.data['registration_id'],
        )

        admin_client = APIClient()
        admin_client.force_authenticate(user=self.super_admin)
        approval = admin_client.post(
            f'/api/alumni/admin/registrations/{registration.id}/approve/',
            {},
            format='json',
        )
        self.assertEqual(approval.status_code, 200, approval.data)

        registration.date_of_birth = None
        registration.save(update_fields=['date_of_birth'])
        applicant = registration.applicant_user
        applicant.set_password('03022001')
        applicant.save(update_fields=['password'])

        reset = client.post(
            '/api/auth/forgot-password/',
            {
                'email': 'legacy-applicant@apc.example',
                'date_of_birth': '2001-02-03',
                'new_password': 'ChangedPass@123',
                'new_password_confirm': 'ChangedPass@123',
            },
            format='json',
        )
        self.assertEqual(reset.status_code, 200, reset.data)
        applicant.refresh_from_db()
        self.assertTrue(applicant.check_password('ChangedPass@123'))

    def test_rejected_registration_can_be_approved_later(self):
        client = APIClient()
        application = client.post(
            '/api/alumni/register/',
            {
                'institution': self.institution.id,
                'first_name': 'Reconsidered',
                'last_name': 'Applicant',
                'email': 'reconsidered@apc.example',
                'date_of_birth': '2000-01-02',
            },
            format='json',
        )
        self.assertEqual(application.status_code, 201, application.data)

        admin_client = APIClient()
        admin_client.force_authenticate(user=self.super_admin)
        registration_id = application.data['registration_id']
        rejected = admin_client.post(
            f'/api/alumni/admin/registrations/{registration_id}/reject/',
            {'rejection_reason': 'Please provide more information.'},
            format='json',
        )
        self.assertEqual(rejected.status_code, 200, rejected.data)
        self.assertEqual(rejected.data['registration']['status'], 'rejected')

        approved = admin_client.post(
            f'/api/alumni/admin/registrations/{registration_id}/approve/',
            {},
            format='json',
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        registration = AlumniRegistrationRequest._base_manager.get(
            pk=registration_id,
        )
        self.assertEqual(registration.status, 'approved')
        self.assertTrue(registration.applicant_user.is_active)
        self.assertTrue(
            AlumniProfile._base_manager.filter(
                user=registration.applicant_user,
            ).exists(),
        )

    def test_applicant_photo_is_stored_on_request_and_approved_profile(self):
        image = BytesIO()
        Image.new('RGB', (1, 1), color='white').save(image, format='PNG')
        image.seek(0)

        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                client = APIClient()
                response = client.post(
                    '/api/alumni/register/',
                    {
                        'institution': self.institution.id,
                        'first_name': 'Photo',
                        'last_name': 'Applicant',
                        'submitted_student_id': 'APC-PHOTO-01',
                        'email': 'photo-applicant@apc.example',
                        'date_of_birth': '1998-04-12',
                        'applicant_photo': SimpleUploadedFile(
                            'applicant.png',
                            image.getvalue(),
                            content_type='image/png',
                        ),
                    },
                    format='multipart',
                )

                self.assertEqual(response.status_code, 201, response.data)
                registration = AlumniRegistrationRequest._base_manager.get(
                    pk=response.data['registration_id'],
                )
                self.assertEqual(registration.submitted_student_id, 'APC-PHOTO-01')
                self.assertTrue(registration.applicant_photo)
                self.assertTrue(registration.applicant_photo.storage.exists(
                    registration.applicant_photo.name,
                ))

                admin_client = APIClient()
                admin_client.force_authenticate(user=self.super_admin)
                admin_list = admin_client.get(
                    '/api/alumni/admin/registrations/?status=pending',
                )
                self.assertEqual(admin_list.status_code, 200, admin_list.data)
                self.assertEqual(
                    admin_list.data[0]['student_id'],
                    'APC-PHOTO-01',
                )
                self.assertTrue(admin_list.data[0]['applicant_photo'])
                approval = admin_client.post(
                    f'/api/alumni/admin/registrations/{registration.id}/approve/',
                    {},
                    format='json',
                )

                self.assertEqual(approval.status_code, 200, approval.data)
                profile = AlumniProfile._base_manager.get(
                    user=registration.applicant_user,
                )
                self.assertEqual(
                    profile.profile_photo.name,
                    registration.applicant_photo.name,
                )
                self.assertTrue(profile.profile_photo.storage.exists(
                    profile.profile_photo.name,
                ))

    def test_super_admin_can_view_events_but_cannot_register_as_alumni(self):
        client = APIClient()
        client.force_authenticate(user=self.super_admin)

        events_response = client.get('/api/alumni/events/')
        self.assertEqual(events_response.status_code, 200, events_response.data)
        self.assertEqual(len(events_response.data), 1)
        self.assertEqual(events_response.data[0]['images'], [])
        self.assertNotIn('can_register', events_response.data[0])

        register_response = client.post(
            f'/api/alumni/events/{self.event.id}/register/',
            {},
            format='json',
        )
        self.assertEqual(register_response.status_code, 403)

    def test_event_gallery_images_are_included_with_absolute_urls(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                image = self.event.images.create(
                    image=SimpleUploadedFile('event-photo.jpg', b'event-image'),
                )
                try:
                    client = APIClient()
                    client.force_authenticate(user=self.super_admin)

                    response = client.get('/api/alumni/events/')

                    self.assertEqual(response.status_code, 200, response.data)
                    self.assertEqual(response.data[0]['images'][0]['id'], image.id)
                    self.assertTrue(response.data[0]['images'][0]['image'].startswith('http://testserver/'))
                    self.assertTrue(response.data[0]['images'][0]['image'].endswith(image.image.url))
                finally:
                    image.delete()

    def test_platform_admin_can_view_pending_alumni_jobs(self):
        client = APIClient()
        client.force_authenticate(user=self.platform_admin)

        response = client.get('/api/alumni/admin/jobs/pending/')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data, [])

    def test_super_admin_can_view_pending_and_approved_alumni_jobs(self):
        client = APIClient()
        client.force_authenticate(user=self.super_admin)

        pending_response = client.get('/api/alumni/admin/jobs/pending/')
        approved_response = client.get('/api/alumni/jobs/')

        self.assertEqual(pending_response.status_code, 200, pending_response.data)
        self.assertEqual(approved_response.status_code, 200, approved_response.data)

    def test_approved_alumni_can_post_job_for_admin_review(self):
        alumni_role = Role.objects.create(
            name='alumni',
            display_name='Alumni',
            hierarchy_level=2,
        )
        alumni_user = CustomUser.objects.create_user(
            email='jobposter@apc.example',
            username='jobposter_apc',
            first_name='Job',
            last_name='Poster',
            role=alumni_role,
            password='PortalPass@123',
            institution=self.institution,
        )
        academic_year = AcademicYear.objects.create(
            institution=self.institution,
            year='2025-26',
            start_date=date(2025, 6, 1),
            end_date=date(2026, 3, 31),
            is_current=True,
            created_by=self.super_admin,
        )
        department = Department.objects.create(
            institution=self.institution,
            code='SCI',
            name='Science',
            short_name='SCI',
            created_by=self.super_admin,
        )
        program = Program.objects.create(
            institution=self.institution,
            department=department,
            code='PCMB',
            name='PCMB',
            short_name='PCMB',
            created_by=self.super_admin,
        )
        student = Student.objects.create(
            institution=self.institution,
            user=alumni_user,
            student_id='APC-ALUMNI-01',
            department=department,
            program=program,
            admission_type='regular',
            date_of_birth=date(2000, 1, 1),
            gender='other',
            academic_year=academic_year,
            status='passed',
        )
        alumni_profile = AlumniProfile.objects.create(
            institution=self.institution,
            user=alumni_user,
            student=student,
            status='approved',
        )
        client = APIClient()
        client.force_authenticate(user=alumni_user)

        response = client.post(
            '/api/alumni/jobs/',
            {
                'title': 'Graduate Software Engineer',
                'company': 'Example Labs',
                'location': 'Remote',
                'employment_type': 'Full-time',
                'experience': 'Entry level',
                'description': 'Build tools for education.',
                'skills': 'Python, Django',
                'application_url': 'https://example.com/jobs/graduate',
                'application_deadline': '2026-12-31',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201, response.data)
        job = AlumniJob._base_manager.get(pk=response.data['id'])
        self.assertEqual(job.posted_by_id, alumni_profile.id)
        self.assertEqual(job.institution_id, self.institution.id)
        self.assertEqual(job.status, 'pending')
        own_jobs_response = client.get('/api/alumni/jobs/')
        self.assertEqual(own_jobs_response.status_code, 200, own_jobs_response.data)
        self.assertEqual([item['id'] for item in own_jobs_response.data], [job.id])

        update_response = client.patch(
            f'/api/alumni/jobs/{job.id}/',
            {'title': 'Updated Graduate Software Engineer', 'status': 'approved'},
            format='json',
        )
        self.assertEqual(update_response.status_code, 200, update_response.data)
        job = AlumniJob._base_manager.get(pk=job.pk)
        self.assertEqual(job.title, 'Updated Graduate Software Engineer')
        self.assertEqual(job.status, 'pending')

        client.force_authenticate(user=self.super_admin)
        pending_jobs = client.get('/api/alumni/admin/jobs/pending/')
        self.assertEqual(pending_jobs.status_code, 200, pending_jobs.data)
        self.assertEqual([item['id'] for item in pending_jobs.data], [job.id])

    def test_admin_can_create_and_update_an_announcement(self):
        client = APIClient()
        client.force_authenticate(user=self.super_admin)

        create_response = client.post(
            '/api/alumni/admin/announcements/',
            {
                'title': 'Alumni reunion',
                'description': 'Join us for the annual reunion.',
                'target_audience': 'all',
                'target_value': '',
                'is_active': 'true',
            },
            format='multipart',
        )

        self.assertEqual(create_response.status_code, 201, create_response.data)
        announcement = AlumniAnnouncement._base_manager.get(pk=create_response.data['id'])
        self.assertEqual(announcement.institution_id, self.institution.id)
        self.assertEqual(announcement.created_by_id, self.super_admin.id)

        update_response = client.patch(
            f'/api/alumni/admin/announcements/{announcement.id}/',
            {'title': 'Updated reunion', 'is_active': 'false'},
            format='multipart',
        )

        self.assertEqual(update_response.status_code, 200, update_response.data)
        announcement = AlumniAnnouncement._base_manager.get(pk=announcement.pk)
        self.assertEqual(announcement.title, 'Updated reunion')
        self.assertFalse(announcement.is_active)

    def test_platform_admin_must_select_an_active_institution(self):
        client = APIClient()
        client.force_authenticate(user=self.platform_admin)
        endpoint = '/api/alumni/admin/announcements/'
        payload = {
            'title': 'Platform announcement',
            'description': 'Announcement for a selected institution.',
            'target_audience': 'all',
            'target_value': '',
            'is_active': 'true',
        }

        missing_institution = client.post(endpoint, payload, format='multipart')
        self.assertEqual(missing_institution.status_code, 400, missing_institution.data)

        payload['institution_id'] = str(self.institution.id)
        create_response = client.post(endpoint, payload, format='multipart')
        self.assertEqual(create_response.status_code, 201, create_response.data)
        self.assertEqual(create_response.data['institution'], self.institution.id)

    def test_announcement_management_requires_an_admin_role(self):
        alumni_role = Role.objects.create(
            name='alumni',
            display_name='Alumni',
            hierarchy_level=2,
        )
        alumni_user = CustomUser.objects.create_user(
            email='alumni@apc.example',
            username='alumni_apc',
            first_name='Alumni',
            last_name='User',
            role=alumni_role,
            password='PortalPass@123',
            institution=self.institution,
        )
        client = APIClient()
        client.force_authenticate(user=alumni_user)

        response = client.post(
            '/api/alumni/admin/announcements/',
            {
                'title': 'Unauthorized announcement',
                'target_audience': 'all',
                'target_value': '',
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, 403)

    def test_public_announcement_list_keeps_audience_filtering(self):
        all_announcement = AlumniAnnouncement.objects.create(
            institution=self.institution,
            title='For everyone',
            target_audience='all',
        )
        AlumniAnnouncement.objects.create(
            institution=self.institution,
            title='For one batch',
            target_audience='specific_batch',
            target_value='2025',
        )
        client = APIClient()

        public_response = client.get('/api/alumni/announcements/')
        self.assertEqual(public_response.status_code, 200, public_response.data)
        self.assertEqual(
            [item['id'] for item in public_response.data],
            [all_announcement.id],
        )

        client.force_authenticate(user=self.super_admin)
        admin_response = client.get('/api/alumni/admin/announcements/')
        self.assertEqual(admin_response.status_code, 200, admin_response.data)
        self.assertEqual(len(admin_response.data), 2)


class AlumniEventContextTests(TestCase):
    def setUp(self):
        from institution.models import set_allow_all

        set_allow_all(True)
        self.addCleanup(set_allow_all, True)
        self.institution = Institution.objects.create(
            name='Alumni Context College', short_name='ACC'
        )
        self.other_institution = Institution.objects.create(
            name='Other Context College', short_name='OCC'
        )
        self.alumni_role = Role.objects.create(
            name='alumni', display_name='Alumni', hierarchy_level=2
        )
        self.alumni_user = CustomUser.objects.create_user(
            email='alum@acc.example',
            username='alum_acc',
            first_name='Alumni',
            last_name='Person',
            role=self.alumni_role,
            password='PortalPass@123',
        )
        self.alumni_profile = AlumniProfile.objects.create(
            institution=self.institution,
            user=self.alumni_user,
            status='approved',
        )
        self.own_event = Event.objects.create(
            institution=self.institution,
            title='Alumni Global Event',
            start_at=timezone.now(),
            status='published',
            is_global=True,
            is_active=True,
        )
        self.other_event = Event.objects.create(
            institution=self.other_institution,
            title='Other Global Event',
            start_at=timezone.now(),
            status='published',
            is_global=True,
            is_active=True,
        )
        Event.objects.create(
            institution=self.institution,
            title='Unpublished Draft',
            start_at=timezone.now(),
            status='draft',
            is_global=True,
            is_active=True,
        )

    def test_institution_for_user_resolves_alumni_profile_institution(self):
        from utils.audience import institution_for_user

        self.assertEqual(
            institution_for_user(self.alumni_user).pk, self.institution.pk
        )

    def test_alumni_without_student_link_authenticates_and_lists_own_events(self):
        # Regression: JWT auth previously raised AttributeError because
        # alumni_profile.student is a nullable FK, making every request 500.
        client = APIClient()
        client.credentials(
            HTTP_AUTHORIZATION='Bearer '
            + str(RefreshToken.for_user(self.alumni_user).access_token)
        )
        response = client.get('/api/alumni/events/')
        self.assertEqual(response.status_code, 200, response.data)
        titles = {item['title'] for item in response.data}
        self.assertEqual(titles, {'Alumni Global Event'})


class AlumniImportTests(TestCase):
    """Tests for the bulk import exposed on the Approved Alumni page."""

    TEMPLATE_URL = '/api/alumni/admin/alumni/import/template/'
    IMPORT_URL = '/api/alumni/admin/alumni/import/'

    def setUp(self):
        clear_institution()
        set_allow_all(False)
        self.institution = Institution.objects.create(
            name='Import College',
            short_name='IMP',
        )
        self.other_institution = Institution.objects.create(
            name='Other College',
            short_name='OTH',
        )
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(
            name='super_admin',
            display_name='Super Admin',
            hierarchy_level=1,
        )
        self.alumni_role = Role.objects.create(
            name='alumni',
            display_name='Alumni',
            hierarchy_level=6,
        )
        self.student_role = Role.objects.create(
            name='student',
            display_name='Student',
            hierarchy_level=8,
        )

        self.admin = CustomUser.objects.create_user(
            email='admin@import.example',
            username='import_admin',
            first_name='Import',
            last_name='Admin',
            role=self.super_admin_role,
            password='AdminPass@123',
            institution=self.institution,
        )

        self.academic_year = AcademicYear.objects.create(
            institution=self.institution,
            year='2025-26',
            start_date=date(2025, 6, 1),
            end_date=date(2026, 3, 31),
            is_current=True,
            created_by=self.admin,
        )
        self.department = Department.objects.create(
            institution=self.institution,
            code='CSE',
            name='Computer Science',
            short_name='CSE',
            created_by=self.admin,
        )
        self.program = Program.objects.create(
            institution=self.institution,
            department=self.department,
            code='BTECH',
            name='B.Tech',
            short_name='BTECH',
            created_by=self.admin,
        )

    def tearDown(self):
        clear_institution()
        set_allow_all(False)

    @staticmethod
    def auth_client(user):
        client = APIClient()
        client.credentials(
            HTTP_AUTHORIZATION='Bearer '
            + str(RefreshToken.for_user(user).access_token)
        )
        return client

    @staticmethod
    def alumni_row(**overrides):
        row = {
            'First Name': 'Asha',
            'Last Name': 'Rao',
            'Student ID (optional)': 'STU100',
            'Department': 'CSE',
            'Program': 'B.Tech',
            'Academic Year': '2025-26',
            'Email': 'asha@example.com',
            'Date of Birth (initial password)': '05-04-2004',
            'Phone': '9876543210',
        }
        row.update(overrides)
        return row

    def workbook(self, rows, institution=None, include_instructions=True):
        institution = institution or self.institution
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = 'Approved Alumni Import'
        sheet.append([field.header for field in ALUMNI_TEMPLATE_FIELDS])
        for row in rows:
            sheet.append([
                row.get(field.header, '')
                for field in ALUMNI_TEMPLATE_FIELDS
            ])

        if include_instructions:
            instructions = workbook.create_sheet('Instructions')
            instructions['A1'] = 'Institution'
            instructions['B1'] = institution.name
            instructions['A2'] = 'Institution Short Name'
            instructions['B2'] = institution.short_name
            instructions['A3'] = 'Institution ID'
            instructions['B3'] = institution.id

        buffer = BytesIO()
        workbook.save(buffer)
        buffer.seek(0)
        return buffer

    def test_template_download_has_expected_headers_and_institution_stamp(self):
        response = self.auth_client(self.admin).get(self.TEMPLATE_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['Content-Type'],
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        workbook = load_workbook(BytesIO(response.content))
        headers = [
            cell.value
            for cell in workbook.active[1][:len(ALUMNI_TEMPLATE_FIELDS)]
        ]
        self.assertEqual(
            headers,
            [field.header for field in ALUMNI_TEMPLATE_FIELDS],
        )
        self.assertIn('Instructions', workbook.sheetnames)
        self.assertEqual(workbook['Instructions']['B2'].value, 'IMP')
        self.assertEqual(
            workbook['Instructions']['B3'].value,
            self.institution.id,
        )

    def test_preview_validates_without_creating_records(self):
        response = self.auth_client(self.admin).post(
            self.IMPORT_URL + '?preview=true',
            {'file': self.workbook([self.alumni_row()])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(response.data['errors'], [], response.data)
        set_current_institution(self.institution)
        self.assertEqual(AlumniProfile.objects.count(), 0)
        self.assertFalse(
            CustomUser.objects.filter(email='asha@example.com').exists()
        )

    def test_import_creates_approved_alumni_with_dob_password(self):
        response = self.auth_client(self.admin).post(
            self.IMPORT_URL,
            {'file': self.workbook([self.alumni_row()])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(response.data['errors'], [], response.data)

        set_current_institution(self.institution)
        profile = AlumniProfile.objects.get()
        self.assertEqual(profile.status, 'approved')
        self.assertEqual(profile.approved_by, self.admin)
        self.assertEqual(profile.submitted_student_id, 'STU100')
        self.assertEqual(profile.date_of_birth, date(2004, 4, 5))
        self.assertEqual(profile.submitted_department, 'CSE')
        self.assertEqual(profile.submitted_program, 'B.Tech')
        self.assertEqual(profile.academic_year, '2025-2026')
        self.assertEqual(profile.current_company, '')
        self.assertEqual(profile.designation, '')
        self.assertEqual(profile.current_city, '')
        self.assertEqual(profile.linkedin_url, '')
        self.assertEqual(profile.github_url, '')
        self.assertEqual(profile.portfolio_url, '')
        self.assertEqual(profile.user.email, 'asha@example.com')
        self.assertEqual(profile.user.role, self.alumni_role)
        self.assertTrue(profile.user.is_active)
        self.assertTrue(profile.user.is_verified)
        self.assertTrue(profile.user.check_password('05042004'))

    def test_import_dob_is_not_exposed_by_profile_serializer(self):
        from .serializers import AlumniProfileSerializer

        response = self.auth_client(self.admin).post(
            self.IMPORT_URL,
            {'file': self.workbook([self.alumni_row()])},
            format='multipart',
        )
        self.assertEqual(response.status_code, 200, response.data)

        set_current_institution(self.institution)
        data = AlumniProfileSerializer(AlumniProfile.objects.get()).data
        self.assertNotIn('date_of_birth', data)

    def test_import_links_matching_student(self):
        student_user = CustomUser.objects.create_user(
            email='student@example.com',
            username='student_user',
            first_name='Student',
            last_name='One',
            role=self.student_role,
            password='StudentPass@123',
            institution=self.institution,
        )
        student = Student.objects.create(
            institution=self.institution,
            user=student_user,
            student_id='STU100',
            department=self.department,
            program=self.program,
            admission_type='regular',
            date_of_birth=date(2004, 4, 5),
            gender='other',
            academic_year=self.academic_year,
            status='passed',
        )

        response = self.auth_client(self.admin).post(
            self.IMPORT_URL,
            {'file': self.workbook([self.alumni_row(**{'Academic Year': ''})])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        set_current_institution(self.institution)
        profile = AlumniProfile.objects.get()
        student.refresh_from_db()
        self.assertEqual(profile.student_id, student.id)
        self.assertEqual(profile.submitted_student_id, 'STU100')
        self.assertEqual(profile.academic_year, '2025-2026')
        self.assertEqual(student.status, 'alumni')

    def test_import_reports_duplicate_email_within_file(self):
        response = self.auth_client(self.admin).post(
            self.IMPORT_URL + '?preview=true',
            {'file': self.workbook([
                self.alumni_row(),
                self.alumni_row(
                    Email='asha@example.com',
                    **{'Student ID (optional)': 'STU101'}
                ),
            ])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['created'], 1, response.data)
        self.assertEqual(len(response.data['errors']), 1, response.data)
        self.assertIn(
            'Duplicate email',
            response.data['errors'][0]['message'],
        )

    def test_import_reports_invalid_phone_and_missing_required_fields(self):
        response = self.auth_client(self.admin).post(
            self.IMPORT_URL + '?preview=true',
            {'file': self.workbook([
                self.alumni_row(Phone='+919876543210'),
                self.alumni_row(Email='', **{'First Name': ''}),
            ])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data['errors']), 2, response.data)
        self.assertIn('10 digits', response.data['errors'][0]['message'])
        self.assertIn(
            'First Name is required',
            response.data['errors'][1]['message'],
        )
        self.assertIn(
            'Email is required',
            response.data['errors'][1]['message'],
        )

    def test_import_rejects_template_downloaded_for_another_institution(self):
        response = self.auth_client(self.admin).post(
            self.IMPORT_URL,
            {'file': self.workbook(
                [self.alumni_row()],
                institution=self.other_institution,
            )},
            format='multipart',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('another institution', response.data['detail'])
        set_current_institution(self.institution)
        self.assertEqual(AlumniProfile.objects.count(), 0)

    def test_non_admin_cannot_download_template(self):
        student_user = CustomUser.objects.create_user(
            email='student2@example.com',
            username='student_user_2',
            first_name='Student',
            last_name='Two',
            role=self.student_role,
            password='StudentPass@123',
            institution=self.institution,
        )

        response = self.auth_client(student_user).get(self.TEMPLATE_URL)

        self.assertEqual(response.status_code, 403)
