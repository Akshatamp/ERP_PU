from rest_framework import permissions


class IsAlumni(permissions.BasePermission):
    """
    Permission to check if user is an alumni.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role.name == 'alumni'


class IsAlumniAdmin(permissions.BasePermission):
    """
    Permission to check if user is an alumni admin (super_admin or designated alumni admin).
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        # Check if user has role attribute
        if not hasattr(request.user, 'role') or not request.user.role:
            return False
        return request.user.role.name in ['platform_admin', 'super_admin', 'alumni_admin']


class IsSuperAdminOrAlumniAdmin(permissions.BasePermission):
    """
    Permission to check if user is super admin or alumni admin.
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        # Check if user has role attribute
        if not hasattr(request.user, 'role') or not request.user.role:
            return False
        return request.user.role.name in ['platform_admin', 'super_admin', 'alumni_admin']


class IsOwnerOrAdmin(permissions.BasePermission):
    """
    Permission to check if user is the owner of the object or an admin.
    """
    def has_object_permission(self, request, view, obj):
        if request.user.role.name in ['super_admin', 'alumni_admin']:
            return True
        
        # Check if user is the owner
        if hasattr(obj, 'user'):
            return obj.user == request.user
        if hasattr(obj, 'alumni'):
            return obj.alumni.user == request.user
        if hasattr(obj, 'posted_by'):
            return obj.posted_by.user == request.user
        
        return False


class IsRegistrationOwnerOrAdmin(permissions.BasePermission):
    """
    Permission for registration requests - only the student who requested or admin can view.
    """
    def has_object_permission(self, request, view, obj):
        if request.user.role.name in ['super_admin', 'alumni_admin']:
            return True
        
        # Check if user is the student who made the request
        if hasattr(request.user, 'student_profile'):
            return obj.student == request.user.student_profile
        
        return False
