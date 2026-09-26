from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from accounts.models import CustomUser, Role
from academic.models import Department, Section
from institution.models import InstitutionAwareModel


class Event(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('cancelled', 'Cancelled'),
    ]

    title = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField(null=True, blank=True)
    venue = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    is_global = models.BooleanField(default=False)
    target_roles = models.ManyToManyField(Role, blank=True, related_name='targeted_events')
    target_departments = models.ManyToManyField(Department, blank=True, related_name='targeted_events')
    target_sections = models.ManyToManyField(Section, blank=True, related_name='targeted_events')
    created_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_events',
    )
    published_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='published_events',
    )
    published_at = models.DateTimeField(null=True, blank=True)
    published_notification = models.OneToOneField(
        'notification.Notification',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='event',
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_at', '-created_at']
        indexes = [
            models.Index(fields=['institution', 'status', 'start_at']),
            models.Index(fields=['institution', 'is_active']),
        ]

    def clean(self):
        super().clean()
        if self.end_at and self.start_at and self.end_at < self.start_at:
            raise ValidationError({'end_at': 'End time must be on or after the start time.'})

    def __str__(self):
        return self.title


class EventImage(models.Model):
    MAX_IMAGES_PER_EVENT = 10
    ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
    MAX_SIZE_BYTES = 10 * 1024 * 1024

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='images')
    image = models.FileField(upload_to='events/%Y/%m/')
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position', 'id']
        indexes = [models.Index(fields=['event', 'position'])]

    def __str__(self):
        return f'{self.event_id}:{self.position}:{self.image.name}'


@receiver(models.signals.pre_delete, sender=EventImage)
def delete_event_image_file(sender, instance, **kwargs):
    if not instance.image:
        return
    try:
        instance.image.delete(save=False)
    except OSError:
        pass
