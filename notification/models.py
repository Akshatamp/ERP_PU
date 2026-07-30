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
    attachment = models.FileField(upload_to='notifications/%Y/%m/', blank=True, null=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class NotificationRead(InstitutionAwareModel):
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name='read_records')
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notification_reads')
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('notification', 'user')

    def __str__(self):
        return f"{self.user.username} read {self.notification.title}"
