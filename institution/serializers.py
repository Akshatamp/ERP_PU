from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from .models import Institution


class PublicInstitutionSerializer(serializers.ModelSerializer):
    """Minimal, safe-to-publish institution data for public flows
    (e.g. the alumni registration portal's institution picker)."""

    class Meta:
        model = Institution
        fields = ['id', 'name', 'short_name', 'logo']


class InstitutionSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Institution
        fields = ['id', 'name', 'short_name', 'email', 'address', 'logo', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
        extra_kwargs = {
            'email': {'required': True, 'allow_blank': False},
        }
        swagger_schema_fields = {
            'example': {
                'name': 'Poorna Prajna College',
                'short_name': 'PPC',
                'email': 'info@ppc.edu',
                'address': 'Udupi, Karnataka',
                'is_active': True,
            }
        }
