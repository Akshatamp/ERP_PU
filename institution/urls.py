from django.urls import path
from .views import InstitutionListCreateView, InstitutionDetailView, ResetAdminPasswordView

urlpatterns = [
    path('', InstitutionListCreateView.as_view(), name='institution-list-create'),
    path('<int:pk>/', InstitutionDetailView.as_view(), name='institution-detail'),
    path('<int:pk>/reset-admin-password/', ResetAdminPasswordView.as_view(), name='reset-admin-password'),
]
