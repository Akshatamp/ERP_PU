from rest_framework import generics, permissions, status, filters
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


def get_reachable_notification_ids(user):
    """
    Shared function to get IDs of notifications reachable by a user.
    Used by both list and count endpoints to ensure consistency.
    """
    # Get all active, sent notifications
    notifications = Notification.objects.filter(
        is_active=True,
        sent_at__lte=timezone.now()
    )

    # Super admins and admin staff can see all notifications
    if user.is_authenticated and user.role and user.role.name in ['super_admin', 'admin_staff']:
        return list(notifications.values_list('id', flat=True))

    reachable_ids = []

    for notification in notifications:
        if notification.is_global:
            reachable_ids.append(notification.id)
            continue

        target_users = notification.target_users or []
        target_roles = notification.target_roles or []
        target_departments = notification.target_departments or []

        # Check if user matches (handle both string and integer IDs)
        user_matches = (
            user.id in target_users or
            str(user.id) in target_users
        )

        # Check if role matches
        role_matches = user.role.name in target_roles if user.role else False

        # Check if department matches (handle both string and integer IDs)
        dept_id = getattr(user, "department_id", None)
        department_matches = bool(
            dept_id and (
                dept_id in target_departments or
                str(dept_id) in target_departments
            )
        )

        if user_matches or role_matches or department_matches:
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

        # Auto-send over WhatsApp for immediately-sent notifications
        if notification.sent_at:
            from utils.whatsapp import send_notification_via_whatsapp
            try:
                result = send_notification_via_whatsapp(notification)
                if not result.get("success"):
                    logger.warning(
                        "WhatsApp auto-send for notification %s did not succeed: %s",
                        notification.id, result.get("error"),
                    )
            except Exception:
                logger.exception("WhatsApp auto-send failed for notification %s", notification.id)

class NotificationDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Notification.objects.all()
    serializer_class = NotificationDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [permissions.IsAuthenticated(), IsSuperAdminOrPrincipalOrAdminStaff()]
        return [permissions.IsAuthenticated()]

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        # Audience check - allow access for read operations if user is in audience
        if getattr(self.request, 'method', None) == 'GET':
            if obj.is_global:
                return obj
            if str(user.id) in (obj.target_users or []):
                return obj
            if user.role and user.role.name in (obj.target_roles or []):
                return obj
            # Department check
            dept_id = getattr(user, "department_id", None)
            if dept_id and dept_id in (obj.target_departments or []):
                return obj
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
        NotificationRead.objects.get_or_create(notification=notification, user=request.user)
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

        # Auto-send over WhatsApp whenever a notification is sent out
        from utils.whatsapp import send_notification_via_whatsapp
        try:
            result = send_notification_via_whatsapp(notification)
            if not result.get("success"):
                return Response({"message": "Notification sent.", "whatsapp": result}, status=status.HTTP_502_BAD_GATEWAY)
            return Response({"message": "Notification sent.", "whatsapp": result})
        except Exception as exc:
            logger.exception("WhatsApp auto-send failed for notification %s", notification.id)
            return Response({"message": "Notification sent.", "whatsapp": {"success": False, "error": str(exc)}})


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
        return WhatsAppMessage.objects.all()
