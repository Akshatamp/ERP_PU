from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from unittest import mock

from rest_framework.test import APIClient

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from notification.models import Notification, NotificationRead, WhatsAppMessage, EmailMessage


@override_settings(
    WHATSAPP_AUTO_SEND=True,
    EMAIL_AUTO_SEND=True,
)
class ExactlyOnceNotificationSendTests(TestCase):
    """Auto-sends must fan out exactly once, while button-driven sends
    (force=True) must re-send to every recipient."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.student = CustomUser.objects.create(
            username='stu1', email='stu@test.com', phone='9876543210',
            role=self.student_role, institution=self.institution,
            first_name='Stu', last_name='Dent',
        )
        self.teacher_role = Role.objects.create(name='faculty', hierarchy_level=5)
        self.teacher = CustomUser.objects.create(
            username='fac1', email='fac@test.com', phone='9876543211',
            role=self.teacher_role, institution=self.institution,
            first_name='Fac', last_name='Ult',
        )

    def _notification(self, **overrides):
        defaults = dict(
            title='Test', message='Body',
            sent_by=self.teacher,
            target_users=[self.student.id],
            sent_at=timezone.now(),
            institution=self.institution,
        )
        defaults.update(overrides)
        return Notification.objects.create(**defaults)

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid1', 'recipient': '+919876543210'})
    def test_whatsapp_auto_send_is_exactly_once(self, send_text):
        notification = self._notification()
        result1 = notification_whatsapp_send(notification)
        result2 = notification_whatsapp_send(notification)

        self.assertTrue(result1['success'])
        self.assertEqual(result1['sent'], 1)
        self.assertTrue(result2.get('skipped'))
        self.assertEqual(send_text.call_count, 1)
        self.assertEqual(WhatsAppMessage.objects.filter(notification=notification).count(), 1)
        notification.refresh_from_db()
        self.assertIsNotNone(notification.whatsapp_sent_at)

    @mock.patch('utils.whatsapp._is_configured', return_value=True)
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': False, 'error': '131026 recipient not on WhatsApp'})
    def test_whatsapp_all_failures_report_failure(self, send_text, _configured):
        """When every recipient fails, the fan-out must not claim success; the
        first Meta error is surfaced so callers can retry or show it."""
        notification = self._notification()
        result = notification_whatsapp_send(notification)

        self.assertFalse(result['success'])
        self.assertEqual(result['sent'], 0)
        self.assertEqual(result['failed'], 1)
        self.assertIn('131026', result['error'])
        self.assertEqual(send_text.call_count, 1)
        self.assertEqual(
            WhatsAppMessage.objects.get(notification=notification).status, 'failed'
        )

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid1', 'recipient': '+919876543210'})
    def test_whatsapp_force_resend_bypasses_guard(self, send_text):
        notification = self._notification()
        notification_whatsapp_send(notification)
        result = whatsapp_force_send(notification)

        self.assertTrue(result['success'])
        self.assertEqual(send_text.call_count, 2)
        self.assertEqual(WhatsAppMessage.objects.filter(notification=notification).count(), 2)

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    def test_email_auto_send_is_exactly_once(self, send_email):
        notification = self._notification()
        result1 = notification_email_send(notification)
        result2 = notification_email_send(notification)

        self.assertTrue(result1['success'])
        self.assertEqual(result1['sent'], 1)
        self.assertTrue(result2.get('skipped'))
        self.assertEqual(send_email.call_count, 1)
        self.assertEqual(EmailMessage.objects.filter(notification=notification).count(), 1)
        notification.refresh_from_db()
        self.assertIsNotNone(notification.email_sent_at)

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    def test_email_force_resend_bypasses_guard(self, send_email):
        notification = self._notification()
        notification_email_send(notification)
        result = email_force_send(notification)

        self.assertTrue(result['success'])
        self.assertEqual(send_email.call_count, 2)
        self.assertEqual(EmailMessage.objects.filter(notification=notification).count(), 2)

    def test_migration_fields_exist(self):
        fields = {f.name for f in Notification._meta.get_fields()}
        self.assertIn('whatsapp_sent_at', fields)
        self.assertIn('email_sent_at', fields)
        self.assertIn('attachment_error', fields)

    @mock.patch('utils.whatsapp._upload_media',
                return_value={'success': True, 'media_id': 'media-1'})
    @mock.patch('utils.whatsapp.send_document_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-doc', 'recipient': '+919876543210'})
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-t', 'recipient': '+919876543210'})
    def test_whatsapp_uses_in_memory_attachment_override(self, send_text, send_doc, upload):
        """An in-memory (bytes, filename) attachment bypasses the FileField, so
        a receipt generated at payment time still rides along as a WhatsApp
        document even if the media disk write failed."""
        notification = self._notification()
        result = notification_whatsapp_send(
            notification, attachment=(b'%PDF-1.4-fake', 'receipt.pdf')
        )

        self.assertTrue(result['success'])
        self.assertEqual(upload.call_count, 1)
        self.assertEqual(upload.call_args[0][0:2], (b'%PDF-1.4-fake', 'receipt.pdf'))
        self.assertEqual(send_doc.call_count, 1)
        self.assertEqual(send_doc.call_args[0][1:3], ('media-1', 'receipt.pdf'))
        # A message with an attachment must reach the recipient exactly once:
        # never the text *and* the document.
        self.assertEqual(send_text.call_count, 0)
        self.assertEqual(WhatsAppMessage.objects.filter(notification=notification).count(), 1)

    @mock.patch('utils.whatsapp._upload_media',
                return_value={'success': True, 'media_id': 'media-1'})
    @mock.patch('utils.whatsapp.send_document_message',
                return_value={'success': False, 'error': 'media rejected'})
    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid-t', 'recipient': '+919876543210'})
    def test_whatsapp_falls_back_to_text_when_media_fails(self, send_text, send_doc, upload):
        """When the media send fails the body still goes out as text, but only
        once - the failed document is not followed by a duplicate text on its
        own success path."""
        notification = self._notification()
        result = notification_whatsapp_send(
            notification, attachment=(b'%PDF-1.4-fake', 'receipt.pdf')
        )

        self.assertTrue(result['success'])
        self.assertEqual(send_doc.call_count, 1)
        self.assertEqual(send_text.call_count, 1)
        self.assertEqual(WhatsAppMessage.objects.filter(notification=notification).count(), 1)
        self.assertEqual(
            WhatsAppMessage.objects.get(notification=notification).message_type, 'text'
        )

    @mock.patch('utils.whatsapp.send_text_message',
                return_value={'success': True, 'status': 'sent',
                              'message_id': 'wamid1', 'recipient': '+919876543210'})
    def test_whatsapp_collapses_recipients_sharing_one_phone(self, send_text):
        """Students without their own mobile fall back to a parent's number, so
        several accounts can share one inbox. A fan-out must deliver a single
        message per phone, not one per account."""
        sibling_role = self.student_role
        sibling = CustomUser.objects.create(
            username='stu2', email='stu2@test.com', phone='9876543210',
            role=sibling_role, institution=self.institution,
            first_name='Sib', last_name='Ling',
        )
        notification = self._notification(target_users=[self.student.id, sibling.id])

        result = notification_whatsapp_send(notification)

        self.assertTrue(result['success'])
        self.assertEqual(result['sent'], 1)
        self.assertEqual(send_text.call_count, 1)
        self.assertEqual(WhatsAppMessage.objects.filter(notification=notification).count(), 1)

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    def test_email_uses_in_memory_attachment_override(self, send_email):
        """An in-memory (filename, bytes) attachment bypasses the FileField, so
        a receipt generated at payment time still attaches even if the media
        disk write failed."""
        notification = self._notification()
        result = notification_email_send(
            notification, attachment=('receipt.pdf', b'%PDF-1.4-fake')
        )

        self.assertTrue(result['success'])
        self.assertEqual(send_email.call_count, 1)
        _, kwargs = send_email.call_args
        self.assertEqual(kwargs['attachments'], [('receipt.pdf', b'%PDF-1.4-fake', 'application/pdf')])


def notification_whatsapp_send(notification, attachment=None):
    from utils.notify import send_whatsapp_auto
    return send_whatsapp_auto(notification, attachment=attachment)


def whatsapp_force_send(notification):
    from utils.notify import resend_whatsapp_forced
    return resend_whatsapp_forced(notification)


def notification_email_send(notification, attachment=None):
    from utils.notify import send_email_auto
    return send_email_auto(notification, attachment=attachment)


def email_force_send(notification):
    from utils.email import send_email_notification
    return send_email_notification(notification, force=True)


class NotificationAttachmentDownloadTests(TestCase):
    """GET /api/notification/<pk>/attachment/ must serve the file to anyone
    who can see the notification in their inbox."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Attachment Test College', short_name='ATC')
        set_current_institution(self.institution)

        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.student = CustomUser.objects.create(
            username='attstu', email='attstu@test.com',
            role=self.student_role, institution=self.institution,
            first_name='Att', last_name='Student',
        )
        self.other_role = Role.objects.create(name='faculty', hierarchy_level=5)
        self.other = CustomUser.objects.create(
            username='attfac', email='attfac@test.com',
            role=self.other_role, institution=self.institution,
            first_name='Att', last_name='Faculty',
        )
        self.admin_role = Role.objects.create(name='admin_staff', hierarchy_level=2)
        self.admin = CustomUser.objects.create(
            username='attadmin', email='attadmin@test.com',
            role=self.admin_role, institution=self.institution,
            first_name='Att', last_name='Admin',
        )

        self.notification = Notification.objects.create(
            title='Fee notice', message='Receipt attached.',
            sent_by=self.admin,
            target_users=[self.student.id],
            sent_at=timezone.now(),
            institution=self.institution,
        )
        self.notification.attachment.save(
            'receipt.pdf',
            SimpleUploadedFile('receipt.pdf', b'%PDF-1.4 fake receipt'),
            save=True,
        )

    def _url(self):
        return f'/api/notifications/{self.notification.id}/attachment/'

    def test_recipient_can_download_attachment(self):
        client = APIClient()
        client.force_authenticate(user=self.student)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 200)
        body = b''.join(response.streaming_content)
        self.assertEqual(body, b'%PDF-1.4 fake receipt')
        self.assertIn('attachment; filename="receipt', response.headers['Content-Disposition'])

    def test_admin_staff_sees_all_and_can_download(self):
        client = APIClient()
        client.force_authenticate(user=self.admin)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 200, b''.join(response.streaming_content)[:200])

    def test_unrelated_user_cannot_download(self):
        client = APIClient()
        client.force_authenticate(user=self.other)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 403, response.content[:200])

    def test_download_404_when_no_attachment(self):
        self.notification.attachment.delete(save=True)
        client = APIClient()
        client.force_authenticate(user=self.student)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 404, response.content[:200])


