from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from .models import Enquiry
from admissions.models import AdmissionApplication
from academic.models import Program


class EnquiryListSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Enquiry
        fields = [
            'id', 'enquiry_no', 'date', 'student_name', 'parent_name',
            'contact_no_1', 'contact_no_2', 'email_id', 'school_name',
            'percentage', 'puc_course', 'status', 'status_display', 'remarks', 'created_at', 'updated_at'
        ]
        read_only_fields = ['enquiry_no', 'date', 'created_at', 'updated_at']


class EnquiryDetailSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Enquiry
        fields = [
            'id', 'enquiry_no', 'date', 'student_name', 'parent_name',
            'contact_no_1', 'contact_no_2', 'email_id', 'school_name',
            'percentage', 'puc_course', 'status', 'status_display', 'remarks', 'created_at', 'updated_at'
        ]
        read_only_fields = ['enquiry_no', 'date', 'created_at', 'updated_at']


class EnquiryCreateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Enquiry
        fields = [
            'student_name', 'parent_name', 'contact_no_1', 'contact_no_2',
            'email_id', 'school_name', 'percentage', 'puc_course', 'status', 'remarks'
        ]
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'student_name': 'Ananya Rao',
                'parent_name': 'Suresh Rao',
                'contact_no_1': '9876543210',
                'contact_no_2': '9123456780',
                'email_id': 'ananya.rao@example.com',
                'school_name': 'St. Marys High School',
                'percentage': '92.50',
                'puc_course': 'science',
                'status': 'pending',
                'remarks': 'Interested in PCMC combination',
            }
        }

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
    class Meta(metaclass=LiveExampleMeta):
        model = Enquiry
        fields = [
            'student_name', 'parent_name', 'contact_no_1', 'contact_no_2',
            'email_id', 'school_name', 'percentage', 'puc_course', 'status', 'remarks'
        ]
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'student_name': 'Ananya Rao',
                'parent_name': 'Suresh Rao',
                'contact_no_1': '9876543210',
                'contact_no_2': '9123456780',
                'email_id': 'ananya.rao@example.com',
                'school_name': 'St. Marys High School',
                'percentage': '92.50',
                'puc_course': 'science',
                'status': 'accepted',
                'remarks': 'Documents verified, seat allotted',
            }
        }

    def validate_percentage(self, value):
        if value < 0 or value > 100:
            raise serializers.ValidationError("Percentage must be between 0 and 100.")
        return value


class ConvertEnquiryToApplicationSerializer(serializers.Serializer):
    """Serializer for converting an enquiry to an admission application"""
    admission_cycle = serializers.IntegerField()
    program_preference_1 = serializers.IntegerField()
    program_preference_2 = serializers.IntegerField(required=False, allow_null=True)
    date_of_birth = serializers.DateField()
    gender = serializers.ChoiceField(choices=AdmissionApplication.GENDER_CHOICES)
    category = serializers.CharField(max_length=50, required=True)
    previous_board = serializers.ChoiceField(choices=AdmissionApplication.BOARD_CHOICES, required=False, allow_blank=True)
    previous_qualification = serializers.CharField(required=False, allow_blank=True)

    def validate_admission_cycle(self, value):
        from admissions.models import AdmissionCycle
        if not AdmissionCycle.objects.filter(id=value).exists():
            raise serializers.ValidationError("Admission cycle not found.")
        return value

    def validate_program_preference_1(self, value):
        if not Program.objects.filter(id=value).exists():
            raise serializers.ValidationError("Program not found.")
        return value

    def validate_program_preference_2(self, value):
        if value and not Program.objects.filter(id=value).exists():
            raise serializers.ValidationError("Program not found.")
        return value
