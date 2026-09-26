from django.urls import path

from .views import EventAudienceOptionsView, EventDetailView, EventListCreateView, EventPublishView

urlpatterns = [
    path('', EventListCreateView.as_view(), name='event-list-create'),
    path('audience-options/', EventAudienceOptionsView.as_view(), name='event-audience-options'),
    path('<int:pk>/', EventDetailView.as_view(), name='event-detail'),
    path('<int:pk>/publish/', EventPublishView.as_view(), name='event-publish'),
]
