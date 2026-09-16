from django.contrib import admin
from .models import Notification, NotificationRead, WhatsAppMessage, EmailMessage


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'notification_type', 'priority', 'is_global', 'sent_at', 'created_at')
    list_filter = ('notification_type', 'priority', 'is_global')
    search_fields = ('title', 'message')
    readonly_fields = ('created_at',)


@admin.register(NotificationRead)
class NotificationReadAdmin(admin.ModelAdmin):
    list_display = ('notification', 'user', 'read_at')
    search_fields = ('user__username', 'notification__title')


@admin.register(WhatsAppMessage)
class WhatsAppMessageAdmin(admin.ModelAdmin):
    list_display = ('direction', 'message_type', 'phone', 'recipient', 'status', 'message_id', 'sent_at')
    list_filter = ('direction', 'message_type', 'status')
    search_fields = ('phone', 'recipient__username', 'recipient__full_name', 'message_body')
    readonly_fields = ('sent_at',)


@admin.register(EmailMessage)
class EmailMessageAdmin(admin.ModelAdmin):
    list_display = ('email', 'recipient', 'subject', 'status', 'sent_at')
    list_filter = ('status',)
    search_fields = ('email', 'recipient__username', 'recipient__full_name', 'subject', 'message_body')
    readonly_fields = ('sent_at',)