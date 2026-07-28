from django.urls import path
from .views import EnquiryListCreateView, EnquiryDetailView, convert_enquiry_to_application

urlpatterns = [
    path('', EnquiryListCreateView.as_view(), name='enquiry-list-create'),
    path('<int:pk>/', EnquiryDetailView.as_view(), name='enquiry-detail'),
    path('<int:pk>/convert-to-application/', convert_enquiry_to_application, name='enquiry-convert-to-application'),
]
