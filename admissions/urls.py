from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Template view routes - serve HTML pages
template_urlpatterns = [
    path('', views.admissions_dashboard, name='admissions_dashboard'),
    path('statistics/', views.admissions_statistics, name='admissions_statistics'),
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
]

# Include router URLs
api_urlpatterns += router.urls

# Expose both template and API patterns
urlpatterns = template_urlpatterns + api_urlpatterns
