from django.urls import path
from .views import InstitutionListCreateView, InstitutionDetailView, ResetAdminPasswordView, PublicInstitutionListView

urlpatterns = [
    path('public/', PublicInstitutionListView.as_view(), name='institution-public-list'),
    path('', InstitutionListCreateView.as_view(), name='institution-list-create'),
    path('<int:pk>/', InstitutionDetailView.as_view(), name='institution-detail'),
    path('<int:pk>/reset-admin-password/', ResetAdminPasswordView.as_view(), name='reset-admin-password'),
]
