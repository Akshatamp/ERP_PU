from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from .models import Attendance, AttendanceRecord, FacultyDailyAttendance
from academic.models import FacultySubjectAllocation, CourseSubject
from timetable.models import TimeSlot

class AttendanceRecordSerializer(serializers.ModelSerializer):
    student_id_str = serializers.CharField(source='student.student_id', read_only=True)
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = ['id', 'student', 'student_id_str', 'student_name', 'status', 'remarks']

class AttendanceListSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source='faculty.full_name', read_only=True, allow_null=True)
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True, allow_null=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True, allow_null=True)
    section_name = serializers.CharField(source='section.name', read_only=True)
    total_present = serializers.IntegerField(read_only=True)
    total_students = serializers.IntegerField(read_only=True)
    records = AttendanceRecordSerializer(many=True, read_only=True)

    class Meta:
        model = Attendance
        fields = [
            'id', 'faculty', 'faculty_name', 'course_subject', 'subject_code', 'subject_name',
            'section', 'section_name', 'date', 'time_slot', 'status', 'academic_year', 'remarks',
            'total_present', 'total_students', 'created_at', 'records'
        ]

class AttendanceDetailSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source='faculty.full_name', read_only=True, allow_null=True)
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True, allow_null=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True, allow_null=True)
    section_name = serializers.CharField(source='section.name', read_only=True)
    total_present = serializers.SerializerMethodField()
    total_students = serializers.SerializerMethodField()
    records = AttendanceRecordSerializer(many=True, read_only=True)

    class Meta:
        model = Attendance
        fields = [
            'id', 'faculty', 'faculty_name', 'course_subject', 'subject_code', 'subject_name',
            'section', 'section_name', 'date', 'time_slot', 'status', 'academic_year', 'remarks',
            'total_present', 'total_students', 'created_at', 'records'
        ]

    def get_total_present(self, obj):
        return obj.records.filter(status='present').count()

    def get_total_students(self, obj):
        return obj.records.count()

class AttendanceCreateSerializer(serializers.ModelSerializer):
    records = AttendanceRecordSerializer(many=True)

    class Meta(metaclass=LiveExampleMeta):
        model = Attendance
        fields = ['id', 'section', 'date', 'course_subject', 'academic_year', 'remarks', 'status', 'records']
        extra_kwargs = {
            'course_subject': {'required': False, 'allow_null': True},
            'time_slot': {'required': False, 'allow_null': True},
            'status': {'required': False, 'default': 'draft'}
        }
        swagger_schema_fields = {
            'example': {
                'section': 1,
                'date': '2026-08-20',
                'academic_year': 1,
                'course_subject': 5,
                'remarks': '',
                'records': [
                    {'student': 1, 'status': 'present', 'remarks': ''},
                    {'student': 2, 'status': 'absent', 'remarks': ''}
                ],
            }
        }

    def validate_date(self, value):
        today = timezone.localdate()
        yesterday = today - timezone.timedelta(days=1)
        if value > today:
            raise serializers.ValidationError("Date cannot be in the future.")
        if value < yesterday:
            raise serializers.ValidationError(
                "Attendance can only be marked for today or the previous day."
            )
        return value

    def validate_status(self, value):
        if value not in ('draft', 'submitted'):
            raise serializers.ValidationError(
                "Attendance can only be created as 'draft' or 'submitted'."
            )
        return value

    def validate(self, attrs):
        user = self.context['request'].user

        # Set faculty to current user
        attrs['faculty'] = user

        # Validate academic_year is provided
        if not attrs.get('academic_year'):
            raise serializers.ValidationError({"academic_year": "Academic year is required."})

        # Check if attendance already exists for this section, date and
        # subject (subject may be None for section-wide daily attendance)
        course_subject = attrs.get('course_subject')
        duplicate_filter = Q(section=attrs['section'], date=attrs['date'])
        if course_subject:
            duplicate_filter &= Q(course_subject=course_subject)
        else:
            duplicate_filter &= Q(course_subject__isnull=True)
        if Attendance.objects.filter(duplicate_filter).exists():
            label = f"{course_subject}" if course_subject else "daily attendance"
            raise serializers.ValidationError(
                f"Attendance already exists for this section, date and subject ({label})."
            )

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        records_data = validated_data.pop('records')
        user = self.context['request'].user

        # Set faculty to current user
        validated_data['faculty'] = user

        if validated_data.get('status') == 'submitted':
            validated_data['submitted_at'] = timezone.now()

        attendance = Attendance.objects.create(**validated_data)

        for record_data in records_data:
            AttendanceRecord.objects.create(attendance=attendance, **record_data)

        return attendance

