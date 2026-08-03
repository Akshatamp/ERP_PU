from rest_framework import serializers
from .models import Notification, NotificationRead

class NotificationListSerializer(serializers.ModelSerializer):
    sent_by_name = serializers.CharField(source='sent_by.full_name', read_only=True)
    is_read = serializers.SerializerMethodField()
    message_short = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ['id', 'title', 'message_short', 'notification_type', 'priority', 'sent_by_name', 'sent_at', 'is_read']

    def get_is_read(self, obj):
        user = self.context['request'].user
        return NotificationRead.objects.filter(notification=obj, user=user).exists()

    def get_message_short(self, obj):
        return obj.message[:100] + ('...' if len(obj.message) > 100 else '')

class NotificationDetailSerializer(serializers.ModelSerializer):
    sent_by_name = serializers.CharField(source='sent_by.full_name', read_only=True)
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = '__all__'

    def get_is_read(self, obj):
        user = self.context['request'].user
        return NotificationRead.objects.filter(notification=obj, user=user).exists()

class NotificationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        exclude = ['sent_at']
        read_only_fields = ['institution', 'sent_by', 'is_active']

    def to_internal_value(self, data):
        # Handle JSON strings from FormData
        if hasattr(data, 'getlist'):
            # For FormData, convert QueryDict to dict and parse JSON strings
            data = dict(data.items())
            for field in ['target_roles', 'target_users', 'target_departments']:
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
