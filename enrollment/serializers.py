from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from django.db import transaction
from django.utils import timezone
from .models import EnrollmentSession, CourseEnrollment, ElectiveSelection, EnrollmentFeePayment, EnrollmentDocument
from student.models import Student, StudentSubjectRegistration
from academic.models import AcademicYear, Program, CourseYear, CourseSubject
from accounts.models import CustomUser


class EnrollmentSessionListSerializer(serializers.ModelSerializer):
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)
    program_name = serializers.CharField(source='program.name', read_only=True)
    program_short_name = serializers.CharField(source='program.short_name', read_only=True)
    year_name = serializers.CharField(source='course_year.name', read_only=True)
    year_number = serializers.IntegerField(source='course_year.year_number', read_only=True)
    enrolled_count = serializers.ReadOnlyField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = EnrollmentSession
        fields = [
            'id', 'academic_year', 'academic_year_name', 'program', 'program_name',
            'program_short_name', 'course_year', 'year_name', 'year_number',
            'start_date', 'end_date', 'status', 'status_display', 'enrolled_count',
            'created_at'
        ]


class EnrollmentSessionDetailSerializer(serializers.ModelSerializer):
    academic_year_details = serializers.SerializerMethodField()
    program_details = serializers.SerializerMethodField()
    course_year_details = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)
    enrolled_count = serializers.ReadOnlyField()

    class Meta:
        model = EnrollmentSession
        fields = '__all__'

    def get_academic_year_details(self, obj):
        return {
            'id': obj.academic_year.id,
            'year': obj.academic_year.year,
            'status': obj.academic_year.status
        }

    def get_program_details(self, obj):
        return {
            'id': obj.program.id,
            'name': obj.program.name,
            'short_name': obj.program.short_name,
            'code': obj.program.code
        }

    def get_course_year_details(self, obj):
        return {
            'id': obj.course_year.id,
            'name': obj.course_year.name,
            'year_number': obj.course_year.year_number
        }


class EnrollmentSessionCreateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = EnrollmentSession
        fields = [
            'academic_year', 'program', 'course_year', 'start_date', 'end_date', 'status'
        ]
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'academic_year': 1,
                'program': 1,
                'course_year': 1,
                'start_date': '2026-06-01',
                'end_date': '2026-06-30',
                'status': 'active',
            }
        }

    def validate(self, data):
        if data['start_date'] > data['end_date']:
            raise serializers.ValidationError("Start date cannot be after end date.")

        course_year = data.get('course_year')
        academic_year = data.get('academic_year')
        if course_year and academic_year:
            if course_year.academic_year_id != academic_year.id:
                raise serializers.ValidationError({
                    "academic_year": f"Academic Year ({academic_year.year}) does not match the Course Year '{course_year}' ({course_year.academic_year})."
                })
            program = data.get('program')
            if program and course_year.program_id != program.id:
                raise serializers.ValidationError({
                    "program": "Program does not match the selected Course Year."
                })
        return data

    def create(self, validated_data):
        user = self.context['request'].user
        if user.is_authenticated:
            validated_data['created_by'] = user
        return super().create(validated_data)


class CourseEnrollmentListSerializer(serializers.ModelSerializer):
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    session_name = serializers.SerializerMethodField()
    program_name = serializers.CharField(source='student.program.short_name', read_only=True)
    year_name = serializers.CharField(source='enrollment_session.course_year.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.full_name', read_only=True)

    class Meta:
        model = CourseEnrollment
        fields = [
            'id', 'student', 'student_id', 'student_name', 'enrollment_session', 'session_name',
            'program_name', 'year_name', 'status', 'status_display', 'enrolled_at',
            'approved_by', 'approved_by_name', 'remarks'
        ]

    def get_session_name(self, obj):
        return f"{obj.enrollment_session.program.short_name} - {obj.enrollment_session.course_year.name}"


