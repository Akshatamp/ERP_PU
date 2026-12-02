from django.urls import path
from .views import (
    StudentVerificationView, AlumniRegistrationView, RegistrationStatusView,
    AlumniProfileView, AlumniDirectoryView, AlumniDetailView,
    AlumniEventsView, AlumniEventRegistrationView,
    AlumniJobsView, AlumniJobDetailView,
    AlumniMentorsView, MentorshipRequestsView, MentorshipRequestDetailView,
    AlumniAnnouncementsView,
    AdminAlumniAnnouncementsView, AdminAlumniAnnouncementDetailView,
    AdminRegistrationsView, AdminRegistrationDetailView,
    AdminApproveRegistrationView, AdminRejectRegistrationView,
    AdminAlumniListView, AdminAlumniDetailView,
    AdminSuspendAlumniView, AdminRestoreAlumniView,
    AdminPendingJobsView, AdminApproveJobView, AdminRejectJobView,
    AlumniDashboardStatsView
)
from .imports import AlumniImportView

urlpatterns = [
    # Public API endpoints
    path('verify-student/', StudentVerificationView.as_view(), name='verify-student'),
    path('register/', AlumniRegistrationView.as_view(), name='register'),
    path('registration-status/', RegistrationStatusView.as_view(), name='registration-status'),
    
    # Alumni profile endpoints
    path('profile/', AlumniProfileView.as_view(), name='profile'),
    path('directory/', AlumniDirectoryView.as_view(), name='directory'),
    path('directory/<str:alumni_id>/', AlumniDetailView.as_view(), name='alumni-detail'),
    
    # Events endpoints
    path('events/', AlumniEventsView.as_view(), name='events'),
    path('events/<int:event_id>/register/', AlumniEventRegistrationView.as_view(), name='event-register'),
    
    # Jobs endpoints
    path('jobs/', AlumniJobsView.as_view(), name='jobs'),
    path('jobs/<int:id>/', AlumniJobDetailView.as_view(), name='job-detail'),
    
    # Mentorship endpoints
    path('mentors/', AlumniMentorsView.as_view(), name='mentors'),
    path('mentorship/requests/', MentorshipRequestsView.as_view(), name='mentorship-requests'),
    path('mentorship/requests/<int:id>/', MentorshipRequestDetailView.as_view(), name='mentorship-request-detail'),
    
    # Announcements endpoints
    path('announcements/', AlumniAnnouncementsView.as_view(), name='announcements'),
    path('admin/announcements/', AdminAlumniAnnouncementsView.as_view(), name='admin-announcements'),
    path('admin/announcements/<int:announcement_id>/', AdminAlumniAnnouncementDetailView.as_view(), name='admin-announcement-detail'),
    
    # Admin endpoints
    path('admin/registrations/', AdminRegistrationsView.as_view(), name='admin-registrations'),
    path('admin/registrations/<int:id>/', AdminRegistrationDetailView.as_view(), name='admin-registration-detail'),
    path('admin/registrations/<int:registration_id>/approve/', AdminApproveRegistrationView.as_view(), name='admin-approve-registration'),
    path('admin/registrations/<int:registration_id>/reject/', AdminRejectRegistrationView.as_view(), name='admin-reject-registration'),
    
    path('admin/alumni/', AdminAlumniListView.as_view(), name='admin-alumni-list'),
    path('admin/alumni/import/template/', AlumniImportView.as_view(), name='admin-alumni-import-template'),
    path('admin/alumni/import/', AlumniImportView.as_view(), name='admin-alumni-import'),
    path('admin/alumni/<str:alumni_id>/', AdminAlumniDetailView.as_view(), name='admin-alumni-detail'),
    path('admin/alumni/<str:alumni_id>/suspend/', AdminSuspendAlumniView.as_view(), name='admin-suspend-alumni'),
    path('admin/alumni/<str:alumni_id>/restore/', AdminRestoreAlumniView.as_view(), name='admin-restore-alumni'),
    
    path('admin/jobs/pending/', AdminPendingJobsView.as_view(), name='admin-pending-jobs'),
    path('admin/jobs/<int:job_id>/approve/', AdminApproveJobView.as_view(), name='admin-approve-job'),
    path('admin/jobs/<int:job_id>/reject/', AdminRejectJobView.as_view(), name='admin-reject-job'),
    
    path('admin/dashboard-stats/', AlumniDashboardStatsView.as_view(), name='admin-dashboard-stats'),
]
