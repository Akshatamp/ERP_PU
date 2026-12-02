from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

import logging

from academic.models import Department, Section
from audit.utils import create_audit_log
from institution.models import Institution
from utils.audience import (
    audience_role_options,
    event_audience_filter,
    institution_for_user,
    user_can_receive_event,
)

from .models import Event
from .serializers import EventListSerializer, EventSerializer
from .services import publish_event, sync_published_notification


logger = logging.getLogger(__name__)


def scoped_event_queryset(user):
    try:
        queryset = Event.objects.filter(is_active=True).select_related(
            'institution', 'created_by', 'published_by', 'published_notification'
        ).prefetch_related('target_roles', 'target_departments', 'target_sections')
        role = getattr(user, 'role', None)
        role_name = role.name if role else None
        if role_name == 'student':
            institution = institution_for_user(user)
            if not institution:
                return queryset.none()
            return queryset.filter(
                institution=institution, status='published'
            ).filter(event_audience_filter(user)).distinct()
        institution = institution_for_user(user)
        if institution:
            return queryset.filter(institution=institution)
        if role_name in {'platform_admin', 'super_admin'}:
            return queryset
        return queryset.none()
    except Exception:
        logger.exception(
            "Error building scoped event queryset for user %s",
            getattr(user, 'pk', None),
        )
        return Event.objects.none()


class EventWritePermission(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        role = getattr(user, 'role', None)
        return bool(role and role.name != 'student')


def requested_audience_institution(request):
    institution = institution_for_user(request.user)
    if institution:
        return institution
    role = getattr(request.user, 'role', None)
    role_name = role.name if role else None
    if role_name not in {'platform_admin', 'super_admin'}:
        raise PermissionDenied('The current user is not associated with an institution.')
    institution_id = request.query_params.get('institution')
    if not institution_id:
        raise PermissionDenied('An institution must be selected before choosing an event audience.')
    try:
        institution_id = int(institution_id)
    except (TypeError, ValueError):
        raise ValidationError({'institution': 'Use a valid institution ID.'})
    if institution_id <= 0:
        raise ValidationError({'institution': 'Use a valid institution ID.'})
    institution = Institution.objects.filter(pk=institution_id, is_active=True).first()
    if not institution:
        raise ValidationError({'institution': 'Select an active institution.'})
    return institution


class EventAudienceOptionsView(APIView):
    permission_classes = [permissions.IsAuthenticated, EventWritePermission]

    def get(self, request):
        institution = requested_audience_institution(request)
        roles = [
            {
                'id': row['role_id'],
                'name': row['role__name'],
                'display_name': row['role__display_name'],
                'user_count': row['user_count'],
            }
            for row in audience_role_options(institution)
        ]
        departments = list(
            Department.objects.filter(institution=institution, is_active=True)
            .order_by('name')
            .values('id', 'name', 'code', 'short_name')
        )
        sections = list(
            Section.objects.filter(institution=institution, is_active=True)
            .order_by('name')
            .values('id', 'name')
        )
        return Response({
            'institution_id': institution.id,
            'institution_name': institution.name,
            'roles': roles,
            'departments': departments,
            'sections': sections,
        })


class EventListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'is_global']
    search_fields = ['title', 'description', 'venue']
    ordering_fields = ['start_at', 'end_at', 'created_at', 'updated_at']
    ordering = ['-start_at', '-created_at']

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.IsAuthenticated(), EventWritePermission()]
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return EventSerializer
        return EventListSerializer

    def get_queryset(self):
        queryset = scoped_event_queryset(self.request.user)
        role = getattr(self.request.user, 'role', None)
        role_name = role.name if role else None
        institution = institution_for_user(self.request.user)
        institution_id = self.request.query_params.get('institution_id')
        if role_name in {'platform_admin', 'super_admin'} and not institution and institution_id:
            try:
                institution_id = int(institution_id)
            except (TypeError, ValueError):
                raise ValidationError({'institution_id': 'Use a valid institution ID.'})
            if institution_id <= 0:
                raise ValidationError({'institution_id': 'Use a valid institution ID.'})
            queryset = queryset.filter(institution_id=institution_id)
        date_filters = {}
        for parameter in ('start_date', 'end_date'):
            value = self.request.query_params.get(parameter)
            if value:
                parsed_value = parse_date(value)
                if parsed_value is None:
                    raise ValidationError({parameter: 'Use a valid date in YYYY-MM-DD format.'})
                date_filters[parameter] = parsed_value
        if date_filters.get('start_date'):
            queryset = queryset.filter(start_at__date__gte=date_filters['start_date'])
        if date_filters.get('end_date'):
            queryset = queryset.filter(start_at__date__lte=date_filters['end_date'])
        return queryset

    def get_create_institution(self, request):
        institution = institution_for_user(request.user)
        if institution:
            return institution
        role = getattr(request.user, 'role', None)
        if role and role.name in {'platform_admin', 'super_admin'}:
            institution_id = request.data.get('institution_id')
            if institution_id:
                try:
                    institution_id = int(institution_id)
                except (TypeError, ValueError):
                    raise ValidationError({'institution_id': 'Use a valid institution ID.'})
                if institution_id <= 0:
                    raise ValidationError({'institution_id': 'Use a valid institution ID.'})
                institution = Institution.objects.filter(pk=institution_id, is_active=True).first()
                if institution:
                    return institution
            raise PermissionDenied('An institution must be selected before creating an event.')
        raise PermissionDenied('The current user is not associated with an institution.')

    def create(self, request, *args, **kwargs):
        institution = self.get_create_institution(request)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = serializer.save(institution=institution, created_by=request.user)
        create_audit_log(
            user=request.user,
            action='CREATE',
            module='event',
            description=f'Created event: {event.title}',
            request=request,
        )
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['institution'] = self.get_create_institution(self.request) if self.request.method == 'POST' else None
        return context


class EventDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated, EventWritePermission]
    filterset_fields = []

    def get_permissions(self):
        if self.request.method in {'GET', 'HEAD', 'OPTIONS'}:
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated(), EventWritePermission()]

    def get_queryset(self):
        return scoped_event_queryset(self.request.user)

    def get_serializer_class(self):
        return EventListSerializer if self.request.method in {'GET', 'HEAD'} else EventSerializer

    def get_object(self):
        event = super().get_object()
        role = getattr(self.request.user, 'role', None)
        if role and role.name == 'student':
            try:
                if not event.is_active or event.status != 'published' or not user_can_receive_event(self.request.user, event):
                    raise Http404
            except Exception:
                logger.exception(
                    "Error checking event access for user %s on event %s",
                    self.request.user.pk, event.pk,
                )
                # Fall back to basic checks only; do not 500 on audience errors.
                if not event.is_active or event.status != 'published':
                    raise Http404
        return event

    def perform_update(self, serializer):
        event = serializer.save()
        sync_published_notification(event)
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='event',
            description=f'Updated event: {event.title}',
            request=self.request,
        )

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.status = 'cancelled'
        instance.save(update_fields=['is_active', 'status', 'updated_at'])
        if instance.published_notification_id:
            notification = instance.published_notification
            notification.is_active = False
            notification.save(update_fields=['is_active'])
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='event',
            description=f'Cancelled event: {instance.title}',
            request=self.request,
        )


class EventPublishView(APIView):
    permission_classes = [permissions.IsAuthenticated, EventWritePermission]

    def post(self, request, pk):
        event = get_object_or_404(scoped_event_queryset(request.user), pk=pk)
        if not event.is_active:
            raise Http404
        role = getattr(request.user, 'role', None)
        if role and role.name == 'student':
            raise PermissionDenied
        notification, created = publish_event(event, request.user, request=request)
        event.refresh_from_db()
        serializer = EventSerializer(event, context={'request': request})
        if created:
            create_audit_log(
                user=request.user,
                action='CREATE',
                module='event',
                description=f'Published event: {event.title}',
                request=request,
            )
        return Response({
            'event': serializer.data,
            'notification_id': notification.id,
            'created': created,
            'message': 'Event published.' if created else 'Event was already published.',
        })
