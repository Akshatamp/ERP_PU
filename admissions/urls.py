from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .imports import AdmissionApplicationImportView

# Template view routes - serve HTML pages
template_urlpatterns = [
    path('', views.admissions_dashboard, name='admissions_dashboard'),
    path('statistics/', views.admissions_statistics, name='admissions_statistics'),
    path('application-qr/', views.application_form_qr, name='application_form_qr'),
]

# API router for ViewSets
router = DefaultRouter()
router.register(r'cycles', views.AdmissionCycleViewSet, basename='admissioncycle')
router.register(r'applications', views.AdmissionApplicationViewSet, basename='admissionapplication')
router.register(r'documents', views.AdmissionDocumentViewSet, basename='admissiondocument')
router.register(r'merit-list', views.MeritListViewSet, basename='meritlist')

# API URL patterns
api_urlpatterns = [
    # Public API endpoint (no authentication required)
    path('public/apply/', views.public_application_submit, name='public_application_submit'),
    path('public/lookup/<str:short_name>/', views.public_admission_lookup, name='public_admission_lookup'),
    path('qr/', views.application_form_qr_list, name='application_form_qr_list'),
    path('qr/<str:short_name>/download/', views.application_form_qr_download, name='application_form_qr_download'),
    path('qr/<str:short_name>/', views.application_form_qr_detail, name='application_form_qr_detail'),
    # Duplicate check endpoints (no authentication required for public form)
    path('check-email/', views.check_email_exists, name='check_email_exists'),
    path('check-phone/', views.check_phone_exists, name='check_phone_exists'),
    path('check-duplicate/', views.check_duplicate_application, name='check_duplicate_application'),
    # Excel bulk import
    path('applications/import/template/', AdmissionApplicationImportView.as_view(), name='admission-application-import-template'),
    path('applications/import/', AdmissionApplicationImportView.as_view(), name='admission-application-import'),
]

# Include router URLs
api_urlpatterns += router.urls

# Expose both template and API patterns
urlpatterns = template_urlpatterns + api_urlpatterns