class AttendanceUpdateSerializer(serializers.ModelSerializer):
    records = AttendanceRecordSerializer(many=True)

    class Meta(metaclass=LiveExampleMeta):
        model = Attendance
        fields = ['remarks', 'records', 'status']
        extra_kwargs = {
            'status': {'required': False}
        }
        swagger_schema_fields = {
            'example': {
                'remarks': 'Corrected after parent confirmation',
                'status': 'submitted',
                'records': [
                    {'student': 1, 'status': 'present', 'remarks': ''},
                    {'student': 2, 'status': 'leave', 'remarks': 'Approved leave on record'}
                ],
            }
        }

    def validate_status(self, value):
        if value not in ('draft', 'submitted', 'approved'):
            raise serializers.ValidationError(
                "Status must be one of: draft, submitted, approved."
            )
        return value

    @transaction.atomic
    def update(self, instance, validated_data):
        # Attendance in any status (draft, submitted or approved) is editable;
        # this lets an edit made on the website reflect in the mobile app and
        # vice versa, even after approval.

        # Attendance is markable for today and the previous day only
        today = timezone.localdate()
        if instance.date < today - timezone.timedelta(days=1):
            raise serializers.ValidationError(
                "Attendance can only be marked for today or the previous day."
            )

        new_status = validated_data.pop('status', None)
        records_data = validated_data.pop('records', None)
        instance.remarks = validated_data.get('remarks', instance.remarks)
        if new_status:
            instance.status = new_status
            if new_status == 'submitted':
                instance.submitted_at = timezone.now()
        instance.save()

        if records_data:
            for record_data in records_data:
                student = record_data.get('student')
                record, created = AttendanceRecord.objects.get_or_create(
                    attendance=instance,
                    student=student
                )
                record.status = record_data.get('status', record.status)
                record.remarks = record_data.get('remarks', record.remarks)
                record.save()
        
        return instance

class AttendanceSubmitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = []

    def update(self, instance, validated_data):
        instance.status = 'submitted'
        instance.submitted_at = timezone.now()
        instance.save()
        return instance

class AttendanceApproveSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Attendance
        fields = ['remarks']
        swagger_schema_fields = {
            'example': {
                'remarks': 'Verified with faculty, approved'
            }
        }

    def update(self, instance, validated_data):
        user = self.context['request'].user
        instance.status = 'approved'
        instance.approved_by = user
        instance.approved_at = timezone.now()
        instance.remarks = validated_data.get('remarks', instance.remarks)
        instance.save()
        return instance

class StudentAttendanceSummarySerializer(serializers.Serializer):
    student_id = serializers.CharField()
    student_name = serializers.CharField()
    subject_code = serializers.CharField()
    subject_name = serializers.CharField()
    total_classes = serializers.IntegerField()
    present_count = serializers.IntegerField()
    absent_count = serializers.IntegerField()
    leave_count = serializers.IntegerField()
    percentage = serializers.FloatField()


class FacultyDailyAttendanceSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source='faculty.get_full_name', read_only=True)
    faculty_id = serializers.SerializerMethodField()
    academic_year_year = serializers.CharField(source='academic_year.year', read_only=True)
    marked_by_name = serializers.CharField(source='marked_by.get_full_name', read_only=True, allow_null=True)
    marked = serializers.BooleanField(read_only=True, default=True)

    class Meta:
        model = FacultyDailyAttendance
        fields = [
            'id', 'faculty', 'faculty_name', 'faculty_id', 'date', 'status',
            'academic_year', 'academic_year_year', 'marked_by', 'marked_by_name',
            'marked', 'time_in', 'time_out', 'remarks', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']

    def get_faculty_id(self, obj):
        if hasattr(obj.faculty, 'employee_profile'):
            return obj.faculty.employee_profile.employee_id
        return ''


class FacultyDailyAttendanceMarkSerializer(serializers.ModelSerializer):
    class Meta:
        model = FacultyDailyAttendance
        fields = ['status', 'time_in', 'time_out', 'remarks']

    def validate_status(self, value):
        valid_statuses = [choice[0] for choice in FacultyDailyAttendance.STATUS_CHOICES]
        if value not in valid_statuses:
            raise serializers.ValidationError(f"Invalid status. Must be one of: {valid_statuses}")
        return value