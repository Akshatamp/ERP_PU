from datetime import timedelta
from io import BytesIO
from unittest import mock
import json
import os
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import CustomUser, Role
from academic.models import AcademicYear, CourseYear, Department, Program, Section
from institution.models import Institution, set_allow_all, set_current_institution
from notification.models import Notification
from student.models import Student, StudentAcademicRecord
from utils.audience import resolve_users_for_targets
from utils.whatsapp import resolve_notification_users

from .models import Event, EventImage

GALLERY_MEDIA_ROOT = tempfile.mkdtemp(prefix='event-gallery-tests-')


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


def image_file(name='poster.png'):
    from PIL import Image
    buffer = BytesIO()
    Image.new('RGB', (4, 4), (120, 160, 200)).save(buffer, format='PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


def oversized_image_file():
    from PIL import Image
    import os
    size = 2000
    image = Image.frombytes('RGB', (size, size), os.urandom(size * size * 3))
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    return SimpleUploadedFile('huge.png', buffer.getvalue(), content_type='image/png')


@override_settings(EMAIL_AUTO_SEND=False, WHATSAPP_AUTO_SEND=False)
class EventApiTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.addCleanup(set_allow_all, True)
        self.institution = Institution.objects.create(name='Event College', short_name='EC')
        self.other_institution = Institution.objects.create(name='Other College', short_name='OC')
        set_current_institution(self.institution)

        self.admin_role = Role.objects.create(name='super_admin', display_name='Super Admin', hierarchy_level=1)
        self.hod_role = Role.objects.create(name='hod', display_name='Head of Department', hierarchy_level=2)
        self.faculty_role = Role.objects.create(name='faculty', display_name='Faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', display_name='Student', hierarchy_level=8)

        self.admin = CustomUser.objects.create(
            username='event_admin', email='event_admin@example.com', role=self.admin_role,
            institution=self.institution, first_name='Event', last_name='Admin',
        )
        self.hod = CustomUser.objects.create(
            username='event_hod', email='event_hod@example.com', role=self.hod_role,
            institution=self.institution, first_name='Event', last_name='Hod',
        )
        self.faculty = CustomUser.objects.create(
            username='event_faculty', email='event_faculty@example.com', role=self.faculty_role,
            institution=self.institution, first_name='Event', last_name='Faculty',
        )
        self.student_user = CustomUser.objects.create(
            username='event_student', email='event_student@example.com', role=self.student_role,
            institution=self.institution, first_name='Event', last_name='Student',
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True,
        )
        self.department = Department.objects.create(
            code='EVT', name='Event Studies', short_name='EVT', institution=self.institution,
        )
        self.program = Program.objects.create(
            department=self.department, code='EVP', name='Event Program', short_name='EVP',
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True,
        )
        self.section = Section.objects.create(
            course_year=self.course_year, name='A', institution=self.institution,
        )
        self.student = Student.objects.create(
            user=self.student_user, student_id='EVT001', department=self.department,
            program=self.program, current_year=self.course_year, current_section=self.section,
            admission_type='regular', date_of_birth='2008-01-01', gender='other',
            academic_year=self.academic_year, institution=self.institution,
        )
        self.record = StudentAcademicRecord.objects.create(
            student=self.student, course_year=self.course_year, section=self.section,
            academic_year=self.academic_year, result_status='in_progress', institution=self.institution,
        )

    def create_event(self, **overrides):
        values = {
            'title': 'Campus Event',
            'description': 'Event details',
            'start_at': timezone.now() + timedelta(days=1),
            'institution': self.institution,
            'created_by': self.admin,
        }
        values.update(overrides)
        return Event.objects.create(**values)

    def test_students_only_see_published_matching_events(self):
        global_event = self.create_event(title='Global Event', is_global=True, status='published')
        section_event = self.create_event(title='Section Event', status='published')
        section_event.target_sections.add(self.section)
        draft_event = self.create_event(title='Draft Event', status='draft')
        draft_event.target_sections.add(self.section)
        faculty_event = self.create_event(title='Faculty Event', status='published')
        faculty_event.target_roles.add(self.faculty_role)
        other_event = Event.objects.create(
            title='Other Institution Event', start_at=timezone.now() + timedelta(days=1),
            is_global=True, status='published', institution=self.other_institution,
        )

        response = auth_client(self.student_user).get('/api/events/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = {item['id'] for item in response.data['results']}
        self.assertEqual(ids, {global_event.id, section_event.id})
        self.assertNotIn(draft_event.id, ids)
        self.assertNotIn(faculty_event.id, ids)
        self.assertNotIn(other_event.id, ids)

    def test_invalid_date_filter_returns_validation_error(self):
        response = auth_client(self.hod).get('/api/events/?start_date=not-a-date')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('start_date', response.data)

    def test_in_progress_academic_record_matches_section(self):
        self.student.current_section = None
        self.student.save(update_fields=['current_section'])
        event = self.create_event(title='Academic Record Event', status='published')
        event.target_sections.add(self.section)

        response = auth_client(self.student_user).get('/api/events/')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn(event.id, {item['id'] for item in response.data['results']})

    def test_faculty_can_create_event_and_student_cannot(self):
        payload = {
            'title': 'Faculty Created Event',
            'description': 'Created through the API',
            'start_at': (timezone.now() + timedelta(days=2)).isoformat(),
            'target_roles': [self.faculty_role.id],
        }
        response = auth_client(self.faculty).post('/api/events/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        created_event = Event._base_manager.get(pk=response.data['id'])
        self.assertEqual(created_event.created_by, self.faculty)

        response = auth_client(self.student_user).post('/api/events/', payload, format='json')
        self.assertEqual(response.status_code, 403, response.data)

    def test_hod_sees_institution_events_but_not_other_institution_events(self):
        event = self.create_event(title='Institution Event')
        other_event = Event.objects.create(
            title='Other Event', start_at=timezone.now() + timedelta(days=1), institution=self.other_institution,
        )
        response = auth_client(self.hod).get('/api/events/')
        ids = {item['id'] for item in response.data['results']}
        self.assertIn(event.id, ids)
        self.assertNotIn(other_event.id, ids)

    def test_publish_is_idempotent(self):
        event = self.create_event(title='Published Event')
        event.target_roles.add(self.faculty_role.id if hasattr(self.faculty_role, 'id') else self.faculty_role)

        with mock.patch('event.services.send_whatsapp_auto') as whatsapp, mock.patch('event.services.send_email_auto') as email, mock.patch('utils.fcm.send_notification_via_fcm', return_value={'success': True}), self.captureOnCommitCallbacks(execute=True):
            first = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
            second = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')

        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(second.status_code, 200, second.data)
        self.assertTrue(first.data['created'])
        self.assertFalse(second.data['created'])
        self.assertEqual(Notification._base_manager.filter(event=event).count(), 1)
        self.assertEqual(whatsapp.call_count, 1)
        self.assertEqual(email.call_count, 1)
        event.refresh_from_db()
        self.assertEqual(event.status, 'published')
        self.assertIsNotNone(event.published_at)

    def test_publish_without_audience_is_rejected(self):
        event = self.create_event(title='No Audience Event')
        response = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('Select at least one audience', str(response.data))
        event.refresh_from_db()
        self.assertEqual(event.status, 'draft')

    def test_publish_global_event_without_targets_succeeds(self):
        event = self.create_event(title='Wide Event', is_global=True)
        with mock.patch('event.services.send_whatsapp_auto'), mock.patch(
            'event.services.send_email_auto'
        ), mock.patch('utils.fcm.send_notification_via_fcm', return_value={'success': True}), self.captureOnCommitCallbacks(execute=True):
            response = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        event.refresh_from_db()
        self.assertEqual(event.status, 'published')

    def test_delete_published_event_deactivates_its_notification(self):
        event = self.create_event(title='Delete Event')
        event.target_roles.add(self.faculty_role)
        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ), self.captureOnCommitCallbacks(execute=True):
            published = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
        self.assertEqual(published.status_code, 200, published.data)
        notification_id = published.data['notification_id']

        response = auth_client(self.hod).delete(f'/api/events/{event.id}/')
        self.assertEqual(response.status_code, 204, response.data)
        self.assertFalse(Notification._base_manager.get(pk=notification_id).is_active)
        self.assertFalse(Event._base_manager.get(pk=event.id).is_active)

    def test_event_notification_keeps_published_recipient_snapshot(self):
        event = self.create_event(title='Snapshot Event')
        event.target_roles.add(self.faculty_role)
        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ), self.captureOnCommitCallbacks(execute=True):
            published = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
        self.assertEqual(published.status_code, 200, published.data)
        event.target_roles.clear()
        event.target_sections.add(self.section)
        notification = Notification._base_manager.get(pk=published.data['notification_id'])
        self.assertEqual({user.id for user in resolve_notification_users(notification)}, {self.faculty.id})

        student_response = auth_client(self.student_user).get(f'/api/notifications/{published.data["notification_id"]}/')
        faculty_response = auth_client(self.faculty).get(f'/api/notifications/{published.data["notification_id"]}/')
        self.assertEqual(student_response.status_code, 403, student_response.data)
        self.assertEqual(faculty_response.status_code, 200, faculty_response.data)

    def test_global_event_notification_uses_recipient_snapshot(self):
        event = self.create_event(title='Global Snapshot Event', is_global=True)
        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ), self.captureOnCommitCallbacks(execute=True):
            published = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
        new_faculty = CustomUser.objects.create(
            username='event_new_faculty', email='event_new_faculty@example.com', role=self.faculty_role,
            institution=self.institution, first_name='Event', last_name='New',
        )

        response = auth_client(new_faculty).get(f'/api/notifications/{published.data["notification_id"]}/')
        self.assertEqual(response.status_code, 403, response.data)

    def test_platform_admin_selects_institution_when_creating_event(self):
        platform_role = Role.objects.create(name='platform_admin', display_name='Platform Admin', hierarchy_level=0)
        platform_admin = CustomUser.objects.create_user(
            username='event_platform_admin', email='event_platform_admin@example.com',
            first_name='Event', last_name='Platform', password='test-password', role=platform_role,
        )
        payload = {
            'title': 'Platform Event',
            'start_at': (timezone.now() + timedelta(days=3)).isoformat(),
            'institution_id': self.institution.id,
            'target_roles': [self.faculty_role.id],
        }

        response = auth_client(platform_admin).post('/api/events/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        created_event = Event._base_manager.get(pk=response.data['id'])
        self.assertEqual(created_event.institution, self.institution)

    def test_non_platform_user_without_institution_cannot_access_events(self):
        orphan_role = Role.objects.create(name='orphan_staff', display_name='Orphan Staff', hierarchy_level=4)
        orphan_user = CustomUser.objects.create(
            username='event_orphan', email='event_orphan@example.com', role=orphan_role,
            first_name='Event', last_name='Orphan',
        )
        event = self.create_event(title='Protected Event')

        list_response = auth_client(orphan_user).get('/api/events/')
        detail_response = auth_client(orphan_user).get(f'/api/events/{event.id}/')
        publish_response = auth_client(orphan_user).post(f'/api/events/{event.id}/publish/', {}, format='json')
        self.assertEqual(list_response.status_code, 200, list_response.data)
        self.assertEqual(list_response.data['count'], 0)
        self.assertEqual(detail_response.status_code, 404, detail_response.data)
        self.assertEqual(publish_response.status_code, 404, publish_response.data)

    def test_institution_admin_cannot_create_event_in_another_institution(self):
        payload = {
            'title': 'Cross Institution Event',
            'start_at': (timezone.now() + timedelta(days=3)).isoformat(),
            'institution_id': self.other_institution.id,
            'target_roles': [self.faculty_role.id],
        }

        response = auth_client(self.admin).post('/api/events/', payload, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('institution_id', response.data)

    def test_audience_resolver_uses_or_semantics(self):
        event = self.create_event(title='OR Audience Event')
        event.target_departments.add(self.department)
        event.target_sections.add(self.section)
        recipients = resolve_users_for_targets(
            institution=self.institution,
            target_roles=[self.faculty_role.name],
            target_departments=[self.department.id],
            target_sections=[self.section.id],
        )
        self.assertIn(self.student_user, recipients)
        self.assertIn(self.faculty, recipients)

    def test_editing_published_event_syncs_notification_without_resending(self):
        event = self.create_event(title='Original Title', venue='Hall A')
        event.target_roles.add(self.faculty_role)
        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ), self.captureOnCommitCallbacks(execute=True):
            published = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
        self.assertEqual(published.status_code, 200, published.data)
        notification_id = published.data['notification_id']
        before = Notification._base_manager.get(pk=notification_id)
        snapshot = list(before.target_users or [])

        with mock.patch('event.services.send_whatsapp_auto') as whatsapp, mock.patch('event.services.send_email_auto') as email:
            response = auth_client(self.hod).patch(
                f'/api/events/{event.id}/',
                {'title': 'Renamed Event', 'venue': 'Hall B'},
                format='json',
            )

        self.assertEqual(response.status_code, 200, response.data)
        after = Notification._base_manager.get(pk=notification_id)
        self.assertEqual(after.title, 'New Event: Renamed Event')
        self.assertIn('Hall B', after.message)
        self.assertNotIn('Hall A', after.message)
        self.assertEqual(list(after.target_users or []), snapshot)
        self.assertEqual(whatsapp.call_count, 0)
        self.assertEqual(email.call_count, 0)

    def test_updating_published_event_does_not_retrigger_fcm(self):
        event = self.create_event(title='FCM Once Event')
        event.target_roles.add(self.faculty_role)
        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ) as fcm:
            with self.captureOnCommitCallbacks(execute=True):
                auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')
            self.assertEqual(fcm.call_count, 1)
            auth_client(self.hod).patch(f'/api/events/{event.id}/', {'title': 'Still Once'}, format='json')
        self.assertEqual(fcm.call_count, 1)

    def test_end_at_can_be_cleared(self):
        start = timezone.now() + timedelta(days=2)
        event = self.create_event(title='Clear End', start_at=start, end_at=start + timedelta(hours=2))
        self.assertIsNotNone(event.end_at)

        response = auth_client(self.hod).patch(f'/api/events/{event.id}/', {'end_at': None}, format='json')

        self.assertEqual(response.status_code, 200, response.data)
        event.refresh_from_db()
        self.assertIsNone(event.end_at)

    def test_end_at_empty_formdata_clears_value(self):
        start = timezone.now() + timedelta(days=2)
        event = self.create_event(title='Clear End FormData', start_at=start, end_at=start + timedelta(hours=2))

        response = auth_client(self.hod).patch(
            f'/api/events/{event.id}/',
            {'title': event.title, 'start_at': start.isoformat(), 'end_at': ''},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        event.refresh_from_db()
        self.assertIsNone(event.end_at)

    def test_global_event_creation_drops_audience_targets(self):
        payload = {
            'title': 'Global Create',
            'start_at': (timezone.now() + timedelta(days=3)).isoformat(),
            'is_global': True,
            'target_roles': [self.faculty_role.id],
        }
        response = auth_client(self.hod).post('/api/events/', payload, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        event = Event._base_manager.get(pk=response.data['id'])
        self.assertTrue(event.is_global)
        self.assertEqual(event.target_roles.count(), 0)
        self.assertEqual(event.target_departments.count(), 0)
        self.assertEqual(event.target_sections.count(), 0)

    def test_inactive_institution_cannot_be_selected_by_platform_admin(self):
        platform_role = Role.objects.create(name='platform_admin', display_name='Platform Admin 2', hierarchy_level=0)
        platform_admin = CustomUser.objects.create_user(
            username='event_platform_admin_2', email='event_platform_admin_2@example.com',
            first_name='Event', last_name='Platform2', password='test-password', role=platform_role,
        )
        self.other_institution.is_active = False
        self.other_institution.save(update_fields=['is_active'])
        payload = {
            'title': 'Inactive Institution Event',
            'start_at': (timezone.now() + timedelta(days=3)).isoformat(),
            'institution_id': self.other_institution.id,
            'target_roles': [self.faculty_role.id],
        }

        response = auth_client(platform_admin).post('/api/events/', payload, format='json')

        self.assertEqual(response.status_code, 403, response.data)


@override_settings(EMAIL_AUTO_SEND=False, WHATSAPP_AUTO_SEND=False)
class EventAudienceOptionsTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.addCleanup(set_allow_all, True)
        self.institution = Institution.objects.create(name='Options College', short_name='OPC')
        self.other_institution = Institution.objects.create(name='Options Other', short_name='OPO')
        set_current_institution(self.institution)

        self.platform_admin_role = Role.objects.create(
            name='platform_admin', display_name='Platform Admin', hierarchy_level=0,
        )
        self.super_admin_role = Role.objects.create(
            name='super_admin', display_name='Super Admin', hierarchy_level=1,
        )
        self.hod_role = Role.objects.create(name='hod', display_name='Head of Department', hierarchy_level=2)
        self.unused_role = Role.objects.create(name='principal', display_name='Principal', hierarchy_level=3)
        self.faculty_role = Role.objects.create(name='faculty', display_name='Faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', display_name='Student', hierarchy_level=8)

        self.super_admin = CustomUser.objects.create(
            username='options_super_admin', email='options_super_admin@example.com',
            role=self.super_admin_role, institution=self.institution,
        )
        self.platform_admin = CustomUser.objects.create(
            username='options_platform_admin', email='options_platform_admin@example.com',
            role=self.platform_admin_role, institution=self.institution,
        )
        self.hod = CustomUser.objects.create(
            username='options_hod', email='options_hod@example.com', role=self.hod_role, institution=self.institution,
        )
        self.faculty = CustomUser.objects.create(
            username='options_faculty', email='options_faculty@example.com',
            role=self.faculty_role, institution=self.institution,
        )
        self.inactive_faculty = CustomUser.objects.create(
            username='options_inactive_faculty', email='options_inactive_faculty@example.com',
            role=self.faculty_role, institution=self.institution, is_active=False,
        )
        self.other_faculty = CustomUser.objects.create(
            username='options_other_faculty', email='options_other_faculty@example.com',
            role=self.faculty_role, institution=self.other_institution,
        )
        self.student_user = CustomUser.objects.create(
            username='options_student', email='options_student@example.com',
            role=self.student_role, institution=self.institution,
        )
        self.orphan_admin = CustomUser.objects.create(
            username='options_orphan_admin', email='options_orphan_admin@example.com', role=self.hod_role,
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True,
        )
        self.department = Department.objects.create(
            code='OPT', name='Options Studies', short_name='OPT', institution=self.institution,
        )
        self.inactive_department = Department.objects.create(
            code='OPX', name='Options Retired', short_name='OPX', institution=self.institution, is_active=False,
        )
        self.other_department = Department.objects.create(
            code='OPO', name='Options Other Studies', short_name='OPO', institution=self.other_institution,
        )
        self.program = Program.objects.create(
            department=self.department, code='OPG', name='Options Program', short_name='OPG',
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I', academic_year=self.academic_year, is_current=True,
        )
        self.section = Section.objects.create(
            course_year=self.course_year, name='A', institution=self.institution,
        )
        self.inactive_section = Section.objects.create(
            course_year=self.course_year, name='Z', institution=self.institution, is_active=False,
        )

    def role_names(self, response):
        return {item['name'] for item in response.data['roles']}

    def test_roles_include_only_roles_with_active_users_in_institution(self):
        response = auth_client(self.hod).get('/api/events/audience-options/')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            self.role_names(response),
            {'super_admin', 'hod', 'faculty', 'student'},
            response.data,
        )

    def test_platform_admin_role_is_hidden_and_super_admin_is_kept(self):
        response = auth_client(self.hod).get('/api/events/audience-options/')

        self.assertNotIn('platform_admin', self.role_names(response))
        self.assertIn('super_admin', self.role_names(response))

    def test_role_user_counts_exclude_inactive_users(self):
        response = auth_client(self.hod).get('/api/events/audience-options/')
        counts = {item['name']: item['user_count'] for item in response.data['roles']}

        self.assertEqual(counts['faculty'], 1)
        self.assertEqual(counts['hod'], 1)
        self.assertEqual(counts['student'], 1)
        self.assertEqual(counts['super_admin'], 1)

    def test_roles_are_ordered_by_hierarchy(self):
        response = auth_client(self.hod).get('/api/events/audience-options/')
        names = [item['name'] for item in response.data['roles']]

        self.assertEqual(names, sorted(names, key=lambda name: getattr(self, f'{name}_role').hierarchy_level))

    def test_departments_and_sections_are_scoped_to_institution(self):
        response = auth_client(self.hod).get('/api/events/audience-options/')

        self.assertEqual([item['name'] for item in response.data['departments']], [self.department.name])
        self.assertEqual([item['name'] for item in response.data['sections']], [self.section.name])
        self.assertEqual(response.data['institution_id'], self.institution.id)

    def test_students_cannot_load_audience_options(self):
        response = auth_client(self.student_user).get('/api/events/audience-options/')

        self.assertEqual(response.status_code, 403, response.data)

    def test_user_without_institution_is_rejected(self):
        response = auth_client(self.orphan_admin).get('/api/events/audience-options/')

        self.assertEqual(response.status_code, 403, response.data)

    def test_hod_cannot_switch_institution_through_query_param(self):
        response = auth_client(self.hod).get(f'/api/events/audience-options/?institution={self.other_institution.id}')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['institution_id'], self.institution.id)

    def test_institution_less_platform_admin_must_request_an_institution(self):
        platform_admin = CustomUser.objects.create(
            username='options_roaming_platform', email='options_roaming_platform@example.com',
            role=self.platform_admin_role,
        )

        blocked = auth_client(platform_admin).get('/api/events/audience-options/')
        allowed = auth_client(platform_admin).get(
            f'/api/events/audience-options/?institution={self.other_institution.id}'
        )

        self.assertEqual(blocked.status_code, 403, blocked.data)
        self.assertEqual(allowed.status_code, 200, allowed.data)
        self.assertEqual(allowed.data['institution_id'], self.other_institution.id)
        self.assertIn(
            self.other_department.name,
            {item['name'] for item in allowed.data['departments']},
        )

    def test_platform_admin_with_institution_cannot_override_it(self):
        response = auth_client(self.platform_admin).get(
            f'/api/events/audience-options/?institution={self.other_institution.id}'
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['institution_id'], self.institution.id)

    def test_institution_wide_event_excludes_platform_admin_recipients(self):
        event = Event.objects.create(
            title='Institution Wide Options Event', start_at=timezone.now() + timedelta(days=1),
            is_global=True, institution=self.institution, created_by=self.hod,
        )

        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ), self.captureOnCommitCallbacks(execute=True):
            published = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')

        self.assertEqual(published.status_code, 200, published.data)
        notification = Notification._base_manager.get(pk=published.data['notification_id'])
        recipients = {int(value) for value in (notification.target_users or [])}
        self.assertNotIn(self.platform_admin.id, recipients)
        self.assertIn(self.super_admin.id, recipients)
        self.assertIn(self.faculty.id, recipients)
        self.assertIn(self.student_user.id, recipients)

    def test_role_targeted_event_still_reaches_platform_admin(self):
        event = Event.objects.create(
            title='Platform Targeted Event', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        event.target_roles.add(self.platform_admin_role)

        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ), self.captureOnCommitCallbacks(execute=True):
            published = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')

        self.assertEqual(published.status_code, 200, published.data)
        notification = Notification._base_manager.get(pk=published.data['notification_id'])
        recipients = {int(value) for value in (notification.target_users or [])}
        self.assertIn(self.platform_admin.id, recipients)


