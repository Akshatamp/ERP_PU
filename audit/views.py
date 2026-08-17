from rest_framework import generics, permissions
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q

from .models import AuditLog
from .serializers import AuditLogSerializer
from accounts.permissions import IsSuperAdmin
from institution.models import get_current_institution, get_current_allow_all


class AuditLogListView(generics.ListAPIView):
    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsSuperAdmin]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['user', 'action', 'module']

    def get_queryset(self):
        queryset = AuditLog.objects.all()

        # Filter by institution - show only logs for the current user's institution
        institution = get_current_institution()
        if institution:
            queryset = queryset.filter(institution=institution)
        elif not get_current_allow_all():
            # No institution set and not allowed to see all - return empty
            return queryset.none()

        # Filter by date range
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')

        if start_date:
            queryset = queryset.filter(timestamp__gte=start_date)
        if end_date:
            queryset = queryset.filter(timestamp__lte=end_date)

        return queryset

