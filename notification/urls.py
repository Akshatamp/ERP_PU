from django.urls import path
from .views import (
    NotificationListCreateView, NotificationDetailView,
    NotificationMarkReadView, NotificationMarkAllReadView,
    NotificationUnreadCountView, NotificationSendView,
    NotificationWhatsAppSendView, WhatsAppMessageListView
)
from .whatsapp_views import WebhookVerifyView, WebhookMessageView

urlpatterns = [
    path('', NotificationListCreateView.as_view(), name='notification-list-create'),
    path('<int:pk>/', NotificationDetailView.as_view(), name='notification-detail'),
    path('<int:pk>/mark-read/', NotificationMarkReadView.as_view(), name='notification-mark-read'),
    path('mark-all-read/', NotificationMarkAllReadView.as_view(), name='notification-mark-all-read'),
    path('unread-count/', NotificationUnreadCountView.as_view(), name='notification-unread-count'),
    path('<int:pk>/send/', NotificationSendView.as_view(), name='notification-send'),
    path('<int:pk>/send-whatsapp/', NotificationWhatsAppSendView.as_view(), name='notification-send-whatsapp'),
    path('whatsapp-messages/', WhatsAppMessageListView.as_view(), name='whatsapp-message-list'),
    # Meta WhatsApp webhooks (no authentication - Meta calls these directly)
    path('webhook/whatsapp/', WebhookVerifyView.as_view(), name='whatsapp-webhook'),
    path('webhook/whatsapp/message/', WebhookMessageView.as_view(), name='whatsapp-webhook-message'),
]