class EmailTemplateTests(TestCase):
    """Branded HTML emails render for every type and carry an HTML part."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)
        self.role = Role.objects.create(name='student', hierarchy_level=8)
        self.user = CustomUser.objects.create(
            username='stu1', email='stu@test.com',
            role=self.role, institution=self.institution,
            first_name='Stu', last_name='Dent',
        )

    def _notification(self, **overrides):
        defaults = dict(
            title='Exam Schedule', message='Line one.\nLine two.',
            sent_by=self.user, target_users=[self.user.id],
            sent_at=timezone.now(), institution=self.institution,
        )
        defaults.update(overrides)
        return Notification.objects.create(**defaults)

    def test_every_type_template_renders(self):
        from utils.email import EMAIL_TEMPLATES, DEFAULT_EMAIL_TEMPLATE, render_notification_email

        templates = set(EMAIL_TEMPLATES.values()) | {DEFAULT_EMAIL_TEMPLATE}
        self.assertGreaterEqual(len(templates), 11)
        for template in templates:
            html = render_notification_email(self._notification(), template_name=template)
            self.assertTrue(html, template)
            self.assertIn('Exam Schedule', html)
            self.assertIn('Test College', html)

    @mock.patch('utils.email.send_email_message',
                return_value={'success': True, 'status': 'sent'})
    def test_send_email_notification_passes_html(self, send_email):
        from utils.email import send_email_notification

        result = send_email_notification(self._notification(), force=True)
        self.assertTrue(result['success'])
        _, kwargs = send_email.call_args
        self.assertIsNotNone(kwargs.get('html'))
        self.assertIn('Exam Schedule', kwargs['html'])

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        EMAIL_HOST='smtp.example.com',
        EMAIL_HOST_USER='user@example.com',
        EMAIL_USE_TLS=True,
    )
    def test_send_email_message_builds_multipart(self):
        from django.core import mail
        from utils.email import send_email_message

        result = send_email_message(
            'x@test.com', 'Hello', 'Plain body', html='<p>Rich <b>body</b></p>'
        )
        self.assertTrue(result['success'])
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.subject, 'Hello')
        self.assertEqual(message.body, 'Plain body')
        self.assertEqual(message.alternatives, [('<p>Rich <b>body</b></p>', 'text/html')])


class NotificationTenantIsolationTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.addCleanup(set_allow_all, True)

        self.inst_a = Institution.objects.create(name='Alpha', short_name='ALP')
        self.inst_b = Institution.objects.create(name='Beta', short_name='BET')

        self.student_role = Role.objects.create(name='student', hierarchy_level=8)
        self.principal_role = Role.objects.create(name='principal', hierarchy_level=4)
        self.platform_role = Role.objects.create(name='platform_admin', hierarchy_level=1)
        self.super_role = Role.objects.create(name='super_admin', hierarchy_level=0)

        self.student_a = CustomUser.objects.create(
            username='stu_a', email='stu_a@test.com', role=self.student_role,
            institution=self.inst_a, first_name='Stu', last_name='Alpha',
        )
        self.principal_a = CustomUser.objects.create(
            username='pri_a', email='pri_a@test.com', role=self.principal_role,
            institution=self.inst_a, first_name='Pri', last_name='Alpha',
        )
        self.orphan_user = CustomUser.objects.create(
            username='pri_orphan', email='pri_orphan@test.com', role=self.principal_role,
            institution=None, first_name='Pri', last_name='Orphan',
        )
        self.platform_user = CustomUser.objects.create(
            username='plat', email='plat@test.com', role=self.platform_role,
            institution=None, first_name='Plat', last_name='Form',
        )
        self.super_user = CustomUser.objects.create(
            username='sup', email='sup@test.com', role=self.super_role,
            institution=None, first_name='Sup', last_name='Erus',
        )

        set_allow_all(True)
        self.notif_a = Notification.objects.create(
            title='Alpha notice', message='Body A', sent_by=self.principal_a,
            target_users=[self.student_a.id], sent_at=timezone.now(),
            institution=self.inst_a,
        )
        self.notif_b = Notification.objects.create(
            title='Beta notice', message='Body B', sent_by=self.principal_a,
            target_users=[self.student_a.id], sent_at=timezone.now(),
            institution=self.inst_b,
        )
        self.msg_a = WhatsAppMessage.objects.create(
            notification=self.notif_a, recipient=self.student_a, phone='9999999999',
            direction='outbound', message_body='WhatsApp body A', status='sent',
        )
        self.msg_b = WhatsAppMessage.objects.create(
            notification=self.notif_b, recipient=self.student_a, phone='8888888888',
            direction='outbound', message_body='WhatsApp body B', status='sent',
        )
        set_current_institution(self.inst_a)

    def _get(self, user, url, method='get', data=None):
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=user)
        return getattr(client, method)(url, data or {})

    def test_whatsapp_log_is_tenant_scoped(self):
        response = self._get(self.principal_a, '/api/notifications/whatsapp-messages/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row['id'] for row in response.data['results']], [self.msg_a.id])

    def test_whatsapp_log_fails_closed_without_institution(self):
        response = self._get(self.orphan_user, '/api/notifications/whatsapp-messages/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['results'], [])

    def test_platform_admin_cannot_read_whatsapp_logs(self):
        response = self._get(self.platform_user, '/api/notifications/whatsapp-messages/')
        self.assertEqual(response.status_code, 403)

    def test_institution_less_super_admin_sees_all_whatsapp_logs(self):
        response = self._get(self.super_user, '/api/notifications/whatsapp-messages/')
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            [row['id'] for row in response.data['results']],
            [self.msg_a.id, self.msg_b.id],
        )

    def test_cannot_patch_another_tenants_notification(self):
        response = self._get(
            self.principal_a, f'/api/notifications/{self.notif_b.id}/', method='patch',
            data={'title': 'Hijacked'},
        )
        self.assertEqual(response.status_code, 404)
        set_allow_all(True)
        self.notif_b.refresh_from_db()
        self.assertEqual(self.notif_b.title, 'Beta notice')

    def test_mark_read_stores_notification_institution(self):
        response = self._get(
            self.student_a, f'/api/notifications/{self.notif_a.id}/mark-read/', method='post',
        )
        self.assertEqual(response.status_code, 200)
        set_allow_all(True)
        read = NotificationRead.objects.get(notification=self.notif_a, user=self.student_a)
        self.assertEqual(read.institution_id, self.inst_a.id)

    def test_platform_admin_mark_read_does_not_borrow_first_institution(self):
        set_allow_all(True)
        self.notif_a.is_global = True
        self.notif_a.save(update_fields=['is_global'])
        response = self._get(
            self.platform_user, f'/api/notifications/{self.notif_a.id}/mark-read/', method='post',
        )
        self.assertEqual(response.status_code, 200)
        set_allow_all(True)
        read = NotificationRead.objects.get(notification=self.notif_a, user=self.platform_user)
        self.assertEqual(read.institution_id, self.inst_a.id)

    def test_delivery_stamps_are_read_only(self):
        from notification.serializers import NotificationDetailSerializer
        fields = NotificationDetailSerializer().fields
        for name in ('push_sent_at', 'whatsapp_sent_at', 'email_sent_at',
                     'sent_at', 'institution', 'sent_by', 'attachment_error', 'is_active'):
            self.assertTrue(fields[name].read_only, name)

    def test_principal_sees_own_tenant_notices_but_not_other_tenants(self):
        set_allow_all(True)
        self.notif_a.target_users = []
        self.notif_a.target_roles = ['finance']
        self.notif_a.save()
        self.notif_b.target_users = []
        self.notif_b.target_roles = ['finance']
        self.notif_b.save()

        listed = self._get(self.principal_a, '/api/notifications/')
        self.assertEqual(listed.status_code, 200, listed.data)
        ids = [row['id'] for row in listed.data['results']]
        self.assertIn(self.notif_a.id, ids)
        self.assertNotIn(self.notif_b.id, ids)

        self.assertEqual(self._get(self.principal_a, f'/api/notifications/{self.notif_b.id}/').status_code, 404)

    def test_principal_does_not_bypass_event_audience(self):
        set_allow_all(True)
        self.notif_a.notification_type = 'event'
        self.notif_a.target_users = [self.student_a.id]
        self.notif_a.save()
        self.notif_b.notification_type = 'event'
        self.notif_b.target_users = [self.student_a.id]
        self.notif_b.save()

        listed = self._get(self.principal_a, '/api/notifications/')
        ids = [row['id'] for row in listed.data['results']]
        self.assertNotIn(self.notif_a.id, ids)
        self.assertNotIn(self.notif_b.id, ids)
        detail = self._get(self.principal_a, f'/api/notifications/{self.notif_a.id}/')
        self.assertEqual(detail.status_code, 403)

    def _auth_context_for(self, user):
        from config.authentication import InstitutionAwareJWTAuthentication
        from rest_framework.test import APIRequestFactory
        from rest_framework_simplejwt.authentication import JWTAuthentication

        request = APIRequestFactory().get('/api/notifications/')
        with mock.patch.object(JWTAuthentication, 'authenticate', return_value=(user, None)):
            self.assertIsNotNone(InstitutionAwareJWTAuthentication().authenticate(request))

    def test_institution_less_non_privileged_context_is_not_allow_all(self):
        self._auth_context_for(self.orphan_user)

        from institution.models import get_current_allow_all, get_current_institution
        self.assertFalse(get_current_allow_all())
        self.assertIsNone(get_current_institution())
        self.assertEqual(Notification.objects.count(), 0)

    def test_platform_admin_context_is_allow_all(self):
        self._auth_context_for(self.platform_user)

        from institution.models import get_current_allow_all
        self.assertTrue(get_current_allow_all())
        self.assertEqual(Notification.objects.count(), 2)
