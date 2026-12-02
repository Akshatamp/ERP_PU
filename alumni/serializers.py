from rest_framework import serializers
from institution.models import Institution
from .models import (
    AlumniProfile, AlumniRegistrationRequest, AlumniEventRegistration,
    AlumniJob, AlumniMentor, MentorshipRequest, AlumniAnnouncement
)
from accounts.models import CustomUser
from student.models import Student
from django.utils import timezone


class AlumniProfileSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    student = serializers.SerializerMethodField()
    
    class Meta:
        model = AlumniProfile
        fields = '__all__'
        read_only_fields = ['id', 'alumni_id', 'user', 'student', 'approved_by', 'approved_at',
                           'rejected_by', 'rejected_at', 'created_at', 'updated_at']
        # DOB is used to verify password resets and must never appear in the
        # public directory response.
        extra_kwargs = {'date_of_birth': {'write_only': True}}

    def get_user(self, obj):
        return {
            'id': obj.user.id,
            'first_name': obj.user.first_name,
            'last_name': obj.user.last_name,
            'email': obj.user.email,
            'username': obj.user.username,
        }
    
    def get_student(self, obj):
        if not obj.student_id:
            return None
        return {
            'id': obj.student.id,
            'student_id': obj.student.student_id,
            'department': obj.student.department.name,
            'program': obj.student.program.name,
        }


class AlumniProfileCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlumniProfile
        fields = ['current_company', 'designation', 'industry', 'current_city', 'current_state',
                 'current_country', 'linkedin_url', 'github_url', 'portfolio_url', 'bio', 'is_profile_public']
        read_only_fields = ['id', 'alumni_id', 'user', 'student', 'status', 'approved_by', 'approved_at',
                           'rejected_by', 'rejected_at', 'created_at', 'updated_at']


class AlumniProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlumniProfile
        fields = ['current_company', 'designation', 'industry', 'current_city', 'current_state',
                 'current_country', 'linkedin_url', 'github_url', 'portfolio_url', 'bio', 'is_profile_public', 'profile_photo']


class AlumniRegistrationRequestSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    student_id = serializers.SerializerMethodField()
    department = serializers.SerializerMethodField()
    program = serializers.SerializerMethodField()

    class Meta:
        model = AlumniRegistrationRequest
        fields = '__all__'
        read_only_fields = ['id', 'student', 'submitted_at', 'reviewed_by', 'reviewed_at']
    
    def get_student_id(self, obj):
        if obj.student_id:
            return obj.student.student_id
        return obj.submitted_student_id
    
    def get_student_name(self, obj):
        if obj.student_id:
            return obj.student.user.get_full_name()
        return f'{obj.first_name} {obj.last_name}'.strip()
    
    def get_department(self, obj):
        if obj.student_id:
            return obj.student.department.name
        return obj.submitted_department or None

    def get_program(self, obj):
        if obj.student_id:
            return obj.student.program.name
        return obj.submitted_program or None


class AlumniRegistrationRequestCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlumniRegistrationRequest
        fields = ['student', 'email', 'phone', 'current_company', 'designation', 'current_city',
                 'linkedin_url', 'github_url', 'portfolio_url']
        read_only_fields = ['id', 'status', 'submitted_at', 'reviewed_by', 'reviewed_at']


class AlumniApplicantRegistrationSerializer(serializers.Serializer):
    institution = serializers.PrimaryKeyRelatedField(
        queryset=Institution.objects.filter(is_active=True),
        error_messages={
            'required': 'Please select your institution.',
            'null': 'Please select your institution.',
            'does_not_exist': 'Selected institution is not available. Choose a listed institution.',
        },
    )
    first_name = serializers.CharField(max_length=150, trim_whitespace=True)
    last_name = serializers.CharField(max_length=150, trim_whitespace=True)
    submitted_student_id = serializers.CharField(
        max_length=50,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    department = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    program = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        trim_whitespace=True,
    )
    applicant_photo = serializers.ImageField(required=False, allow_null=True)
    email = serializers.EmailField()
    date_of_birth = serializers.DateField(write_only=True    )
    phone = serializers.RegexField(
        regex=r'^\d{10}$',
        max_length=10,
        required=False,
        allow_blank=True,
        error_messages={
            'invalid': (
                'Enter exactly 10 digits. Do not include +91 or other characters.'
            ),
        },
    )
    current_company = serializers.CharField(max_length=200, required=False, allow_blank=True)
    designation = serializers.CharField(max_length=200, required=False, allow_blank=True)
    current_city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    linkedin_url = serializers.URLField(required=False, allow_blank=True)
    github_url = serializers.URLField(required=False, allow_blank=True)
    portfolio_url = serializers.URLField(required=False, allow_blank=True)

    def validate_date_of_birth(self, value):
        """Guard against browser date pickers that produce impossible years
        (e.g. a two-digit year entry becomes 0004) or future dates."""
        today = timezone.localdate()
        if value > today:
            raise serializers.ValidationError('Date of birth cannot be in the future.')
        if value.year < 1900:
            raise serializers.ValidationError('Enter the full four-digit year of birth.')
        if value.year > today.year - 10:
            raise serializers.ValidationError('Date of birth looks too recent for an alumnus.')
        return value


class AlumniEventRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlumniEventRegistration
        fields = '__all__'
        read_only_fields = ['id', 'registered_at']


class AlumniJobSerializer(serializers.ModelSerializer):
    posted_by_name = serializers.CharField(source='posted_by.user.get_full_name', read_only=True)
    posted_by_company = serializers.CharField(source='posted_by.current_company', read_only=True)

    class Meta:
        model = AlumniJob
        fields = '__all__'
        read_only_fields = [
            'id', 'posted_by', 'approved_by', 'approved_at', 'created_at', 'status',
        ]


class AlumniJobCreateSerializer(serializers.ModelSerializer):
    posted_by_name = serializers.CharField(
        source='posted_by.user.get_full_name',
        read_only=True,
    )

    class Meta:
        model = AlumniJob
        fields = [
            'id', 'title', 'company', 'location', 'employment_type', 'experience',
            'description', 'skills', 'application_url', 'application_deadline',
            'status', 'created_at', 'posted_by_name',
        ]
        read_only_fields = ['id', 'status', 'approved_by', 'approved_at', 'created_at']


class AlumniMentorSerializer(serializers.ModelSerializer):
    alumni_name = serializers.CharField(source='alumni.user.get_full_name', read_only=True)
    alumni_company = serializers.CharField(source='alumni.current_company', read_only=True)

    class Meta:
        model = AlumniMentor
        fields = '__all__'
        read_only_fields = ['id', 'alumni', 'created_at']


class AlumniMentorCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlumniMentor
        fields = ['company', 'designation', 'experience', 'skills', 'mentorship_areas', 'availability', 'mode']
        read_only_fields = ['id', 'alumni', 'is_active', 'created_at']


class MentorshipRequestSerializer(serializers.ModelSerializer):
    mentor_name = serializers.CharField(source='mentor.alumni.user.get_full_name', read_only=True)
    mentor_company = serializers.CharField(source='mentor.company', read_only=True)

    class Meta:
        model = MentorshipRequest
        fields = '__all__'
        read_only_fields = ['id', 'mentor', 'created_at', 'updated_at']


class MentorshipRequestCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MentorshipRequest
        fields = ['requester_name', 'requester_email', 'requester_type', 'message']
        read_only_fields = ['id', 'mentor', 'status', 'created_at', 'updated_at']


class AlumniAnnouncementSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)

    class Meta:
        model = AlumniAnnouncement
        fields = '__all__'
        read_only_fields = ['id', 'created_by', 'created_at', 'institution']

    def validate(self, attrs):
        attrs = super().validate(attrs)
        audience = attrs.get(
            'target_audience',
            getattr(self.instance, 'target_audience', None),
        )
        target_value = attrs.get(
            'target_value',
            getattr(self.instance, 'target_value', ''),
        ).strip()
        allowed_audiences = {
            'all',
            'specific_batch',
            'specific_course',
            'specific_department',
        }

        if audience not in allowed_audiences:
            raise serializers.ValidationError({
                'target_audience': 'Choose a valid announcement audience.'
            })
        if audience == 'all' and target_value:
            raise serializers.ValidationError({
                'target_value': 'An all-audience announcement cannot have a target value.'
            })
        if audience != 'all' and not target_value:
            raise serializers.ValidationError({
                'target_value': 'Enter a value for the selected audience.'
            })

        attrs['target_value'] = target_value
        return attrs
