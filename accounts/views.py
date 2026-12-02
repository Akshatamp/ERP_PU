import logging

from rest_framework import generics, status, permissions, serializers, exceptions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenBlacklistView, TokenRefreshView
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.generics import GenericAPIView
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.crypto import get_random_string

from .models import Role, ModulePermission, CustomUser
from .serializers import (
    RoleSerializer, ModulePermissionSerializer, UserRegistrationSerializer,
    UserListSerializer, UserDetailSerializer, UserUpdateSerializer,
    ChangePasswordSerializer, LoginSerializer, FacultyHODCreateSerializer, HRUserCreateSerializer,
    ForgotPasswordSerializer, TokenRefreshSafeSerializer
)
from .permissions import IsSuperAdmin, IsOwnerOrSuperAdmin, IsPrincipal, IsHRManager
from audit.utils import create_audit_log

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

logger = logging.getLogger(__name__)


def blacklist_user_refresh_tokens(user):
    """Blacklist all outstanding refresh tokens for a user.

    Called when a user is deactivated so they are locked out immediately
    on every device - the token/refresh endpoint rejects blacklisted
    tokens and the per-request is_active check rejects access tokens.
    """
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


class LoginView(GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LoginSerializer

    @swagger_auto_schema(request_body=LoginSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)
        
        # Log login audit
        create_audit_log(
            user=user,
            action='LOGIN',
            module='auth',
            description=f'User {user.email} logged in',
            request=request
        )
        
        return Response({
            'refresh': str(refresh),
            'access': str(refresh.access_token),
            'user': UserListSerializer(user).data
        }, status=status.HTTP_200_OK)


class TokenRefreshSafeView(TokenRefreshView):
    """token/refresh that 401s (not 500s) when the token's user is gone."""

    permission_classes = [permissions.AllowAny]
    serializer_class = TokenRefreshSafeSerializer


class LogoutView(TokenBlacklistView):
    permission_classes = [permissions.AllowAny]

    @swagger_auto_schema(request_body=serializers.Serializer)
    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                self.token = refresh_token
                self.blacklist()
            
            # Log logout audit if user is authenticated
            if request.user.is_authenticated:
                create_audit_log(
                    user=request.user,
                    action='LOGOUT',
                    module='auth',
                    description=f'User {request.user.email} logged out',
                    request=request
                )
            
            return Response({'message': 'Successfully logged out'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    @swagger_auto_schema(request_body=ChangePasswordSerializer)
    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        
        # Log password change audit
        create_audit_log(
            user=request.user,
            action='PASSWORD_CHANGE',
            module='auth',
            description=f'User {request.user.email} changed password',
            request=request
        )
        
        return Response({'message': 'Password changed successfully'}, status=status.HTTP_200_OK)


class CurrentUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        # Use UserListSerializer for consistent role format (role as string).
        # Request context is required so URLs (e.g. institution_logo) are
        # rendered as absolute URLs usable outside the SPA (print windows).
        serializer = UserListSerializer(user, context={'request': request})

        # Get user's permissions
        module_permissions = ModulePermission.objects.filter(role=user.role)
        permissions_data = []
        for perm in module_permissions:
            permissions_data.append({
                'module': perm.module,
                'can_create': perm.can_create,
                'can_view': perm.can_view,
                'can_update': perm.can_update,
                'can_delete': perm.can_delete,
                'can_approve': perm.can_approve,
                'can_export': perm.can_export
            })

        return Response({
            'user': serializer.data,
            'permissions': permissions_data
        }, status=status.HTTP_200_OK)


class RoleListView(generics.ListCreateAPIView):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        role = serializer.save()
        if self.request.user.role.name == 'super_admin':
            self._create_default_module_permissions(role)

    def _create_default_module_permissions(self, role):
        from institution.models import Institution
        institution = Institution.objects.first()
        if not institution:
            return
        modules = [
            'academic_years', 'departments', 'programs', 'semesters', 'sections',
            'subjects', 'course_subjects', 'faculty_allocations', 'students', 'student_documents',
            'promotions', 'timetable', 'attendance', 'assignments', 'submissions', 'examinations',
            'marks_entry', 'results', 'fee_structures', 'fee_collections', 'scholarships',
            'employees', 'payroll', 'leave_management', 'notifications', 'reports', 'users',
            'roles', 'permissions', 'audit_logs', 'alumni'
        ]
        for module in modules:
            ModulePermission.objects.get_or_create(
                role=role,
                institution=institution,
                module=module,
                defaults={'can_create': False, 'can_view': False, 'can_update': False,
                          'can_delete': False, 'can_approve': False, 'can_export': False}
            )

    def create(self, request, *args, **kwargs):
        if request.user.role.name != 'super_admin':
            return Response({'error': 'Only super admin can create roles'},
                            status=status.HTTP_403_FORBIDDEN)
        return super().create(request, *args, **kwargs)


class RoleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'id'

    def update(self, request, *args, **kwargs):
        if request.user.role.name != 'super_admin':
            return Response({'error': 'Only super admin can update roles'},
                            status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if request.user.role.name != 'super_admin':
            return Response({'error': 'Only super admin can delete roles'},
                            status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)


class ModulePermissionListView(generics.ListAPIView):
    queryset = ModulePermission.objects.all()
    serializer_class = ModulePermissionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['role']


class ModulePermissionUpdateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    permission_body_schema = openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'role_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='ID of the role to update'),
            'permissions': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Schema(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'module': openapi.Schema(type=openapi.TYPE_STRING),
                        'can_create': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=False),
                        'can_view': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=False),
                        'can_update': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=False),
                        'can_delete': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=False),
                        'can_approve': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=False),
                        'can_export': openapi.Schema(type=openapi.TYPE_BOOLEAN, default=False),
                    }
                )
            ),
        },
        required=['role_id', 'permissions'],
        example={
            'role_id': 2,
            'permissions': [
                {'module': 'students', 'can_view': True, 'can_create': True, 'can_update': True, 'can_delete': False, 'can_approve': False, 'can_export': True}
            ]
        },
    )

    def _check_permission(self, request):
        if request.user.role.name != 'super_admin':
            return Response({'error': 'Only super admin can manage permissions'},
                            status=status.HTTP_403_FORBIDDEN)
        return None

    @swagger_auto_schema(request_body=permission_body_schema)
    def post(self, request):
        return self.put(request)

    @swagger_auto_schema(request_body=permission_body_schema)
    def put(self, request):
        perm_error = self._check_permission(request)
        if perm_error:
            return perm_error
        
        role_id = request.data.get('role_id')
        permissions = request.data.get('permissions', [])
        
        # Support both formats: role_id separate or embedded in first permission
        if not role_id and permissions and isinstance(permissions, list) and len(permissions) > 0:
            role_id = permissions[0].get('role')
        
        if not role_id:
            return Response({'error': 'role_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            role = Role.objects.get(id=role_id)
        except Role.DoesNotExist:
            return Response({'error': 'Role not found'}, status=status.HTTP_404_NOT_FOUND)
        
        # Determine institution - use first permission's institution or user's or default
        institution_id = None
        if permissions and isinstance(permissions, list) and len(permissions) > 0:
            institution_id = permissions[0].get('institution')
        if not institution_id:
            from institution.models import Institution
            inst = Institution.objects.first()
            institution_id = inst.id if inst else 1

        # Delete existing permissions for this role
        ModulePermission.objects.filter(role=role).delete()
        
        # Create new permissions
        created_permissions = []
        for perm_data in permissions:
            module = perm_data.get('module')
            if not module:
                continue
            
            module_permission = ModulePermission.objects.create(
                role=role,
                institution_id=institution_id,
                module=module,
                can_create=perm_data.get('can_create', False),
                can_view=perm_data.get('can_view', False),
                can_update=perm_data.get('can_update', False),
                can_delete=perm_data.get('can_delete', False),
                can_approve=perm_data.get('can_approve', False),
                can_export=perm_data.get('can_export', False)
            )
            created_permissions.append(module_permission)
        
        # Log audit
        create_audit_log(
            user=request.user,
            action='UPDATE',
            module='permissions',
            description=f'Updated permissions for role {role.display_name}',
            request=request,
            old_value=None,
            new_value={'role_id': role_id, 'permissions_count': len(created_permissions)}
        )
        
        serializer = ModulePermissionSerializer(created_permissions, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class UserListCreateView(generics.ListCreateAPIView):
    queryset = CustomUser.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    # filter_backends = [DjangoFilterBackend]
    # filterset_fields = ['role', 'is_active']
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) == 'POST':
            return UserRegistrationSerializer
        return UserListSerializer
    
    def get_queryset(self):
        user = self.request.user
        queryset = CustomUser.objects.select_related('role', 'institution').all()

        # -------- Filters --------

        role = self.request.query_params.get("role")
        role__in = self.request.query_params.get("role__in")
        is_active = self.request.query_params.get("is_active")
        search = self.request.query_params.get("search")
        institution = self.request.query_params.get("institution")

        if role:
            queryset = queryset.filter(role__name=role)

        if role__in:
            role_names = role__in.split(',')
            queryset = queryset.filter(role__name__in=role_names)

        # Deactivated users are blocked from every list by default. An
        # explicit ?is_active=true|false still lets admins filter for them
        # (e.g. the Users page "Inactive" status filter to re-activate).
        if is_active is None:
            queryset = queryset.filter(is_active=True)
        else:
            queryset = queryset.filter(is_active=is_active.lower() == "true")

        if institution:
            queryset = queryset.filter(institution__short_name=institution)

        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search) |
                Q(username__icontains=search)
            )

        # -------- Permissions --------

        # Get current institution from thread-local context for filtering
        from institution.models import get_current_institution
        current_institution = get_current_institution()

        # Super admin can see all users, but filter by current institution if set
        if user.role.name == "super_admin":
            if current_institution:
                return queryset.filter(institution=current_institution)
            return queryset

        # Admin staff and principal can only see users from their institution
        if user.role.name in ["admin_staff", "principal"]:
            if user.institution:
                return queryset.filter(institution=user.institution)
            return queryset

        # HOD can see faculty and students from their institution
        if user.role.name == "hod":
            if user.institution:
                queryset = queryset.filter(institution=user.institution)
            if role or role__in:
                # If filtering by specific role, allow it
                return queryset
            # Otherwise show faculty and students from their institution
            return queryset.filter(role__name__in=["faculty", "student"])

        # Faculty can see other faculty from their institution for timetable viewing
        if user.role.name == "faculty":
            if role == "faculty" or (role__in and "faculty" in role__in):
                # Allow faculty to see other faculty from their institution
                if user.institution:
                    return queryset.filter(role__name="faculty", institution=user.institution)
                return queryset.filter(role__name="faculty")
            # Otherwise only see themselves
            return queryset.filter(id=user.id)

        # Students can view faculty from their institution for timetable viewing
        if user.role.name == "student":
            if role == "faculty" or (role__in and "faculty" in role__in):
                if user.institution:
                    return queryset.filter(role__name="faculty", institution=user.institution)
                return queryset.filter(role__name="faculty")
            return queryset.filter(id=user.id)

        # Default: return only the user themselves
        return queryset.filter(id=user.id)
    
    def perform_create(self, serializer):
        # Only super admin can create users
        if self.request.user.role.name != 'super_admin':
            return Response(
                {'error': 'Only super admin can create users'},
                status=status.HTTP_403_FORBIDDEN
            )

        # Set institution if creating a user with institution field
        # Note: CustomUser doesn't use InstitutionAwareModel, so we need to set it manually
        user_data = serializer.validated_data
        if 'institution' not in user_data:
            # Get institution from current context or request user
            from institution.models import get_current_institution, Institution
            current_institution = get_current_institution()

            if current_institution:
                serializer.validated_data['institution'] = current_institution.id
            elif hasattr(self.request.user, 'institution') and self.request.user.institution:
                serializer.validated_data['institution'] = self.request.user.institution.id
            else:
                # Fallback to first available institution
                first_institution = Institution.objects.filter(is_active=True).first()
                if first_institution:
                    serializer.validated_data['institution'] = first_institution.id

        user = serializer.save()

        # Auto-create Employee record for roles that are employees (not super_admin or hr_manager)
        roles_that_need_employee = ['faculty', 'hod', 'principal', 'admin_staff', 'accountant']
        if user.role and user.role.name in roles_that_need_employee:
            try:
                from hr.models import Employee, Designation
                from django.utils import timezone

                # Role-based designation mapping
                role_designation_map = {
                    'faculty': 'Assistant Professor',
                    'hod': 'Professor',
                    'principal': 'Principal',
                    'admin_staff': 'Administrator',
                    'accountant': 'Accountant'
                }

                designation_title = role_designation_map.get(user.role.name, 'Faculty')

                # Get or create the designation
                designation, _ = Designation.objects.get_or_create(
                    title=designation_title,
                    defaults={'department': None}
                )

                # Employment type based on role
                employment_type_map = {
                    'faculty': 'permanent',
                    'hod': 'permanent',
                    'principal': 'permanent',
                    'admin_staff': 'permanent',
                    'accountant': 'permanent'
                }

                # Generate employee ID
                import random
                import string
                year_str = str(timezone.now().year)[-2:]
                random_str = ''.join(random.choices(string.digits, k=5))
                employee_id = f'EMP{year_str}{random_str}'

                # Create Employee record
                Employee.objects.create(
                    user=user,
                    employee_id=employee_id,
                    first_name=user.first_name,
                    last_name=user.last_name,
                    designation=designation,
                    date_of_joining=timezone.now().date(),
                    employment_type=employment_type_map.get(user.role.name, 'permanent'),
                    status='active',
                    is_active=True,
                    created_by=self.request.user
                )
            except Exception as e:
                # Log error but don't fail user creation
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f'Failed to create Employee record for user {user.email}: {str(e)}')

        # Log audit
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='user',
            description=f'Created user {user.email}',
            request=self.request,
            new_value={'email': user.email, 'username': user.username}
        )

        return user


