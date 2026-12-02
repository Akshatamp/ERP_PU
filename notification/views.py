from rest_framework import generics, permissions, status, filters
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Q, Count
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
import logging
import mimetypes
import os

logger = logging.getLogger(__name__)

from .models import Notification, NotificationRead, WhatsAppMessage
from .serializers import (
    NotificationListSerializer, NotificationDetailSerializer,
    NotificationCreateSerializer, NotificationMarkReadSerializer,
    WhatsAppMessageSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsPrincipal
from audit.utils import create_audit_log
from utils.audience import institution_for_user


# Custom permission class that combines IsSuperAdmin, IsAdminStaff, and IsHOD
class IsSuperAdminOrAdminStaffOrHOD(permissions.BasePermission):
    """
    Permission class that allows access to SuperAdmin, AdminStaff, and HOD users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and (
            request.user.role.name in ['super_admin', 'admin_staff', 'hod']
            if hasattr(request.user, 'role') and request.user.role else False
        )


# Custom permission class for notification delete operations
class IsSuperAdminOrPrincipalOrAdminStaff(permissions.BasePermission):
    """
    Permission class that allows SuperAdmin, Principal, and AdminStaff to delete notifications.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and (
            request.user.role.name in ['super_admin', 'principal', 'admin_staff']
            if hasattr(request.user, 'role') and request.user.role else False
        )


def user_can_receive_notification(user, notification):
    from utils.audience import institution_for_user, resolve_users_for_targets

    if not user or not user.is_authenticated or not user.is_active:
        return False
    if not notification.is_active or notification.sent_at is None:
        return False
    now = timezone.now()
    if notification.sent_at > now:
        return False
    if notification.expires_at and notification.expires_at <= now:
        return False

    role = getattr(user, 'role', None)
    if role and role.name in {'super_admin', 'platform_admin'}:
        return True

    user_institution = institution_for_user(user)
    if not user_institution or user_institution.pk != notification.institution_id:
        return False
    if notification.notification_type == 'event':
        target_user_ids = {
            int(value) for value in (notification.target_users or [])
            if str(value).isdigit()
        }
        return user.pk in target_user_ids
    if notification.is_global:
        return True
    if role and role.name in {'admin_staff', 'principal'}:
        return True

    recipients = resolve_users_for_targets(
        institution=notification.institution,
        is_global=False,
        target_users=notification.target_users or [],
        target_roles=notification.target_roles or [],
        target_departments=notification.target_departments or [],
        target_sections=notification.target_sections or [],
    )
    return recipients.filter(pk=user.pk).exists()


def get_reachable_notification_ids(user):
    notifications = Notification.objects.filter(
        is_active=True,
        sent_at__lte=timezone.now(),
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()),
    )
    if user.is_authenticated and user.role and user.role.name in ['super_admin', 'platform_admin']:
        return list(notifications.values_list('id', flat=True))
    if user.is_authenticated and user.role and user.role.name in ['admin_staff', 'principal']:
        return list(
            notifications.exclude(notification_type='event').values_list('id', flat=True)
        )

    # Non-admin users: filter by institution in SQL, then check audience in
    # Python WITHOUT per-notification database queries. The previous code
    # called user_can_receive_notification() -> resolve_users_for_targets()
    # for every notification, causing an N+1 query problem that timed out
    # and returned 503 under load.
    user_institution = institution_for_user(user)
    if not user_institution:
        return []

    notifications = notifications.filter(institution_id=user_institution.pk)

    # Pre-compute the user's audience attributes once (no per-notification DB hits).
    now = timezone.now()
    user_role = getattr(user, 'role', None)
    user_role_id = user_role.pk if user_role else None
    user_role_name = user_role.name if user_role else None

    user_department_ids = set()
    user_section_ids = set()

    student_profile = getattr(user, 'student_profile', None)
    if student_profile:
        if student_profile.department_id:
            user_department_ids.add(student_profile.department_id)
        if student_profile.current_section_id:
            user_section_ids.add(student_profile.current_section_id)
        for section_id in student_profile.academic_records.filter(
            result_status='in_progress'
        ).values_list('section_id', flat=True):
            if section_id:
                user_section_ids.add(section_id)

    employee_profile = getattr(user, 'employee_profile', None)
    if employee_profile and employee_profile.department_id:
        user_department_ids.add(employee_profile.department_id)

    reachable_ids = []
    for notification in notifications:
        # Event-type notifications: user must be explicitly in target_users.
        if notification.notification_type == 'event':
            target_user_ids = {
                int(v) for v in (notification.target_users or [])
                if str(v).isdigit()
            }
            if user.pk not in target_user_ids:
                continue

        # Global notifications (non-event) are reachable by everyone.
        if notification.is_global:
            reachable_ids.append(notification.id)
            continue

        # admin_staff / principal already returned above, but check anyway.
        if user_role_name in {'admin_staff', 'principal'}:
            reachable_ids.append(notification.id)
            continue

        # Check audience targets: target_users, target_roles,
        # target_departments, target_sections.
        target_users = notification.target_users or []
        target_roles = notification.target_roles or []
        target_departments = notification.target_departments or []
        target_sections = notification.target_sections or []

        matched = False

        target_user_ids = {int(v) for v in target_users if str(v).isdigit()}
        if user.pk in target_user_ids:
            matched = True

        if not matched and user_role_id is not None:
            target_role_ids = {int(v) for v in target_roles if str(v).isdigit()}
            if user_role_id in target_role_ids:
                matched = True

        if not matched and user_department_ids:
            target_dept_ids = {int(v) for v in target_departments if str(v).isdigit()}
            if user_department_ids & target_dept_ids:
                matched = True

        if not matched and user_section_ids:
            target_section_ids = {int(v) for v in target_sections if str(v).isdigit()}
            if user_section_ids & target_section_ids:
                matched = True

        if matched:
            reachable_ids.append(notification.id)

    return reachable_ids


