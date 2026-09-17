"""Device-token registration for FCM push (CampusOS mobile app)."""
import logging

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import DeviceToken

logger = logging.getLogger(__name__)

VALID_PLATFORMS = {'android', 'ios', 'web'}


class DeviceTokenRegisterView(APIView):
    """POST {token, platform?} — upsert the caller's device token."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        token = (request.data.get('token') or '').strip()
        if not token:
            return Response(
                {"error": "token is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        platform = (request.data.get('platform') or 'android').lower()
        if platform not in VALID_PLATFORMS:
            platform = 'android'

        obj, created = DeviceToken.objects.update_or_create(
            token=token,
            defaults={
                'user': request.user,
                'platform': platform,
                'is_active': True,
            },
        )
        return Response(
            {"id": obj.id, "platform": obj.platform, "created": created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class DeviceTokenUnregisterView(APIView):
    """DELETE /devices/<token>/ — deactivate on logout."""

    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, token):
        updated = DeviceToken.objects.filter(
            token=token, user=request.user
        ).update(is_active=False)
        return Response({"deactivated": bool(updated)})
