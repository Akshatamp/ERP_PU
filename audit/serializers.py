from rest_framework import serializers
from .models import AuditLog
from accounts.serializers import UserListSerializer


class AuditLogSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    
    class Meta:
        model = AuditLog
        fields = [
            'id', 'user', 'user_email', 'user_name', 'action', 'module',
            'description', 'ip_address', 'old_value', 'new_value', 'timestamp'
        ]
        read_only_fields = ['id', 'timestamp']
