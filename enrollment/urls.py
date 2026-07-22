from django.urls import path
from . import views

urlpatterns = [
    path('', views.enrollment_dashboard, name='enrollment_dashboard'),
    path('status/', views.enrollment_status, name='enrollment_status'),
]
