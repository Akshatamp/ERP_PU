from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from institution.models import (
    clear_institution,
    get_current_allow_all,
    get_current_institution,
    set_allow_all,
    set_current_institution,
)
from notification.models import Notification
from utils.notify import send_email_auto, send_whatsapp_auto
from utils.audience import event_has_audience, event_recipient_users

from .models import Event


def event_message(event):
    message = event.description or 'A new event has been scheduled.'
    if event.venue:
        message = f'{message}\nVenue: {event.venue}'
    message = f'{message}\nStarts: {event.start_at.isoformat()}'
    if event.end_at:
        message = f'{message}\nEnds: {event.end_at.isoformat()}'
    return message


def _deliver_event_notification(notification_id):
    notification = Notification._base_manager.filter(pk=notification_id).first()
    if not notification:
        return
    previous_institution = get_current_institution()
    previous_allow_all = get_current_allow_all()
    set_current_institution(notification.institution)
    try:
        send_whatsapp_auto(notification)
        event = getattr(notification, 'event', None)
        context_rows = []
        if event:
            if event.start_at:
                context_rows.append(('Starts', timezone.localtime(event.start_at).strftime('%d %b %Y, %I:%M %p')))
            if event.end_at:
                context_rows.append(('Ends', timezone.localtime(event.end_at).strftime('%d %b %Y, %I:%M %p')))
            if event.venue:
                context_rows.append(('Venue', event.venue))
        site_url = getattr(settings, 'SITE_URL', '').rstrip('/')
        cta_url = f'{site_url}/events/' if site_url else '/events/'
        send_email_auto(
            notification,
            context={'context_rows': context_rows, 'cta_label': 'View Event', 'cta_url': cta_url},
            template_name='emails/event_email.html',
        )
    finally:
        if previous_allow_all:
            set_allow_all(True)
        elif previous_institution:
            set_current_institution(previous_institution)
        else:
            clear_institution()


def sync_published_notification(event):
    """Keep an already-published notification's content in step with the event.

    Only the stored copy is refreshed - no WhatsApp/email/FCM delivery is
    triggered, so editing a published event never re-notifies recipients.
    The recipient snapshot (``target_users``) is deliberately left untouched so
    already-sent messages keep matching the audience that received them.
    """
    if not event.published_notification_id:
        return None
    notification = Notification._base_manager.filter(pk=event.published_notification_id).first()
    if not notification:
        return None
    notification.title = f'New Event: {event.title}'
    notification.message = event_message(event)
    notification.save(update_fields=['title', 'message'])
    return notification


def publish_event(event, user, request=None):
    with transaction.atomic():
        locked_event = Event.objects.select_for_update().get(pk=event.pk)
        if not locked_event.is_active:
            raise ValidationError('Cancelled events cannot be published.')
        if locked_event.published_notification_id:
            return locked_event.published_notification, False
        if locked_event.status == 'cancelled':
            raise ValidationError('Cancelled events cannot be published.')
        if not event_has_audience(locked_event):
            raise ValidationError('Select at least one audience or publish the event institution-wide.')

        recipient_ids = list(
            event_recipient_users(
                institution=locked_event.institution,
                is_global=locked_event.is_global,
                target_users=[],
                target_roles=locked_event.target_roles.values_list('name', flat=True),
                target_departments=locked_event.target_departments.values_list('id', flat=True),
                target_sections=locked_event.target_sections.values_list('id', flat=True),
            ).values_list('id', flat=True)
        )
        now = timezone.now()
        from utils.whatsapp import get_whatsapp_template
        tmpl = get_whatsapp_template('event_announcement')
        event_date = locked_event.start_at.strftime('%d %b %Y') if locked_event.start_at else ''
        event_time = locked_event.start_at.strftime('%I:%M %p') if locked_event.start_at else ''
        notification = Notification.objects.create(
            title=f'New Event: {locked_event.title}',
            message=event_message(locked_event),
            notification_type='event',
            priority='medium',
            sent_by=user,
            sent_at=now,
            is_global=locked_event.is_global,
            target_users=recipient_ids,
            target_roles=list(locked_event.target_roles.values_list('name', flat=True)),
            target_departments=list(locked_event.target_departments.values_list('id', flat=True)),
            target_sections=list(locked_event.target_sections.values_list('id', flat=True)),
            institution=locked_event.institution,
            whatsapp_template=tmpl,
            whatsapp_template_params=[locked_event.title, event_date, event_time, locked_event.venue or ''] if tmpl else [],
        )
        locked_event.published_notification = notification
        locked_event.status = 'published'
        locked_event.published_by = user
        locked_event.published_at = now
        locked_event.save(
            update_fields=[
                'published_notification', 'status', 'published_by', 'published_at', 'updated_at',
            ]
        )
        transaction.on_commit(lambda: _deliver_event_notification(notification.pk))
    return notification, True