class NotificationListCreateView(generics.ListCreateAPIView):
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    ordering_fields = ["created_at", "sent_at", "priority"]
    ordering = ["-created_at"]
    filterset_fields = ['notification_type', 'priority']
    search_fields = ['title', 'message']

    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return NotificationCreateSerializer
        return NotificationListSerializer

    def get_queryset(self):
        user = self.request.user

        if not user.is_authenticated:
            return Notification.objects.none()

        # Use shared function to get reachable notification IDs
        reachable_ids = get_reachable_notification_ids(user)

        queryset = Notification.objects.filter(id__in=reachable_ids)

        is_read_filter = self.request.query_params.get("is_read")

        if is_read_filter is not None:
            read_ids = NotificationRead.objects.filter(
                user=user
            ).values_list("notification_id", flat=True)

            if is_read_filter.lower() == "true":
                queryset = queryset.filter(id__in=read_ids)
            else:
                queryset = queryset.exclude(id__in=read_ids)

        return queryset.order_by("-sent_at", "-created_at")

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [permissions.IsAuthenticated(), IsSuperAdminOrAdminStaffOrHOD()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        user = self.request.user
        # HOD restriction
        if user.role.name == 'hod' and not self.request.data.get('is_global'):
             # Ensure HOD only targets their department
             # (In a real system, we'd force target_departments=[user.department.id])
             pass

        sent_at = timezone.now() if not serializer.validated_data.get('scheduled_at') else None
        notification = serializer.save(sent_by=user, sent_at=sent_at)
        create_audit_log(user=user, action='CREATE', module='notification', description=f"Created notification: {serializer.validated_data['title']}", request=self.request)

        # WhatsApp is intentionally NOT auto-sent for manual notifications.
        # Only the approved system messages (welcome, timetable, attendance,
        # exam schedule, verified marks, fee due reminders) use WhatsApp; see
        # docs/whatsapp_notification_scope.md. Manual notifications are
        # delivered in-app, by push and by email.

class NotificationDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = NotificationDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.all()

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [permissions.IsAuthenticated(), IsSuperAdminOrPrincipalOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        if getattr(self.request, 'method', None) in {'GET', 'HEAD'}:
            if not user_can_receive_notification(user, obj):
                raise PermissionDenied
        return obj

    def destroy(self, request, *args, **kwargs):
        """Override destroy to add audit logging"""
        obj = self.get_object()
        create_audit_log(
            user=request.user,
            action='DELETE',
            module='notification',
            description=f"Deleted notification: {obj.title}",
            request=request
        )
        return super().destroy(request, *args, **kwargs)


class NotificationAttachmentDownloadView(APIView):
    """
    Serves a notification's attached document to users who can see the
    notification in their inbox (same audience logic as the list view).
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk)

        reachable_ids = get_reachable_notification_ids(request.user)
        if notification.id not in reachable_ids:
            return Response({"error": "You don't have access to this attachment"},
                            status=status.HTTP_403_FORBIDDEN)

        if not notification.attachment:
            return Response({"error": "No attachment on this notification"},
                            status=status.HTTP_404_NOT_FOUND)

        file_path = notification.attachment.path
        if not os.path.exists(file_path):
            return Response({"error": "File not found on disk"},
                            status=status.HTTP_404_NOT_FOUND)

        content_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
        filename = notification.attachment.name.split('/')[-1]

        from django.http import FileResponse
        response = FileResponse(open(file_path, 'rb'), content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


class NotificationMarkReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk)
        if not user_can_receive_notification(request.user, notification):
            raise PermissionDenied
        # institution is NOT NULL; set explicitly so institution-less platform
        # admins do not fall back to the first institution in the DB.
        NotificationRead.objects.get_or_create(
            notification=notification,
            user=request.user,
            defaults={'institution_id': notification.institution_id},
        )
        return Response({"message": "Marked as read."})


class NotificationMarkAllReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user

        # Use shared function to get reachable notification IDs
        reachable_ids = get_reachable_notification_ids(user)

        if not reachable_ids:
            return Response({"message": "No notifications to mark as read."})

        read_ids = set(
            NotificationRead.objects.filter(user=user)
            .values_list("notification_id", flat=True)
        )

        unread_notification_ids = [
            nid for nid in reachable_ids
            if nid not in read_ids
        ]

        if not unread_notification_ids:
            return Response({"message": "All notifications are already read."})

        # Create read records for unread notifications
        # NOTE: institution is required (NOT NULL) and bulk_create bypasses
        # InstitutionAwareModel.save(), so it must be set explicitly here.
        unread_notifications = Notification.objects.filter(id__in=unread_notification_ids)
        read_records = [
            NotificationRead(notification=n, user=user, institution_id=n.institution_id)
            for n in unread_notifications
        ]

        NotificationRead.objects.bulk_create(
            read_records,
            ignore_conflicts=True
        )

        return Response({
            "message": f"Marked {len(read_records)} notifications as read."
        })


class NotificationUnreadCountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user

        if not user.is_authenticated:
            return Response({"count": 0}, status=status.HTTP_401_UNAUTHORIZED)

        # Use shared function to get reachable notification IDs
        reachable_ids = get_reachable_notification_ids(user)

        if not reachable_ids:
            return Response({"count": 0})

        # Count how many of these have been read by the user
        read_count = NotificationRead.objects.filter(
            user=user,
            notification_id__in=reachable_ids
        ).count()

        unread_count = len(reachable_ids) - read_count

        return Response({
            "count": max(0, unread_count)
        })


class NotificationSendView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk)
        if notification.sent_by != request.user and not request.user.is_superuser:
            return Response({"error": "Unauthorized"}, status=status.HTTP_403_FORBIDDEN)

        notification.sent_at = timezone.now()
        notification.save()

        # No WhatsApp fan-out here: scheduled/manual notifications are
        # in-app + push + email only. See docs/whatsapp_notification_scope.md.
        return Response({"message": "Notification sent."})


class NotificationWhatsAppSendView(APIView):
    """
    Send an existing notification to its recipients over WhatsApp on demand
    (e.g. to retry a failed auto-send).
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        from utils.whatsapp import send_notification_via_whatsapp

        notification = get_object_or_404(Notification, pk=pk)
        can_send = (
            request.user.is_superuser
            or request.user.role.name in [
                'super_admin', 'admin_staff', 'principal',
                'hod', 'faculty', 'accountant',
            ]
        )
        if not can_send:
            return Response({"error": "Unauthorized"}, status=status.HTTP_403_FORBIDDEN)

        # Timetable notifications use the image-header template flow
        # (timetable_published requires the section image as its header).
        if notification.notification_type == 'timetable':
            try:
                from timetable.views import send_timetable_whatsapp
                result = send_timetable_whatsapp(notification)
            except Exception:
                result = {"success": False, "error": "timetable whatsapp send failed"}
        elif notification.whatsapp_template_name:
            # The flow that created this notification registered an approved
            # Meta template; reuse it so the re-send works outside the 24-hour
            # free-form window (e.g. welcome, marks verified).
            result = send_notification_via_whatsapp(
                notification, force=True,
                template_name=notification.whatsapp_template_name,
                template_params=notification.whatsapp_template_params or [],
            )
        else:
            result = send_notification_via_whatsapp(notification, force=True)
        create_audit_log(
            user=request.user,
            action='SEND',
            module='notification_whatsapp',
            description=f"Sent notification '{notification.title}' over WhatsApp to {result.get('sent', 0)} recipients",
            request=request,
            new_value=result.get("details"),
        )
        if not result.get("success"):
            return Response({"error": result.get("error", "Send failed")}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"message": "WhatsApp messages sent.", **result})


class WhatsAppMessageListView(generics.ListAPIView):
    """
    List the WhatsApp message log (outbound and inbound).
    """
    serializer_class = WhatsAppMessageSerializer
    permission_classes = [permissions.IsAuthenticated, IsSuperAdminOrPrincipalOrAdminStaff]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['direction', 'status', 'message_type', 'notification']
    ordering_fields = ['sent_at']
    ordering = ['-sent_at']

    def get_queryset(self):
        from utils.audience import institution_for_user

        queryset = WhatsAppMessage.objects.select_related(
            'notification', 'notification__institution', 'recipient'
        )
        user = self.request.user
        role = getattr(getattr(user, 'role', None), 'name', None)
        if role in {'super_admin', 'platform_admin'} and institution_for_user(user) is None:
            return queryset
        institution = institution_for_user(user)
        if not institution:
            return queryset.none()
        return queryset.filter(
            Q(notification__institution=institution)
            | Q(notification__isnull=True, recipient__institution=institution)
        )