class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = CustomUser.objects.select_related('role')
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrSuperAdmin]
    lookup_field = 'id'
    
    def get_serializer_class(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH']:
            return UserUpdateSerializer
        return UserDetailSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'super_admin':
            return CustomUser.objects.all()
        return CustomUser.objects.filter(id=user.id)
    
    def perform_update(self, serializer):
        # Only super admins may activate/deactivate users
        if 'is_active' in serializer.validated_data:
            requester_role = self.request.user.role.name if self.request.user.role else None
            if requester_role not in ('super_admin', 'platform_admin'):
                raise exceptions.PermissionDenied(
                    'Only super admin can activate or deactivate users'
                )

        # Pass user_id to serializer context for email/username uniqueness validation
        serializer.context['user_id'] = self.get_object().id
        user = serializer.save()

        # Deactivated users must lose all active sessions immediately
        if not user.is_active:
            blacklist_user_refresh_tokens(user)

        # Log audit
        create_audit_log(
            user=self.request.user,
            action='UPDATE',
            module='user',
            description=f'Updated user {user.email}',
            request=self.request
        )

        return user
    
    def perform_destroy(self, instance):
        # Only super admin can deactivate users
        if self.request.user.role.name != 'super_admin':
            return Response(
                {'error': 'Only super admin can deactivate users'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Soft delete by setting is_active=False
        instance.is_active = False
        instance.save()

        # Lock the user out of all active sessions immediately
        blacklist_user_refresh_tokens(instance)

        # Log audit
        create_audit_log(
            user=self.request.user,
            action='DELETE',
            module='user',
            description=f'Deactivated user {instance.email}',
            request=self.request,
            old_value={'email': instance.email, 'is_active': True}
        )

        return Response(
            {'message': 'User deactivated successfully'},
            status=status.HTTP_200_OK
        )


class UserPermanentDeleteView(APIView):
    """Permanently remove a user (super admin only).

    The regular DELETE endpoint is a soft delete. This endpoint is the
    explicit, irreversible option exposed in the User Management page. Records
    pointing at the user through PROTECT foreign keys are cleared first so the
    delete cannot fail midway; everything else follows Django's on_delete
    rules inside a single transaction.
    """

    permission_classes = [permissions.IsAuthenticated, IsSuperAdmin]

    # related_name -> readable label for the FK fields that use PROTECT and
    # would otherwise raise ProtectedError on user.delete().
    PROTECTED_RELATIONS = (
        ('subject_allocations', 'faculty subject allocations'),
        ('assignments', 'assignments'),
        ('daily_attendance', 'daily attendance records'),
        ('invigilation_duties', 'invigilation duties'),
        ('timetable_entries', 'timetable entries'),
    )

    def post(self, request, id):
        requester = request.user
        if not requester.role or requester.role.name != 'super_admin':
            raise exceptions.PermissionDenied(
                'Only super admin can permanently delete users'
            )

        user = get_object_or_404(CustomUser, id=id)

        if user.id == requester.id:
            return Response(
                {'error': 'You cannot permanently delete your own account'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if (
            user.role and user.role.name == 'super_admin'
            and CustomUser.objects.filter(role__name='super_admin').count() <= 1
        ):
            return Response(
                {'error': 'Cannot permanently delete the last super admin'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        snapshot = {
            'id': user.id,
            'email': user.email,
            'username': user.username,
            'role': user.role.name if user.role else None,
        }
        cleaned = {}

        try:
            with transaction.atomic():
                for related_name, label in self.PROTECTED_RELATIONS:
                    deleted_count = getattr(user, related_name).all().delete()[0]
                    if deleted_count:
                        cleaned[label] = deleted_count

                # Kill every outstanding session before the account disappears.
                blacklist_user_refresh_tokens(user)

                user.delete()

                create_audit_log(
                    user=requester,
                    action='PERMANENT_DELETE',
                    module='user',
                    description=(
                        f'Permanently deleted user {snapshot["email"]} '
                        f'(id={snapshot["id"]})'
                    ),
                    request=request,
                    old_value=snapshot,
                    new_value={'deleted_related': cleaned},
                )
        except Exception as exc:
            logger.exception('Permanent delete failed for user %s', id)
            return Response(
                {'error': f'Permanent delete failed: {exc}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response({
            'message': 'User permanently deleted',
            'deleted_user': snapshot,
            'deleted_related': cleaned,
        }, status=status.HTTP_200_OK)


class FacultyHODUserCreateView(generics.CreateAPIView):
    """
    API endpoint for Principals to create Faculty and HOD user accounts.
    This is a dedicated endpoint that allows principals to create new users
    with faculty or hod roles, including setting their initial password.
    """
    permission_classes = [IsPrincipal]
    serializer_class = FacultyHODCreateSerializer

    def perform_create(self, serializer):
        user = serializer.save()

        # Log audit
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='user',
            description=f'Principal created {user.role.name} user {user.email}',
            request=self.request,
            new_value={'email': user.email, 'username': user.username, 'role': user.role.name}
        )

        return user


class HRUserCreateView(generics.CreateAPIView):
    """
    API endpoint for HR Managers to create Faculty, Admin Staff, and Accountant user accounts.
    This is a dedicated endpoint that allows HR managers to create new users
    with faculty, admin_staff, or accountant roles, including setting their initial password.
    """
    permission_classes = [IsHRManager]
    serializer_class = HRUserCreateSerializer

    def perform_create(self, serializer):
        user = serializer.save()

        # Log audit
        create_audit_log(
            user=self.request.user,
            action='CREATE',
            module='user',
            description=f'HR Manager created {user.role.name} user {user.email}',
            request=self.request,
            new_value={'email': user.email, 'username': user.username, 'role': user.role.name}
        )

        return user


class UserResetPasswordView(APIView):
    """
    API endpoint for Super Admin / Platform Admin to reset another user's password.
    A new random password is generated, applied and returned once so the admin
    can share it with the user (faculty / accountant / admin staff / hr, etc.).
    """
    permission_classes = [permissions.IsAuthenticated]

    @swagger_auto_schema(request_body=serializers.Serializer, responses={200: 'New password'})
    def post(self, request, id):
        requester = request.user
        requester_role = requester.role.name if requester.role else None
        if requester_role not in ('super_admin', 'platform_admin'):
            return Response(
                {'detail': 'Only super admin can reset passwords'},
                status=status.HTTP_403_FORBIDDEN
            )

        target_user = get_object_or_404(CustomUser, id=id)
        target_role = target_user.role.name if target_user.role else None

        if target_role == 'platform_admin' and requester_role != 'platform_admin':
            return Response(
                {'detail': 'Platform admin passwords can only be reset by a platform admin'},
                status=status.HTTP_403_FORBIDDEN
            )

        if requester_role == 'super_admin' and target_user.institution_id and requester.institution_id \
                and target_user.institution_id != requester.institution_id:
            return Response(
                {'detail': 'Cannot reset the password of a user from another institution'},
                status=status.HTTP_403_FORBIDDEN
            )

        new_password = get_random_string(length=10)
        target_user.set_password(new_password)
        target_user.save(update_fields=['password'])

        create_audit_log(
            user=requester,
            action='PASSWORD_RESET',
            module='user',
            description=f'Reset password for user {target_user.email}',
            request=request,
            new_value={'email': target_user.email, 'role': target_role}
        )

        return Response({
            'message': f'Password reset successfully for {target_user.first_name or ""} {target_user.last_name or ""}'.strip(),
            'username': target_user.username,
            'password': new_password
        }, status=status.HTTP_200_OK)


class ForgotPasswordAnonThrottle(AnonRateThrottle):
    """Limit anonymous reset attempts to slow date-of-birth guessing."""
    rate = '10/hour'


class ForgotPasswordView(GenericAPIView):
    """
    Self-service password reset for the login page. Identity is verified with
    the registered email + date of birth (student or employee profile); on
    success a new password is set immediately. No email/SMS is involved.
    """
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ForgotPasswordAnonThrottle]
    serializer_class = ForgotPasswordSerializer

    @swagger_auto_schema(request_body=ForgotPasswordSerializer)
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        create_audit_log(
            user=user,
            action='PASSWORD_RESET',
            module='auth',
            description=f'Self-service password reset for {user.email}',
            request=request,
            new_value={'email': user.email, 'role': user.role.name if user.role else None}
        )

        return Response({
            'message': 'Your password has been reset successfully. You can now sign in with your new password.'
        }, status=status.HTTP_200_OK)

