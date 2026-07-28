from rest_framework import generics, permissions, filters
from django_filters.rest_framework import DjangoFilterBackend
from .models import Enquiry
from .serializers import (
    EnquiryListSerializer, EnquiryDetailSerializer,
    EnquiryCreateSerializer, EnquiryUpdateSerializer
)
from accounts.permissions import IsSuperAdmin
from audit.utils import create_audit_log


class EnquiryListCreateView(generics.ListCreateAPIView):
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['puc_course', 'date']
    search_fields = ['student_name', 'parent_name', 'contact_no_1', 'email_id', 'school_name', 'enquiry_no']
    ordering_fields = ['date', 'created_at', 'student_name']
    ordering = ['-date', '-created_at']

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return EnquiryCreateSerializer
        return EnquiryListSerializer

    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'super_admin':
            return Enquiry.objects.all()
        return Enquiry.objects.none()

    def perform_create(self, serializer):
        enquiry = serializer.save()
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='enquiry',
            description=f"Created enquiry {enquiry.enquiry_no} for {enquiry.student_name}",
            request=self.request,
            new_value=serializer.data
        )


class EnquiryDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return EnquiryUpdateSerializer
        return EnquiryDetailSerializer

    def get_queryset(self):
        return Enquiry.objects.all()

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='enquiry',
            description=f"Updated enquiry {instance.enquiry_no}",
            request=request
        )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        create_audit_log(
            user=request.user,
            action='DELETE',
            module='enquiry',
            description=f"Deleted enquiry {instance.enquiry_no}",
            request=request
        )
        return super().destroy(request, *args, **kwargs)
