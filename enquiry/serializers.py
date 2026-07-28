from rest_framework import serializers
from .models import Enquiry


class EnquiryListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enquiry
        fields = [
            'id', 'enquiry_no', 'date', 'student_name', 'parent_name',
            'contact_no_1', 'contact_no_2', 'email_id', 'school_name',
            'percentage', 'puc_course', 'remarks', 'created_at', 'updated_at'
        ]
        read_only_fields = ['enquiry_no', 'date', 'created_at', 'updated_at']


class EnquiryDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enquiry
        fields = [
            'id', 'enquiry_no', 'date', 'student_name', 'parent_name',
            'contact_no_1', 'contact_no_2', 'email_id', 'school_name',
            'percentage', 'puc_course', 'remarks', 'created_at', 'updated_at'
        ]
        read_only_fields = ['enquiry_no', 'date', 'created_at', 'updated_at']


class EnquiryCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enquiry
        fields = [
            'student_name', 'parent_name', 'contact_no_1', 'contact_no_2',
            'email_id', 'school_name', 'percentage', 'puc_course', 'remarks'
        ]

    def validate_email_id(self, value):
        if value:
            # Check if email already exists in enquiries
            if Enquiry.objects.filter(email_id__iexact=value).exists():
                raise serializers.ValidationError("An enquiry with this email already exists.")
        return value

    def validate_percentage(self, value):
        if value < 0 or value > 100:
            raise serializers.ValidationError("Percentage must be between 0 and 100.")
        return value


class EnquiryUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enquiry
        fields = [
            'student_name', 'parent_name', 'contact_no_1', 'contact_no_2',
            'email_id', 'school_name', 'percentage', 'puc_course', 'remarks'
        ]

    def validate_percentage(self, value):
        if value < 0 or value > 100:
            raise serializers.ValidationError("Percentage must be between 0 and 100.")
        return value
