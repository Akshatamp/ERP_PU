from rest_framework import generics, status, permissions, serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenBlacklistView
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.generics import GenericAPIView
from django.db.models import Q

from .models import Role, ModulePermission, CustomUser
from .serializers import (
    RoleSerializer, ModulePermissionSerializer, UserRegistrationSerializer,
    UserListSerializer, UserDetailSerializer, UserUpdateSerializer,
    ChangePasswordSerializer, LoginSerializer, FacultyHODCreateSerializer, HRUserCreateSerializer
)
from .permissions import IsSuperAdmin, IsOwnerOrSuperAdmin, IsPrincipal, IsHRManager
from audit.utils import create_audit_log

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi


class LoginView(GenericAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LoginSerializer

    @swagger_auto_schema(request_body=LoginSerializer)
    def post(self, request):
        print("CONTENT TYPE:", request.content_type)
        print("BODY:", request.body)
        print("DATA:", request.data)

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
        # Use UserListSerializer for consistent role format (role as string)
        serializer = UserListSerializer(user)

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


class RoleListView(generics.ListAPIView):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated]


class RoleDetailView(generics.RetrieveAPIView):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'id'


class ModulePermissionListView(generics.ListAPIView):
    queryset = ModulePermission.objects.all()
    serializer_class = ModulePermissionSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['role']


class ModulePermissionUpdateView(APIView):
    permission_classes = [IsSuperAdmin]
    
    def put(self, request):
        role_id = request.data.get('role_id')
        permissions = request.data.get('permissions', [])
        
        if not role_id:
            return Response({'error': 'role_id is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            role = Role.objects.get(id=role_id)
        except Role.DoesNotExist:
            return Response({'error': 'Role not found'}, status=status.HTTP_404_NOT_FOUND)
        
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
        if self.request.method == 'POST':
            return UserRegistrationSerializer
        return UserListSerializer
    
    def get_queryset(self):
        user = self.request.user
        queryset = CustomUser.objects.select_related('role').all()

        # -------- Filters --------

        role = self.request.query_params.get("role")
        role__in = self.request.query_params.get("role__in")
        is_active = self.request.query_params.get("is_active")
        search = self.request.query_params.get("search")

        if role:
            queryset = queryset.filter(role__name=role)

        if role__in:
            role_names = role__in.split(',')
            queryset = queryset.filter(role__name__in=role_names)

        if is_active is not None:
            queryset = queryset.filter(
                is_active=is_active.lower() == "true"
            )

        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search) |
                Q(username__icontains=search)
            )

        # -------- Permissions --------

        # These roles can see all users
        if user.role.name in ["super_admin", "admin_staff", "principal"]:
            return queryset

        # HOD can see faculty and students in their department (if filtering by role)
        if user.role.name == "hod":
            if role or role__in:
                # If filtering by specific role, allow it
                return queryset
            # Otherwise show faculty and students
            return queryset.filter(role__name__in=["faculty", "student"])

        # Faculty can see other faculty for timetable viewing
        if user.role.name == "faculty":
            if role == "faculty" or (role__in and "faculty" in role__in):
                # Allow faculty to see other faculty
                return queryset.filter(role__name="faculty")
            # Otherwise only see themselves
            return queryset.filter(id=user.id)

        # Students can view faculty for timetable viewing
        if user.role.name == "student":
            if role == "faculty" or (role__in and "faculty" in role__in):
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
        if self.request.method in ['PUT', 'PATCH']:
            return UserUpdateSerializer
        return UserDetailSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'super_admin':
            return CustomUser.objects.all()
        return CustomUser.objects.filter(id=user.id)
    
    def perform_update(self, serializer):
        user = serializer.save()
        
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

