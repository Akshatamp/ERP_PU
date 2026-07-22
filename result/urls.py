from django.urls import path
from .views import (
    ResultProcessView, ResultListAPIView, ResultVerifyView, ResultApproveView,
    GradeCardGenerateView, GradeCardPublishView, GradeCardListAPIView, GradeCardDetailView,
    StudentPerformanceView, StudentPromotionProcessView, StudentPromotionListAPIView,
    StudentPromotionApproveView, StudentResultsView, StudentGradeCardDetailView
)

urlpatterns = [
    path('results/process/', ResultProcessView.as_view(), name='result-process'),
    path('results/', ResultListAPIView.as_view(), name='result-list'),
    path('results/verify/', ResultVerifyView.as_view(), name='result-verify'),
    path('results/approve/', ResultApproveView.as_view(), name='result-approve'),
    path('grade-cards/generate/', GradeCardGenerateView.as_view(), name='grade-card-generate'),
    path('grade-cards/publish/', GradeCardPublishView.as_view(), name='grade-card-publish'),
    path('grade-cards/', GradeCardListAPIView.as_view(), name='grade-card-list'),
    path('grade-cards/<int:pk>/', GradeCardDetailView.as_view(), name='grade-card-detail'),
    path('grade-cards/student-performance/', StudentPerformanceView.as_view(), name='student-performance'),
    path('grade-cards/student-results/', StudentResultsView.as_view(), name='student-results'),
    path('grade-cards/student-grade-card/', StudentGradeCardDetailView.as_view(), name='student-grade-card'),
    path('promotions/process/', StudentPromotionProcessView.as_view(), name='promotion-process'),
    path('promotions/', StudentPromotionListAPIView.as_view(), name='promotion-list'),
    path('promotions/approve/', StudentPromotionApproveView.as_view(), name='promotion-approve'),
]
