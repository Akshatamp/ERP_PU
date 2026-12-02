from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from .models import ExamType, ExamSchedule, HallTicket, SeatingArrangement, InvigilatorAssignment, MarksEntry
from academic.models import CourseSubject, Section
from student.models import Student
from timetable.models import Classroom

class ExamTypeSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = ExamType
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'name': 'Semester End Examination',
                'code': 'SEE',
                'description': 'End of semester theory examination',
                'is_active': True,
            }
        }

class ExamScheduleListSerializer(serializers.ModelSerializer):
    exam_type_code = serializers.CharField(source='exam_type.code', read_only=True)
    exam_type_name = serializers.CharField(source='exam_type.name', read_only=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    section_name = serializers.CharField(source='section.name', read_only=True)
    classroom_number = serializers.CharField(source='classroom.room_number', read_only=True)
    program_name = serializers.CharField(source='course_year.program.name', read_only=True)

    class Meta:
        model = ExamSchedule
        fields = [
            'id', 'exam_type', 'exam_type_code', 'exam_type_name', 'course_year', 'program_name', 'subject_name', 'subject_code',
            'section', 'section_name', 'academic_year', 'exam_date', 'start_time', 'end_time',
            'max_marks', 'pass_marks', 'exam_duration_minutes',
            'classroom', 'classroom_number', 'status'
        ]

class ExamScheduleDetailSerializer(serializers.ModelSerializer):
    exam_type_details = ExamTypeSerializer(source='exam_type', read_only=True)
    academic_year_details = serializers.SerializerMethodField()
    course_year_details = serializers.SerializerMethodField()
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)
    section_name = serializers.CharField(source='section.name', read_only=True)
    classroom_number = serializers.CharField(source='classroom.room_number', read_only=True)
    created_by_details = serializers.SerializerMethodField()

    class Meta:
        model = ExamSchedule
        fields = '__all__'

    def get_course_year_details(self, obj):
        if obj.course_year:
            return {
                'program': {'id': obj.course_year.program.id, 'name': obj.course_year.program.name},
                'year_number': obj.course_year.year_number,
                'name': obj.course_year.name
            }
        return None

    def get_academic_year_details(self, obj):
        if obj.academic_year:
            return {
                'id': obj.academic_year.id,
                'year': obj.academic_year.year
            }
        return None

    def get_created_by_details(self, obj):
        if obj.created_by:
            return {
                'id': obj.created_by.id,
                'full_name': getattr(obj.created_by, 'full_name', obj.created_by.username)
            }
        return None

class ExamScheduleCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = ExamSchedule
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'exam_type': 1,
                'course_year': 1,
                'course_subject': 1,
                'section': 1,
                'academic_year': 1,
                'exam_date': '2026-11-15',
                'start_time': '09:30:00',
                'end_time': '12:30:00',
                'max_marks': 100,
                'pass_marks': 40,
                'exam_duration_minutes': 180,
                'classroom': 1,
                'status': 'scheduled',
            }
        }

    def validate(self, attrs):
        max_marks = attrs.get('max_marks', getattr(self.instance, 'max_marks', None))
        pass_marks = attrs.get('pass_marks', getattr(self.instance, 'pass_marks', None))
        duration = attrs.get('exam_duration_minutes', getattr(self.instance, 'exam_duration_minutes', None))

        if max_marks is not None and max_marks <= 0:
            raise serializers.ValidationError({'max_marks': 'Max marks must be greater than 0.'})
        if pass_marks is not None and pass_marks < 0:
            raise serializers.ValidationError({'pass_marks': 'Pass marks must be 0 or greater.'})
        if max_marks is not None and pass_marks is not None and pass_marks > max_marks:
            raise serializers.ValidationError({'pass_marks': 'Pass marks cannot be greater than max marks.'})
        if duration is not None and duration <= 0:
            raise serializers.ValidationError({'exam_duration_minutes': 'Exam duration must be greater than 0.'})

        # Only validate if we have the required fields for checking duplicates
        if all(key in attrs for key in ['exam_type', 'course_subject', 'academic_year', 'exam_date']):
            qs = ExamSchedule.objects.filter(
                exam_type=attrs['exam_type'],
                course_subject=attrs['course_subject'],
                academic_year=attrs['academic_year'],
                exam_date=attrs['exam_date']
            )
            if attrs.get('section'):
                qs = qs.filter(section=attrs['section'])

            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)

            if qs.exists():
                raise serializers.ValidationError("An exam schedule already exists for this subject/type/date combination.")
        return attrs

class SeatingArrangementSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    room_number = serializers.CharField(source='classroom.room_number', read_only=True)
    capacity = serializers.IntegerField(source='classroom.capacity', read_only=True)
    exam_type_name = serializers.CharField(source='exam_schedule.exam_type.name', read_only=True)
    subject_name = serializers.CharField(source='exam_schedule.course_subject.subject.name', read_only=True)
    section_name = serializers.CharField(source='exam_schedule.section.name', read_only=True)
    exam_date = serializers.DateField(source='exam_schedule.exam_date', read_only=True)
    start_time = serializers.TimeField(source='exam_schedule.start_time', read_only=True)
    end_time = serializers.TimeField(source='exam_schedule.end_time', read_only=True)

    class Meta:
        model = SeatingArrangement
        fields = ['id', 'exam_schedule', 'student', 'student_id', 'student_name', 'classroom', 'room_number', 'seat_number',
                  'capacity', 'exam_type_name', 'subject_name', 'section_name', 'exam_date', 'start_time', 'end_time', 'hall_ticket']

class HallTicketSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_first_name = serializers.CharField(source='student.user.first_name', read_only=True)
    student_last_name = serializers.CharField(source='student.user.last_name', read_only=True)
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    exam_type_name = serializers.CharField(source='exam_schedule.exam_type.name', read_only=True)
    subject_name = serializers.CharField(source='exam_schedule.course_subject.subject.name', read_only=True)
    subject_code = serializers.CharField(source='exam_schedule.course_subject.subject.code', read_only=True)
    exam_date = serializers.DateField(source='exam_schedule.exam_date', read_only=True)
    start_time = serializers.TimeField(source='exam_schedule.start_time', read_only=True)
    end_time = serializers.TimeField(source='exam_schedule.end_time', read_only=True)
    classroom_number = serializers.CharField(source='classroom.room_number', read_only=True)
    section_name = serializers.CharField(source='exam_schedule.section.name', read_only=True)

    class Meta:
        model = HallTicket
        fields = [
            'id', 'student_id', 'student_first_name', 'student_last_name', 'student_name',
            'hall_ticket_number', 'seat_number', 'classroom_number', 'exam_type_name',
            'subject_name', 'subject_code', 'exam_date', 'start_time', 'end_time', 'section_name'
        ]

class InvigilatorAssignmentSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source='faculty.full_name', read_only=True)
    room_number = serializers.CharField(source='classroom.room_number', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = InvigilatorAssignment
        fields = ['id', 'exam_schedule', 'faculty', 'faculty_name', 'classroom', 'room_number']
        swagger_schema_fields = {
            'example': {
                'exam_schedule': 1,
                'faculty': 5,
                'classroom': 1,
            }
        }

class MarksEntryListSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    roll_number = serializers.CharField(source='student.roll_number', read_only=True)
    max_marks = serializers.IntegerField(source='exam_schedule.max_marks', read_only=True)
    pass_marks = serializers.IntegerField(source='exam_schedule.pass_marks', read_only=True)
    subject_code = serializers.CharField(source='exam_schedule.course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='exam_schedule.course_subject.subject.name', read_only=True)
    exam_type_name = serializers.CharField(source='exam_schedule.exam_type.name', read_only=True)
    exam_type_code = serializers.CharField(source='exam_schedule.exam_type.code', read_only=True)
    exam_date = serializers.DateField(source='exam_schedule.exam_date', read_only=True)
    section_name = serializers.CharField(source='exam_schedule.section.name', read_only=True)
    entered_by_name = serializers.CharField(source='entered_by.full_name', read_only=True, default='System')

    class Meta:
        model = MarksEntry
        fields = [
            'id', 'exam_schedule', 'student', 'student_id', 'student_name', 'roll_number',
            'marks_obtained', 'is_absent', 'status', 'max_marks', 'pass_marks', 'remarks',
            'subject_code', 'subject_name', 'exam_type_name', 'exam_type_code',
            'exam_date', 'section_name', 'entered_by_name'
        ]

class MarksEntryCreateSerializer(serializers.ModelSerializer):
    student_id_val = serializers.CharField(write_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = MarksEntry
        fields = ['student_id_val', 'marks_obtained', 'is_absent', 'remarks']
        swagger_schema_fields = {
            'example': {
                'student_id_val': 'PUC2024001',
                'marks_obtained': '78.50',
                'is_absent': False,
                'remarks': 'Good performance',
            }
        }

    def validate_marks_obtained(self, value):
        """Convert string to Decimal if needed"""
        from decimal import Decimal
        if value is None:
            return None
        if isinstance(value, str):
            try:
                return Decimal(value)
            except (ValueError, TypeError) as e:
                raise serializers.ValidationError(f"Invalid marks value: {value}")
        return value

    def validate(self, attrs):
        return attrs

    def create(self, validated_data):
        from institution.models import get_current_institution, Institution
        from student.models import Student

        # Get institution - use fallback if not set
        institution = get_current_institution()
        if not institution:
            institution = Institution.objects.first()
            if not institution:
                raise serializers.ValidationError("No institution found in the system. Please contact administration.")

        # Get student from student_id_val
        student = get_object_or_404(Student, student_id=validated_data.pop('student_id_val'))

        # Create marks entry with institution
        marks_entry = MarksEntry.objects.create(
            student=student,
            institution=institution,
            **validated_data
        )
        return marks_entry

class MarksEntryBulkCreateSerializer(serializers.Serializer):
    exam_schedule_id = serializers.IntegerField()
    marks_list = MarksEntryCreateSerializer(many=True)

    class Meta:
        swagger_schema_fields = {
            'example': {
                'exam_schedule_id': 1,
                'marks_list': [
                    {
                        'student_id_val': 'PUC2024001',
                        'marks_obtained': '78.50',
                        'is_absent': False,
                        'remarks': '',
                    },
                    {
                        'student_id_val': 'PUC2024002',
                        'marks_obtained': '0.00',
                        'is_absent': True,
                        'remarks': 'Absent for the exam',
                    },
                ],
            }
        }

    @transaction.atomic
    def create(self, validated_data):
        from institution.models import get_current_institution, Institution
        from decimal import Decimal
        import logging
        logger = logging.getLogger(__name__)
        
        logger.info(f"Starting bulk marks create with validated_data: {validated_data}")
        
        schedule = get_object_or_404(
            ExamSchedule.objects.select_related('course_subject__subject', 'exam_type'),
            id=validated_data['exam_schedule_id']
        )
        logger.info(f"Found exam schedule {schedule.id} with max_marks={schedule.max_marks}")
        
        user = self.context['request'].user
        results = []

        # Get institution - use fallback if not set
        institution = get_current_institution()
        if not institution:
            institution = Institution.objects.first()
            if not institution:
                raise serializers.ValidationError("No institution found in the system. Please contact administration.")

        # Pre-validate all entries before saving
        for idx, entry_data in enumerate(validated_data['marks_list']):
            logger.info(f"Processing entry {idx+1}: student_id_val={entry_data['student_id_val']}, marks_obtained={entry_data['marks_obtained']}, is_absent={entry_data['is_absent']}")
            
            student = get_object_or_404(Student, student_id=entry_data['student_id_val'])
            logger.info(f"Found student {student.id} for student_id_val={entry_data['student_id_val']}")
            
            # Manual validation before database save
            marks_obtained = entry_data['marks_obtained']
            if isinstance(marks_obtained, str):
                try:
                    marks_obtained = Decimal(marks_obtained)
                except (ValueError, TypeError):
                    raise serializers.ValidationError(f"Invalid marks value for student {entry_data['student_id_val']}: {marks_obtained}")
            
            max_marks = schedule.max_marks
            if marks_obtained > max_marks:
                raise serializers.ValidationError(f"Marks for student {entry_data['student_id_val']} ({marks_obtained}) cannot exceed maximum marks ({max_marks})")
            
            if entry_data['is_absent'] and marks_obtained != 0:
                raise serializers.ValidationError(f"Student {entry_data['student_id_val']} is marked absent but has non-zero marks ({marks_obtained})")

        # Now save all entries
        for idx, entry_data in enumerate(validated_data['marks_list']):
            student = get_object_or_404(Student, student_id=entry_data['student_id_val'])
            logger.info(f"Saving entry {idx+1} for student {student.id}")
            try:
                marks_entry, created = MarksEntry.objects.update_or_create(
                    exam_schedule=schedule,
                    student=student,
                    defaults={
                        'marks_obtained': entry_data['marks_obtained'],
                        'is_absent': entry_data['is_absent'],
                        'remarks': entry_data.get('remarks', ''),
                        'entered_by': user,
                        'status': 'entered',
                        'institution': institution
                    }
                )
                logger.info(f"Successfully saved entry {idx+1}, created={created}")
            except DjangoValidationError as e:
                # MarksEntry.save() -> full_clean() raises ValidationError
                # (e.g. marks above the exam type's max). Surface it as a
                # JSON 400 instead of an HTML 500.
                if hasattr(e, 'message_dict'):
                    # Handle field-specific errors
                    error_dict = {}
                    for field, errors in e.message_dict.items():
                        error_dict[field] = errors[0] if errors else str(e)
                    logger.error(f"ValidationError (message_dict) for student {entry_data['student_id_val']}: {error_dict}")
                    raise serializers.ValidationError(error_dict) from e
                elif hasattr(e, 'messages') and e.messages:
                    # Handle general error messages
                    error_msg = e.messages[0] if isinstance(e.messages, list) else str(e.messages)
                    logger.error(f"ValidationError (messages) for student {entry_data['student_id_val']}: {error_msg}")
                    raise serializers.ValidationError(error_msg) from e
                else:
                    # Fallback for unexpected error format
                    error_msg = str(e)
                    logger.error(f"ValidationError (fallback) for student {entry_data['student_id_val']}: {error_msg}")
                    raise serializers.ValidationError(error_msg) from e
            except Exception as e:
                # Catch any other unexpected errors and surface them
                logger.exception(f"Unexpected error saving marks for student {entry_data['student_id_val']}: {str(e)}")
                raise serializers.ValidationError(f"Error saving marks for student {entry_data['student_id_val']}: {str(e)}") from e
            results.append(marks_entry)

            # NOTE: no notification at entry time - a single generic
            # notification is sent to all students once the marks are
            # verified/approved (see MarksEntryVerifyView / ApproveView)
        
        logger.info(f"Successfully created {len(results)} marks entries")
        return results

class MarksEntryVerifySerializer(serializers.Serializer):
    marks_entry_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    exam_schedule_id = serializers.IntegerField(required=False)

    def update(self, instance, validated_data):
        pass

class MarksEntryApproveSerializer(serializers.Serializer):
    marks_entry_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    exam_schedule_id = serializers.IntegerField(required=False)
