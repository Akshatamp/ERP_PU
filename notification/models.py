from django.db import models
from accounts.models import CustomUser
from institution.models import InstitutionAwareModel

class Notification(InstitutionAwareModel):
    TYPE_CHOICES = [
        ('announcement', 'Announcement'),
        ('exam', 'Examination'),
        ('fee', 'Fee'),
        ('attendance', 'Attendance'),
        ('result', 'Result'),
        ('leave', 'Leave'),
        ('timetable', 'Timetable'),
        ('assignment', 'Assignment'),
        ('general', 'General'),
        ('emergency', 'Emergency'),
        ('event', 'Event')
    ]
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent')
    ]
    # Who receives the WhatsApp fan-out. Student-addressed messages (pending
    # fees, attendance %, marks) also target admin roles for in-app visibility,
    # but those roles must NOT get the personalized WhatsApp text, so they set
    # 'target_users_only'.
    WHATSAPP_AUDIENCE_CHOICES = [
        ('all_targets', 'All resolved targets'),
        ('target_users_only', 'Only explicitly targeted users'),
    ]

    title = models.CharField(max_length=300)
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='general')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    sent_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='sent_notifications')
    
    target_roles = models.JSONField(default=list)
    target_departments = models.JSONField(default=list)
    target_sections = models.JSONField(default=list)
    target_users = models.JSONField(default=list)
    
    is_global = models.BooleanField(default=False)
    whatsapp_audience = models.CharField(
        max_length=20, choices=WHATSAPP_AUDIENCE_CHOICES, default='all_targets'
    )
    attachment = models.FileField(upload_to='notifications/%Y/%m/', blank=True, null=True)
    # Reason an attachment failed to be generated/saved to media, when the
    # notification itself still went out (see fees/signals.py). Lets admins see
    # why a receipt is missing instead of the failure being silently dropped.
    attachment_error = models.TextField(blank=True, default="")
    scheduled_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    # Set once the FCM push fan-out has run for this notification (see
    # notification/signals.py) so a save never triggers a second push.
    push_sent_at = models.DateTimeField(null=True, blank=True)
    # Set once the WhatsApp fan-out has run for this notification (see
    # utils/whatsapp.py) so an auto-send only fans out once per notification.
    # Button-driven re-sends bypass this guard via force=True.
    whatsapp_sent_at = models.DateTimeField(null=True, blank=True)
    # Set once the email fan-out has run for this notification (see
    # utils/email.py) so an auto-send only emails recipients once.
    email_sent_at = models.DateTimeField(null=True, blank=True)
    # Approved Meta template (name + ordered body params) used for this
    # notification's WhatsApp sends, persisted by the template flows at
    # creation so the generic re-send button re-fans-out with the same
    # template instead of falling back to free-form text, which Meta rejects
    # outside the 24-hour customer-service window.
    whatsapp_template_name = models.CharField(max_length=100, blank=True, default="")
    whatsapp_template_params = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class DeviceToken(models.Model):
    """A mobile device registered for FCM push (CampusOS app)."""
    PLATFORM_CHOICES = [('android', 'Android'), ('ios', 'iOS'), ('web', 'Web')]

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='device_tokens')
    token = models.CharField(max_length=255, unique=True)
    platform = models.CharField(max_length=10, choices=PLATFORM_CHOICES, default='android')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return f"{self.user.username} ({self.platform})"

class WhatsAppMessage(models.Model):
    DIRECTION_CHOICES = [
        ('outbound', 'Outbound'),
        ('inbound', 'Inbound'),
    ]
    STATUS_CHOICES = [
        ('queued', 'Queued'),
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('read', 'Read'),
        ('failed', 'Failed'),
        ('received', 'Received'),
    ]
    TYPE_CHOICES = [
        ('text', 'Text'),
        ('template', 'Template'),
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('document', 'Document'),
        ('location', 'Location'),
        ('unknown', 'Unknown'),
    ]

    notification = models.ForeignKey(Notification, on_delete=models.SET_NULL, null=True, blank=True, related_name='whatsapp_messages')
    recipient = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='whatsapp_messages')
    phone = models.CharField(max_length=30, blank=True)
    direction = models.CharField(max_length=10, choices=DIRECTION_CHOICES, default='outbound')
    message_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='text')
    message_body = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued')
    message_id = models.CharField(max_length=100, blank=True, default="")
    error_detail = models.TextField(blank=True, default="")
    inbound_metadata = models.JSONField(default=dict, blank=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-sent_at']

    def __str__(self):
        return f"{self.direction} WhatsApp {self.message_type} to {self.phone or self.recipient_id} ({self.status})"

class NotificationRead(InstitutionAwareModel):
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name='read_records')
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notification_reads')
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('notification', 'user')

    def __str__(self):
        return f"{self.user.username} read {self.notification.title}"


class EmailMessage(models.Model):
    STATUS_CHOICES = [
        ('queued', 'Queued'),
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('failed', 'Failed'),
    ]

    notification = models.ForeignKey(Notification, on_delete=models.SET_NULL, null=True, blank=True, related_name='email_messages')
    recipient = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='email_messages')
    email = models.EmailField(blank=True)
    subject = models.CharField(max_length=500, blank=True, default="")
    message_body = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued')
    error_detail = models.TextField(blank=True, default="")
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-sent_at']

    def __str__(self):
        return f"Email to {self.email or self.recipient_id} ({self.status})"