class CourseEnrollmentDetailSerializer(serializers.ModelSerializer):
    student_details = serializers.SerializerMethodField()
    enrollment_session_details = EnrollmentSessionDetailSerializer(source='enrollment_session', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.full_name', read_only=True)

    class Meta:
        model = CourseEnrollment
        fields = '__all__'

    def get_student_details(self, obj):
        return {
            'id': obj.student.id,
            'student_id': obj.student.student_id,
            'name': obj.student.user.full_name,
            'program': obj.student.program.short_name,
            'current_year': obj.student.current_year.name if obj.student.current_year else None
        }


class EnrollStudentSerializer(serializers.Serializer):
    session_id = serializers.IntegerField(help_text="Enrollment session ID")
    student_ids = serializers.ListField(child=serializers.IntegerField(), help_text="List of student IDs to enroll")
    remarks = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        swagger_schema_fields = {
            'example': {
                'session_id': 1,
                'student_ids': [1, 2, 3],
                'remarks': 'Year 1 enrollment',
            }
        }

    def validate_session_id(self, value):
        if not EnrollmentSession.objects.filter(id=value).exists():
            raise serializers.ValidationError("Enrollment session not found.")
        session = EnrollmentSession.objects.get(id=value)
        if session.status != 'active':
            raise serializers.ValidationError("Can only enroll students in active sessions.")
        return value

    def validate_student_ids(self, value):
        if not value:
            raise serializers.ValidationError("At least one student ID must be provided.")
        existing_ids = Student.objects.filter(id__in=value, status='admitted').values_list('id', flat=True)
        missing_ids = set(value) - set(existing_ids)
        if missing_ids:
            raise serializers.ValidationError(f"Students not found or already enrolled: {missing_ids}")
        return value


class ElectiveSelectionListSerializer(serializers.ModelSerializer):
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    year_name = serializers.CharField(source='course_year.name', read_only=True)
    elective_subject_name = serializers.CharField(source='chosen_elective_subject.subject.name', read_only=True)
    elective_subject_code = serializers.CharField(source='chosen_elective_subject.subject.code', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.full_name', read_only=True)

    class Meta:
        model = ElectiveSelection
        fields = [
            'id', 'student', 'student_id', 'student_name', 'course_year', 'year_name',
            'chosen_elective_subject', 'elective_subject_name', 'elective_subject_code',
            'is_approved', 'approved_by', 'approved_by_name', 'approved_at', 'created_at', 'remarks'
        ]


class ElectiveSelectionCreateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = ElectiveSelection
        fields = [
            'id', 'student', 'course_year', 'chosen_elective_subject', 'is_approved', 'remarks'
        ]
        read_only_fields = ['institution', 'student', 'is_approved']
        swagger_schema_fields = {
            'example': {
                'course_year': 1,
                'chosen_elective_subject': 5,
                'remarks': 'Preferring Hindi as elective',
            }
        }

    def get_validators(self):
        from rest_framework.validators import UniqueTogetherValidator
        return [v for v in super().get_validators() if not isinstance(v, UniqueTogetherValidator)]

    def validate(self, data):
        request = self.context.get('request')
        user = request.user if request else None
        student = None
        if user is not None and user.is_authenticated:
            if user.role.name == 'student':
                student = getattr(user, 'student_profile', None)
            elif user.role.name in ['super_admin', 'admin_staff', 'hod']:
                student_id = request.data.get('student') if request else None
                if student_id:
                    student = Student.objects.filter(pk=student_id).first()
        if not student:
            raise serializers.ValidationError({"student": "A student must be specified."})
        data['student'] = student

        course_year = data['course_year']
        chosen_subject = data['chosen_elective_subject']

        if chosen_subject.course_year != course_year:
            raise serializers.ValidationError("The chosen elective subject does not belong to the specified year.")
        if not chosen_subject.is_elective:
            raise serializers.ValidationError("The selected subject is not an elective.")

        existing = ElectiveSelection.objects.filter(
            student=student,
            course_year=course_year,
        ).exists()
        if existing:
            raise serializers.ValidationError("Student already has an elective selection for this year.")

        return data


class ElectiveSelectionUpdateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = ElectiveSelection
        fields = ['is_approved', 'approved_by', 'remarks']
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'is_approved': True,
                'remarks': 'Approved by HOD',
            }
        }


class EnrollmentFeePaymentSerializer(serializers.ModelSerializer):
    enrollment_student_id = serializers.CharField(source='enrollment.student.student_id', read_only=True)
    payment_status_display = serializers.CharField(source='get_payment_status_display', read_only=True)

    class Meta:
        model = EnrollmentFeePayment
        fields = [
            'id', 'enrollment', 'enrollment_student_id', 'total_amount', 'paid_amount',
            'payment_status', 'payment_status_display', 'receipt_number', 'payment_date',
            'remarks', 'created_at'
        ]


class EnrollmentDocumentSerializer(serializers.ModelSerializer):
    document_type_display = serializers.CharField(source='get_document_type_display', read_only=True)
    verified_by_name = serializers.CharField(source='verified_by.full_name', read_only=True)

    class Meta:
        model = EnrollmentDocument
        fields = [
            'id', 'enrollment', 'document_type', 'document_type_display', 'file', 'file_name',
            'is_verified', 'verified_by', 'verified_by_name', 'verified_at', 'remarks',
            'uploaded_at'
        ]
        read_only_fields = ['institution', 'is_verified', 'verified_by', 'verified_at']


class EnrollmentDocumentUploadSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = EnrollmentDocument
        fields = ['enrollment', 'document_type', 'file', 'file_name', 'remarks']
        swagger_schema_fields = {
            'example': {
                'enrollment': 1,
                'document_type': 'sslc_marksheet',
                'file_name': 'sslc_marksheet.pdf',
                'remarks': 'Original submitted',
            }
        }

    def validate_file(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("File size cannot exceed 5MB")
        ext = value.name.split('.')[-1].lower()
        if ext not in ['pdf', 'jpg', 'jpeg', 'png']:
            raise serializers.ValidationError("Unsupported file extension. Only pdf, jpg, jpeg, png are allowed.")
        return value


class EnrollmentSessionUpdateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = EnrollmentSession
        fields = ['start_date', 'end_date', 'status']
        swagger_schema_fields = {
            'example': {
                'start_date': '2026-06-01',
                'end_date': '2026-06-30',
                'status': 'active',
            }
        }

    def validate(self, data):
        if 'start_date' in data and 'end_date' in data and data['start_date'] > data['end_date']:
            raise serializers.ValidationError("Start date cannot be after end date.")
        return data
