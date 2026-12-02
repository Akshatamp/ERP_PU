from django.urls import path
from .views import (
    LoginView, LogoutView, ChangePasswordView, CurrentUserView,
    RoleListView, RoleDetailView, ModulePermissionListView, ModulePermissionUpdateView,
    UserListCreateView, UserDetailView, UserPermanentDeleteView,
    FacultyHODUserCreateView, HRUserCreateView,
    UserResetPasswordView, ForgotPasswordView, TokenRefreshSafeView
)

urlpatterns = [
    # Authentication endpoints
    path('login/', LoginView.as_view(), name='login'),
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot-password'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),
    path('me/', CurrentUserView.as_view(), name='current-user'),
    path('token/refresh/', TokenRefreshSafeView.as_view(), name='token-refresh'),
    
    # Role endpoints
    path('roles/', RoleListView.as_view(), name='role-list'),
    path('roles/<int:id>/', RoleDetailView.as_view(), name='role-detail'),
    
    # Permission endpoints
    path('permissions/', ModulePermissionListView.as_view(), name='permission-list'),
    path('permissions/bulk-update/', ModulePermissionUpdateView.as_view(), name='permission-bulk-update'),
    
    # User endpoints
    path('users/', UserListCreateView.as_view(), name='user-list-create'),
    path('users/<int:id>/', UserDetailView.as_view(), name='user-detail'),
    path('users/<int:id>/permanent-delete/', UserPermanentDeleteView.as_view(), name='user-permanent-delete'),
    path('users/<int:id>/reset-password/', UserResetPasswordView.as_view(), name='user-reset-password'),

    # Principal endpoint for creating Faculty and HOD users
    path('users/faculty-hod/', FacultyHODUserCreateView.as_view(), name='faculty-hod-create'),

    # HR Manager endpoint for creating Faculty, Admin Staff, and Accountant users
    path('users/hr-create/', HRUserCreateView.as_view(), name='hr-user-create'),
]
