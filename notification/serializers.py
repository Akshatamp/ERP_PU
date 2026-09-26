from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from .models import Notification, NotificationRead, WhatsAppMessage

class NotificationListSerializer(serializers.ModelSerializer):
    sent_by_name = serializers.CharField(source='sent_by.full_name', read_only=True)
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ['id', 'title', 'message', 'attachment', 'attachment_error', 'notification_type', 'priority', 'sent_by_name', 'sent_at', 'created_at', 'is_read']

    def get_is_read(self, obj):
        user = self.context['request'].user
        return NotificationRead.objects.filter(notification=obj, user=user).exists()

class NotificationDetailSerializer(serializers.ModelSerializer):
    sent_by_name = serializers.CharField(source='sent_by.full_name', read_only=True)
    is_read = serializers.SerializerMethodField()

    class Meta(metaclass=LiveExampleMeta):
        model = Notification
        fields = '__all__'
        read_only_fields = [
            'institution', 'sent_by', 'is_active', 'attachment_error',
            'push_sent_at', 'whatsapp_sent_at', 'email_sent_at', 'sent_at', 'created_at',
        ]
        swagger_schema_fields = {
            'example': {
                'title': 'Mid-semester examination schedule',
                'message': 'The mid-semester examination schedule has been published on the notice board.',
                'notification_type': 'exam',
                'priority': 'high',
                'target_roles': ['faculty', 'student'],
                'target_departments': [],
                'target_sections': [],
                'target_users': [],
                'is_global': False,
                'attachment': None,
                'scheduled_at': None,
                'expires_at': None,
            }
        }

    def get_is_read(self, obj):
        user = self.context['request'].user
        return NotificationRead.objects.filter(notification=obj, user=user).exists()

class NotificationCreateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Notification
        exclude = ['sent_at']
        read_only_fields = [
            'institution', 'sent_by', 'is_active', 'attachment_error', 'push_sent_at',
            'whatsapp_sent_at', 'email_sent_at', 'created_at',
        ]
        swagger_schema_fields = {
            'example': {
                'title': 'Mid-semester examination schedule',
                'message': 'The mid-semester examination schedule has been published on the notice board.',
                'notification_type': 'exam',
                'priority': 'high',
                'target_roles': ['faculty', 'student'],
                'target_departments': [],
                'target_sections': [],
                'target_users': [],
                'is_global': False,
                'attachment': None,
                'scheduled_at': None,
                'expires_at': None,
            }
        }

    def to_internal_value(self, data):
        # Handle JSON strings from FormData
        if hasattr(data, 'getlist'):
            # For FormData, convert QueryDict to dict and parse JSON strings
            data = dict(data.items())
            for field in ['target_roles', 'target_users', 'target_departments', 'target_sections']:
                if field in data and isinstance(data[field], str):
                    try:
                        import json
                        data[field] = json.loads(data[field])
                    except (json.JSONDecodeError, ValueError):
                        data[field] = []
        return super().to_internal_value(data)

class NotificationMarkReadSerializer(serializers.Serializer):
    notification_id = serializers.IntegerField()

class NotificationBulkMarkReadSerializer(serializers.Serializer):
    notification_ids = serializers.ListField(child=serializers.IntegerField())

class WhatsAppMessageSerializer(serializers.ModelSerializer):
    recipient_name = serializers.CharField(source='recipient.full_name', read_only=True)
    notification_title = serializers.CharField(source='notification.title', read_only=True)

    class Meta:
        model = WhatsAppMessage
        fields = [
            'id', 'notification', 'notification_title', 'recipient', 'recipient_name',
            'phone', 'direction', 'message_type', 'message_body', 'status',
            'message_id', 'error_detail', 'inbound_metadata', 'sent_at'
        ]
