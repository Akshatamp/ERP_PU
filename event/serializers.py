import json
import os

from rest_framework import serializers

from accounts.models import Role
from academic.models import Department, Section
from institution.models import Institution
from utils.audience import institution_for_user

from .models import Event, EventImage


class EventImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventImage
        fields = ['id', 'image']


class EventSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True, allow_null=True)
    published_by_name = serializers.CharField(source='published_by.full_name', read_only=True, allow_null=True)
    target_role_names = serializers.SerializerMethodField()
    target_department_names = serializers.SerializerMethodField()
    target_section_names = serializers.SerializerMethodField()
    images = EventImageSerializer(many=True, read_only=True)
    images_upload = serializers.ListField(child=serializers.ImageField(), required=False, write_only=True)
    remove_images = serializers.ListField(child=serializers.IntegerField(), required=False, write_only=True)
    institution_id = serializers.IntegerField(required=False)

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'description', 'start_at', 'end_at', 'venue',
            'images', 'images_upload', 'remove_images',
            'status', 'is_global', 'target_roles', 'target_departments',
            'target_sections', 'created_by', 'created_by_name', 'published_by',
            'published_by_name', 'published_at', 'published_notification', 'institution_id',
            'target_role_names', 'target_department_names', 'target_section_names',
            'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'status', 'created_by', 'published_by', 'published_at',
            'published_notification', 'is_active', 'created_at', 'updated_at',
        ]
        extra_kwargs = {
            'target_roles': {'required': False},
            'target_departments': {'required': False},
            'target_sections': {'required': False},
        }

    def to_internal_value(self, data):
        if hasattr(data, 'getlist'):
            parsed_data = {}
            for key in data.keys():
                values = data.getlist(key)
                if key == 'images_upload':
                    parsed_data[key] = values
                else:
                    parsed_data[key] = values[0] if len(values) == 1 else values
            data = parsed_data
        elif isinstance(data, dict):
            data = data.copy()
        else:
            data = data

        for field in ['target_roles', 'target_departments', 'target_sections']:
            value = data.get(field)
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except (json.JSONDecodeError, TypeError, ValueError):
                    value = []
            if value is None:
                value = []
            elif not isinstance(value, list):
                value = [value]
            data[field] = value
        for field in ['images_upload', 'remove_images']:
            value = data.get(field)
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except (json.JSONDecodeError, TypeError, ValueError):
                    value = []
            if value is None:
                value = []
            elif not isinstance(value, list):
                value = [value]
            data[field] = value
        if data.get('end_at') == '':
            data['end_at'] = None
        return super().to_internal_value(data)

    def validate_institution_id(self, value):
        if self.instance and value != self.instance.institution_id:
            raise serializers.ValidationError('An event cannot be moved to another institution.')
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return value
        role_name = user.role.name if user.role else None
        if role_name == 'platform_admin':
            return value
        user_institution = institution_for_user(user)
        if not user_institution and role_name == 'super_admin':
            return value
        if not user_institution or user_institution.pk != value:
            raise serializers.ValidationError('Select an institution from your current institution.')
        return value

    def validate_images_upload(self, value):
        if not value:
            return value
        max_size = EventImage.MAX_SIZE_BYTES
        allowed = EventImage.ALLOWED_EXTENSIONS
        for image in value:
            if image.size > max_size:
                raise serializers.ValidationError('Each image must be 10 MB or smaller.')
            extension = os.path.splitext(image.name)[1].lower()
            if extension not in allowed:
                raise serializers.ValidationError('Only JPG, PNG, GIF and WEBP images are supported.')
        return value

    def validate(self, attrs):
        start_at = attrs.get('start_at', getattr(self.instance, 'start_at', None))
        end_at = attrs.get('end_at', getattr(self.instance, 'end_at', None))
        if start_at and end_at and end_at < start_at:
            raise serializers.ValidationError({'end_at': 'End time must be on or after the start time.'})

        uploads = attrs.get('images_upload') or []
        removals = attrs.get('remove_images') or []
        if uploads or removals:
            existing_ids = set()
            if self.instance:
                existing_ids = set(self.instance.images.values_list('id', flat=True))
            keep_count = len(existing_ids - set(removals))
            if keep_count + len(uploads) > EventImage.MAX_IMAGES_PER_EVENT:
                raise serializers.ValidationError({
                    'images_upload': f'An event can hold up to {EventImage.MAX_IMAGES_PER_EVENT} images.',
                })
            unknown = set(removals) - existing_ids
            if unknown:
                raise serializers.ValidationError({'remove_images': 'Some images do not belong to this event.'})

        institution_id = attrs.get('institution_id')
        if institution_id is None and self.instance:
            institution_id = self.instance.institution_id
        if institution_id:
            for field in ['target_departments', 'target_sections']:
                for item in attrs.get(field, []):
                    if item.institution_id != institution_id:
                        raise serializers.ValidationError({field: 'Audience records must belong to the same institution.'})
        return attrs

    def get_target_role_names(self, obj):
        return [role.name for role in obj.target_roles.all()]

    def get_target_department_names(self, obj):
        return [department.name for department in obj.target_departments.all()]

    def get_target_section_names(self, obj):
        return [section.name for section in obj.target_sections.all()]

    def _apply_images(self, event, validated_data):
        uploads = validated_data.pop('images_upload', None)
        removals = validated_data.pop('remove_images', None)
        if removals:
            event.images.filter(pk__in=removals).delete()
        if not uploads:
            return
        start_position = event.images.count()
        event.images.bulk_create([
            EventImage(event=event, image=image, position=start_position + offset)
            for offset, image in enumerate(uploads)
        ])

    def create(self, validated_data):
        institution_id = validated_data.pop('institution_id', None)
        uploads = validated_data.pop('images_upload', None)
        validated_data.pop('remove_images', None)
        institution = self.context.get('institution')
        if institution_id:
            institution = Institution.objects.filter(pk=institution_id).first()
        if institution is None:
            raise serializers.ValidationError({'institution_id': 'An institution is required.'})
        validated_data['institution'] = institution
        if validated_data.get('is_global'):
            for field in ['target_roles', 'target_departments', 'target_sections']:
                validated_data.pop(field, None)
        event = super().create(validated_data)
        self._apply_images(event, {'images_upload': uploads})
        return event

    def update(self, instance, validated_data):
        institution_id = validated_data.pop('institution_id', None)
        if institution_id:
            institution = Institution.objects.filter(pk=institution_id).first()
            if not institution:
                raise serializers.ValidationError({'institution_id': 'Select a valid institution.'})
            instance.institution = institution
        is_global = validated_data.get('is_global', instance.is_global)
        if is_global:
            validated_data['target_roles'] = []
            validated_data['target_departments'] = []
            validated_data['target_sections'] = []
        event = super().update(instance, validated_data)
        self._apply_images(event, validated_data)
        return event


class EventListSerializer(EventSerializer):
    class Meta(EventSerializer.Meta):
        fields = [
            'id', 'title', 'description', 'start_at', 'end_at', 'venue',
            'images', 'images_upload', 'remove_images',
            'status', 'is_global', 'target_roles', 'target_departments', 'target_sections',
            'created_by', 'created_by_name', 'published_by', 'published_by_name',
            'published_at', 'published_notification', 'institution_id',
            'target_role_names', 'target_department_names', 'target_section_names',
            'is_active', 'created_at', 'updated_at',
        ]
