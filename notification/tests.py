from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from unittest import mock

from rest_framework.test import APIClient

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from notification.models import Notification, WhatsAppMessage, EmailMessage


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