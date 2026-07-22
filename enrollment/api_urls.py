from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'sessions', views.EnrollmentSessionViewSet, basename='enrollmentsession')
router.register(r'enrollments', views.CourseEnrollmentViewSet, basename='courseenrollment')

api_urlpatterns = [
    path('enroll-student/', views.EnrollStudentsView.as_view(), name='enroll-students'),
]

urlpatterns = api_urlpatterns + router.urls
