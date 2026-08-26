from rest_framework import permissions
from .models import ModulePermission


class IsSuperAdmin(permissions.BasePermission):
    """
    Allows access only to super admin users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'super_admin'


class IsPrincipal(permissions.BasePermission):
    """
    Allows access only to principal users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'principal'


class IsHOD(permissions.BasePermission):
    """
    Allows access only to HOD users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'hod'


class IsFaculty(permissions.BasePermission):
    """
    Allows access only to faculty users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'faculty'


class IsFacultyOrAdmin(permissions.BasePermission):
    """
    Allows access to faculty users and administrative roles
    (super_admin / platform_admin / admin_staff / principal).
    """
    ADMIN_ROLES = {'faculty', 'super_admin', 'platform_admin', 'admin_staff', 'principal'}

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        role = getattr(request.user, 'role', None)
        return bool(role and role.name in self.ADMIN_ROLES)


class IsStudent(permissions.BasePermission):
    """
    Allows access only to student users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'student'


class IsAdminStaff(permissions.BasePermission):
    """
    Allows access only to admin staff users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'admin_staff'


class IsAccountant(permissions.BasePermission):
    """
    Allows access only to accountant users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'accountant'


class IsHRManager(permissions.BasePermission):
    """
    Allows access only to HR manager users.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.role.name == 'hr_manager'


class HasModulePermission(permissions.BasePermission):
    """
    Custom permission class that checks if the user has a specific module permission.
    The view should have a 'module_name' attribute or 'permission_type' attribute.
    """
    def __init__(self, permission_type=None):
        self.permission_type = permission_type
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Super admin has all permissions
        if request.user.role.name == 'super_admin':
            return True
        
        # Get the module name from the view
        module_name = getattr(view, 'module_name', None)
        if not module_name:
            return False
        
        # Get the permission type from the view or from the constructor
        permission_type = getattr(view, 'permission_type', None) or self.permission_type
        if not permission_type:
            return False
        
        # Check if the user has the required permission
        module_permission = ModulePermission.objects.filter(
            role=request.user.role,
            module=module_name
        ).first()
        if module_permission:
            return getattr(module_permission, permission_type, False)
        return False


class IsOwnerOrSuperAdmin(permissions.BasePermission):
    """
    Allows access only if the user is the owner of the object or is a super admin.
    """
    def has_object_permission(self, request, view, obj):
        # Super admin can access any object
        if request.user.role.name == 'super_admin':
            return True
        
        # Check if the user is the owner
        if hasattr(obj, 'user'):
            return obj.user == request.user
        elif hasattr(obj, 'id'):
            return obj.id == request.user.id
        
        return False

class IsSuperAdminOrHRManager(permissions.BasePermission):
    """
    Allows access to Super Admin OR HR Manager.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "hr_manager"
        ]


class IsSuperAdminOrPrincipal(permissions.BasePermission):
    """
    Allows access to Super Admin OR Principal.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "principal"
        ]


class IsSuperAdminOrAdminStaff(permissions.BasePermission):
    """
    Allows access to Super Admin OR Admin Staff.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "admin_staff"
        ]


class IsSuperAdminOrHODOrAdminStaff(permissions.BasePermission):
    """
    Allows access to Super Admin OR HOD OR Admin Staff.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "hod",
            "admin_staff"
        ]


class IsSuperAdminOrPrincipalOrAdminStaff(permissions.BasePermission):
    """
    Allows access to Super Admin OR Principal OR Admin Staff.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "principal",
            "admin_staff"
        ]


class IsSuperAdminOrHODOrAdminStaffOrPrincipal(permissions.BasePermission):
    """
    Allows access to Super Admin OR HOD OR Admin Staff OR Principal.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "hod",
            "admin_staff",
            "principal"
        ]




class IsSuperAdminOrHODOrAdminStaffOrPrincipalOrFaculty(permissions.BasePermission):
    """
    Allows access to Super Admin OR HOD OR Admin Staff OR Principal OR Faculty.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "hod",
            "admin_staff",
            "principal",
            "faculty"
        ]


class IsSuperAdminOrAccountant(permissions.BasePermission):
    """
    Allows access to Super Admin OR Accountant.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "accountant"
        ]


class IsSuperAdminOrAccountantOrHOD(permissions.BasePermission):
    """
    Allows access to Super Admin OR Accountant OR HOD.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "accountant",
            "hod"
        ]


class IsSuperAdminOrHRManagerOrPrincipal(permissions.BasePermission):
    """
    Allows access to Super Admin OR HR Manager OR Principal.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "hr_manager",
            "principal"
        ]


class IsSuperAdminOrHODOrPrincipal(permissions.BasePermission):
    """
    Allows access to Super Admin OR HOD OR Principal.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        if not hasattr(request.user, "role"):
            return False

        return request.user.role.name in [
            "super_admin",
            "hod",
            "principal"
        ]