@override_settings(EMAIL_AUTO_SEND=False, WHATSAPP_AUTO_SEND=False, MEDIA_ROOT=GALLERY_MEDIA_ROOT)
class EventImageGalleryTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.addCleanup(set_allow_all, True)
        self.institution = Institution.objects.create(name='Gallery College', short_name='GLC')
        self.other_institution = Institution.objects.create(name='Gallery Other', short_name='GLO')
        set_current_institution(self.institution)

        self.hod_role = Role.objects.create(name='hod', display_name='Head of Department', hierarchy_level=2)
        self.faculty_role = Role.objects.create(name='faculty', display_name='Faculty', hierarchy_level=4)
        self.hod = CustomUser.objects.create(
            username='gallery_hod', email='gallery_hod@example.com', role=self.hod_role, institution=self.institution,
        )
        self.faculty = CustomUser.objects.create(
            username='gallery_faculty', email='gallery_faculty@example.com',
            role=self.faculty_role, institution=self.institution,
        )
        self.other_admin = CustomUser.objects.create(
            username='gallery_other_admin', email='gallery_other_admin@example.com',
            role=self.hod_role, institution=self.other_institution,
        )

    def create_payload(self, **overrides):
        payload = {
            'title': 'Gallery Event',
            'description': 'Has images',
            'start_at': (timezone.now() + timedelta(days=2)).isoformat(),
            'target_roles': [self.faculty_role.id],
        }
        payload.update(overrides)
        return payload

    def add_image(self, event, name='poster.png'):
        return event.images.create(image=image_file(name), position=event.images.count())

    def test_multiple_images_are_stored_in_order(self):
        response = auth_client(self.hod).post(
            '/api/events/',
            self.create_payload(images_upload=[
                image_file('one.png'), image_file('two.png'), image_file('three.png'),
            ]),
            format='multipart',
        )

        self.assertEqual(response.status_code, 201, response.data)
        event = Event._base_manager.get(pk=response.data['id'])
        names = [image.image.name.rsplit('/', 1)[-1] for image in event.images.all()]
        self.assertEqual(len(names), 3)
        self.assertEqual([image.position for image in event.images.all()], [0, 1, 2])
        self.assertEqual(len(response.data['images']), 3)
        self.assertTrue(all(item['image'] for item in response.data['images']))

    def test_single_image_upload_is_stored(self):
        response = auth_client(self.hod).post(
            '/api/events/', self.create_payload(images_upload=image_file('solo.png')), format='multipart',
        )

        self.assertEqual(response.status_code, 201, response.data)
        event = Event._base_manager.get(pk=response.data['id'])
        self.assertEqual(event.images.count(), 1)

    def test_event_without_images_has_empty_gallery(self):
        response = auth_client(self.hod).post('/api/events/', self.create_payload(), format='json')

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['images'], [])

    def test_non_image_upload_is_rejected(self):
        document = SimpleUploadedFile('notes.pdf', b'%PDF-1.4 test', content_type='application/pdf')

        response = auth_client(self.hod).post(
            '/api/events/', self.create_payload(images_upload=document), format='multipart',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('images_upload', response.data)

    def test_image_count_cap_is_enforced(self):
        response = auth_client(self.hod).post(
            '/api/events/',
            self.create_payload(images_upload=[image_file(f'img{index}.png') for index in range(
                EventImage.MAX_IMAGES_PER_EVENT + 1)]),
            format='multipart',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('images_upload', response.data)

    def test_oversized_image_is_rejected(self):
        response = auth_client(self.hod).post(
            '/api/events/', self.create_payload(images_upload=oversized_image_file()), format='multipart',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('images_upload', response.data)

    def test_remove_images_deletes_only_listed_images(self):
        event = Event.objects.create(
            title='Removal Event', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        first = self.add_image(event, 'keep-me.png')
        second = self.add_image(event, 'drop-me.png')
        third = self.add_image(event, 'keep-me-too.png')

        response = auth_client(self.hod).patch(
            f'/api/events/{event.id}/',
            {'title': event.title, 'start_at': event.start_at.isoformat(), 'remove_images': json.dumps([second.id])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        event.refresh_from_db()
        self.assertEqual([image.id for image in event.images.all()], [first.id, third.id])

    def test_removing_an_image_removes_its_file(self):
        event = Event.objects.create(
            title='File Cleanup Event', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        image = self.add_image(event, 'temporary.png')
        stored_path = image.image.path
        self.assertTrue(os.path.exists(stored_path))

        response = auth_client(self.hod).patch(
            f'/api/events/{event.id}/',
            {'title': event.title, 'start_at': event.start_at.isoformat(), 'remove_images': json.dumps([image.id])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(os.path.exists(stored_path))
        self.assertEqual(event.images.count(), 0)

    def test_remove_images_rejects_images_from_another_event(self):
        mine = Event.objects.create(
            title='Mine', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        theirs = Event.objects.create(
            title='Theirs', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        foreign_image = self.add_image(theirs, 'foreign.png')

        response = auth_client(self.hod).patch(
            f'/api/events/{mine.id}/',
            {'title': mine.title, 'start_at': mine.start_at.isoformat(), 'remove_images': json.dumps([foreign_image.id])},
            format='multipart',
        )

        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('remove_images', response.data)
        self.assertEqual(theirs.images.count(), 1)

    def test_editing_without_image_changes_keeps_the_gallery(self):
        event = Event.objects.create(
            title='Stable Gallery', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        self.add_image(event, 'stable.png')

        response = auth_client(self.hod).patch(
            f'/api/events/{event.id}/',
            {'title': 'Stable Gallery Renamed', 'start_at': event.start_at.isoformat()},
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        event.refresh_from_db()
        self.assertEqual(event.images.count(), 1)

    def test_removing_and_adding_in_one_request_respects_the_cap(self):
        event = Event.objects.create(
            title='Swap Event', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        existing = [self.add_image(event, f'existing{index}.png') for index in range(EventImage.MAX_IMAGES_PER_EVENT)]

        response = auth_client(self.hod).patch(
            f'/api/events/{event.id}/',
            {
                'title': event.title,
                'start_at': event.start_at.isoformat(),
                'remove_images': json.dumps([existing[0].id]),
                'images_upload': [image_file('extra.png')],
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, 200, response.data)
        event.refresh_from_db()
        self.assertEqual(event.images.count(), EventImage.MAX_IMAGES_PER_EVENT)

    def test_publishing_does_not_attach_images_to_the_notification(self):
        event = Event.objects.create(
            title='Notify Event', start_at=timezone.now() + timedelta(days=1),
            is_global=True, institution=self.institution, created_by=self.hod,
        )
        self.add_image(event, 'poster.png')

        with mock.patch('event.services.send_whatsapp_auto'), mock.patch('event.services.send_email_auto'), mock.patch(
            'utils.fcm.send_notification_via_fcm', return_value={'success': True}
        ), self.captureOnCommitCallbacks(execute=True):
            published = auth_client(self.hod).post(f'/api/events/{event.id}/publish/', {}, format='json')

        self.assertEqual(published.status_code, 200, published.data)
        notification = Notification._base_manager.get(pk=published.data['notification_id'])
        self.assertFalse(notification.attachment)

    def test_list_endpoint_returns_images_for_own_institution(self):
        event = Event.objects.create(
            title='Listed Event', start_at=timezone.now() + timedelta(days=1),
            institution=self.institution, created_by=self.hod,
        )
        self.add_image(event, 'listed.png')
        other_event = Event.objects.create(
            title='Foreign Event', start_at=timezone.now() + timedelta(days=1),
            institution=self.other_institution, created_by=self.other_admin,
        )
        self.add_image(other_event, 'foreign.png')

        response = auth_client(self.hod).get('/api/events/')

        self.assertEqual(response.status_code, 200, response.data)
        rows = {item['id']: item for item in response.data['results']}
        self.assertIn(event.id, rows)
        self.assertNotIn(other_event.id, rows)
        self.assertEqual(len(rows[event.id]['images']), 1)
