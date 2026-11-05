import secrets
import string
from django.db import transaction
from django.db.models import Q
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView as DRFAPIView
from .models import Institution
from .serializers import InstitutionSerializer, PublicInstitutionSerializer


def _generate_password(length=12):
    chars = string.ascii_letters + string.digits + "!@#$%"
    return ''.join(secrets.choice(chars) for _ in range(length))


class PublicInstitutionListView(generics.ListAPIView):
    """
    Public list of active institutions. Used by the alumni portal so
    applicants can pick their institution during registration.
    """
    serializer_class = PublicInstitutionSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        return Institution.objects.filter(is_active=True).order_by('id')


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

        # Hide deactivated institutions by default; only show them when the
        # client explicitly asks (is_active=false / true).
        is_active_param = self.request.query_params.get('is_active', None)
        if is_active_param is not None and is_active_param != '':
            qs = qs.filter(is_active=(is_active_param.lower() == 'true'))
        else:
            qs = qs.filter(is_active=True)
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

    def perform_update(self, serializer):
        # Only platform admin / super admin may change institution details (incl. logo)
        role_name = self.request.user.role.name if getattr(self.request.user, 'role', None) else None
        if role_name not in ('platform_admin', 'super_admin'):
            raise PermissionDenied('Only platform admin or super admin can update institution details')

        institution = serializer.instance
        previous_email = institution.email
        previous_short_name = institution.short_name
        with transaction.atomic():
            institution = serializer.save()
            if institution.email.casefold() != previous_email.casefold():
                from accounts.models import CustomUser

                institution_admins = CustomUser.objects.filter(
                    institution=institution,
                    role__name='super_admin',
                )
                generated_username = 'admin_' + previous_short_name.lower().replace(' ', '_')
                institution_admin = institution_admins.filter(
                    username=generated_username,
                ).first()
                if institution_admin is None:
                    institution_admin = institution_admins.filter(
                        email__iexact=previous_email,
                    ).first()
                if institution_admin is None and institution_admins.count() == 1:
                    institution_admin = institution_admins.first()

                if institution_admin:
                    institution_admin.email = institution.email
                    institution_admin.last_name = institution.name
                    institution_admin.save(update_fields=['email', 'last_name', 'updated_at'])

    def destroy(self, request, *args, **kwargs):
        institution = self.get_object()
        # Check if permanent delete is requested
        permanent = request.query_params.get('permanent', 'false').lower() == 'true'

        if permanent:
            # Only platform admin can permanently delete
            if not (hasattr(request.user, 'role') and request.user.role and request.user.role.name == 'platform_admin'):
                return Response({'error': 'Only platform admin can permanently delete institutions'},
                              status=status.HTTP_403_FORBIDDEN)

            # Every model in the system has an institution FK with CASCADE, and
            # all PROTECT references live between institution-scoped models.
            # Django's deletion collector therefore removes the entire graph in
            # dependency order. Cross-institution rows (legacy junk from
            # testing) can PROTECT-block the cascade; they are broken
            # cross-tenant links by definition, so they are pre-cleaned
            # iteratively before the main delete - all within one transaction.
            from django.db import transaction, IntegrityError
            from django.db.models import ProtectedError, deletion

            MAX_PRECLEAN_ROUNDS = 10

            def _collect_or_raise(inst):
                collector = deletion.Collector(using='default')
                collector.collect([inst])
                return collector

            try:
                with transaction.atomic():
                    cross_links_removed = {}
                    last_protected = None
                    for _ in range(MAX_PRECLEAN_ROUNDS):
                        try:
                            _collect_or_raise(institution)
                            break
                        except ProtectedError as e:
                            # Blockers are rows in OTHER institutions (or with
                            # a NULL institution) still pointing at this
                            # institution's data - delete them via the
                            # unscoped manager so their own subtrees cascade.
                            last_protected = e.protected_objects
                            blockers = [
                                obj for obj in e.protected_objects
                                if obj.__class__.__name__ != 'Institution'
                            ]
                            if not blockers:
                                raise
                            for obj in blockers:
                                label = obj.__class__.__name__
                                try:
                                    obj.__class__._base_manager.filter(pk=obj.pk).delete()
                                except ProtectedError:
                                    # This blocker's own subtree contains
                                    # PROTECT children; the next collect round
                                    # will surface and remove those too.
                                    continue
                                cross_links_removed[label] = cross_links_removed.get(label, 0) + 1
                    else:
                        # Still blocked after the retry cap - surface the
                        # remaining blockers for manual repair.
                        raise ProtectedError(
                            'Could not collect related objects for deletion.',
                            protected_objects=last_protected or [],
                        )

                    institution.delete()

                return Response(
                    {
                        'message': 'Institution permanently deleted successfully',
                        'cross_links_removed': cross_links_removed,
                    },
                    status=status.HTTP_200_OK,
                )
            except ProtectedError as e:
                protected = ', '.join(sorted({
                    obj.__class__.__name__ for obj in e.protected_objects
                }))
                return Response({
                    'error': (
                        'Cannot delete: related records in other institutions still '
                        f'reference this institution\'s data ({protected}). '
                        'Remove those cross-institution references first.'
                    )
                }, status=status.HTTP_400_BAD_REQUEST)
            except IntegrityError as e:
                return Response({'error': f'Failed to delete institution: {str(e)}'},
                              status=status.HTTP_400_BAD_REQUEST)
        else:
            # Soft delete: deactivate instead of hard delete
            institution.is_active = False
            institution.save()
            return Response({'message': 'Institution deactivated successfully'}, status=status.HTTP_200_OK)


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
