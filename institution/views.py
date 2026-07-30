import secrets
import string
from django.db.models import Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView as DRFAPIView
from .models import Institution
from .serializers import InstitutionSerializer


def _generate_password(length=12):
    chars = string.ascii_letters + string.digits + "!@#$%"
    return ''.join(secrets.choice(chars) for _ in range(length))


class InstitutionListCreateView(generics.ListCreateAPIView):
    queryset = Institution.objects.all()
    serializer_class = InstitutionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Institution.objects.all()
        if not (hasattr(user, 'role') and user.role and user.role.name == 'platform_admin'):
            qs = qs.filter(id=getattr(user, 'institution_id', None))
        search = self.request.query_params.get('search', '')
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(short_name__icontains=search))
        return qs

    def perform_create(self, serializer):
        institution = serializer.save()

        from accounts.models import CustomUser, Role
        role = Role.objects.filter(name='super_admin').first()
        if not role:
            role = Role.objects.create(
                name='super_admin',
                display_name='Super Admin',
                hierarchy_level=99
            )

        password = _generate_password()
        username = 'admin_' + institution.short_name.lower().replace(' ', '_')

        CustomUser.objects.create_user(
            email=institution.email,
            username=username,
            first_name='Admin',
            last_name=institution.name,
            role=role,
            password=password,
            institution=institution,
        )

        # Attach credentials to the response so the frontend can display them
        self._admin_credentials = {
            'email': institution.email,
            'username': username,
            'password': password,
        }

    def create(self, request, *args, **kwargs):
        self._admin_credentials = None
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        data = serializer.data
        if self._admin_credentials:
            data['admin_credentials'] = self._admin_credentials
        return Response(data, status=status.HTTP_201_CREATED, headers=headers)


class InstitutionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Institution.objects.all()
    serializer_class = InstitutionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if hasattr(user, 'role') and user.role and user.role.name == 'platform_admin':
            return Institution.objects.all()
        return Institution.objects.filter(id=getattr(user, 'institution_id', None))


class ResetAdminPasswordView(DRFAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        if request.user.role.name != 'platform_admin':
            return Response({'error': 'Only platform admin can reset admin passwords'}, status=status.HTTP_403_FORBIDDEN)

        from accounts.models import CustomUser
        try:
            institution = Institution.objects.get(pk=pk)
        except Institution.DoesNotExist:
            return Response({'error': 'Institution not found'}, status=status.HTTP_404_NOT_FOUND)

        admin = CustomUser.objects.filter(role__name='super_admin', institution=institution).first()
        if not admin:
            return Response({'error': 'No super admin found for this institution'}, status=status.HTTP_404_NOT_FOUND)

        password = _generate_password()
        admin.set_password(password)
        admin.save()

        return Response({
            'email': admin.email,
            'username': admin.username,
            'password': password,
        })
