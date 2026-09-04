from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from django.utils import timezone
from django.db.models import Q as models_q
from .models import Assignment, AssignmentSubmission
from academic.models import AcademicYear, FacultySubjectAllocation, CourseSubject
from student.models import Student

class AssignmentListSerializer(serializers.ModelSerializer):
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)
    section_name = serializers.CharField(source='section.name', read_only=True)
    faculty_name = serializers.CharField(source='faculty.full_name', read_only=True)
    total_submissions = serializers.IntegerField(read_only=True)

    class Meta:
        model = Assignment
        fields = [
            'id', 'title', 'description', 'subject_code', 'subject_name', 'section_name', 'faculty_name',
            'due_date', 'status', 'max_marks', 'assignment_type', 'total_submissions', 'attachment', 'created_at'
        ]

class AssignmentDetailSerializer(serializers.ModelSerializer):
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)
    section_name = serializers.CharField(source='section.name', read_only=True)
    faculty_name = serializers.CharField(source='faculty.full_name', read_only=True)

    class Meta:
        model = Assignment
        fields = '__all__'

class AssignmentCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Assignment
        fields = '__all__'
        read_only_fields = ['faculty', 'submission_date', 'institution']
        extra_kwargs = {'academic_year': {'required': False}}
        swagger_schema_fields = {
            'example': {
                'title': 'Data Structures Assignment 1',
                'description': 'Implement singly and doubly linked lists with insert, delete and search operations.',
                'course_subject': 1,
                'section': 1,
                'academic_year': 1,
                'assignment_type': 'homework',
                'max_marks': 100,
                'due_date': '2026-09-15T23:59:00',
                'attachment': None,
                'is_published': True,
                'status': 'published',
            }
        }

    def validate_due_date(self, value):
        """Due date cannot be earlier than today."""
        if value is not None:
            from django.utils import timezone
            from datetime import time as dt_time
            start_of_today = timezone.make_aware(
                timezone.datetime.combine(timezone.localdate(), dt_time.min)
            )
            if value < start_of_today:
                raise serializers.ValidationError("Due date cannot be earlier than today.")
        return value

    def validate(self, attrs):
        user = self.context['request'].user

        # Resolve academic_year from the subject's course year when the client
        # didn't send one. The form derives it from a dataset attribute that is
        # empty for course years with a NULL academic year, which previously
        # dropped the field and failed with "This field is required".
        if not attrs.get('academic_year') and self.instance is None:
            course_subject = attrs.get('course_subject')
            derived = None
            if course_subject and course_subject.course_year:
                derived = course_subject.course_year.academic_year
            if derived is None:
                derived = AcademicYear.objects.filter(is_current=True).first()
            if derived is None:
                raise serializers.ValidationError({
                    'academic_year': "No academic year could be determined. Please select one."
                })
            attrs['academic_year'] = derived
        if not attrs.get('academic_year') and self.instance is not None:
            attrs['academic_year'] = self.instance.academic_year

        if user.role.name == 'faculty':
            # Check allocation. A year-wide allocation (section=NULL) covers
            # every section, so it only gets filtered by section when the
            # allocation itself is scoped to one.
            allocation = FacultySubjectAllocation.objects.filter(
                faculty=user,
                course_subject=attrs['course_subject'],
                academic_year=attrs['academic_year'],
                is_active=True
            ).filter(
                models_q(section__isnull=True) | models_q(section=attrs.get('section'))
            )

            if not allocation.exists():
                raise serializers.ValidationError("You are not allocated to this subject/section.")
        return attrs

class AssignmentSubmissionListSerializer(serializers.ModelSerializer):
    assignment_title = serializers.CharField(source='assignment.title', read_only=True)
    subject_code = serializers.CharField(source='assignment.course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='assignment.course_subject.subject.name', read_only=True)
    student_id = serializers.CharField(source='student.student_id', read_only=True)
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)

    class Meta:
        model = AssignmentSubmission
        fields = ['id', 'assignment', 'assignment_title', 'subject_code', 'subject_name', 'student', 'student_id', 'student_name', 'status', 'marks', 'submission_text', 'attachment', 'feedback', 'submitted_at', 'evaluated_at']

class AssignmentSubmissionCreateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = AssignmentSubmission
        fields = ['assignment', 'submission_text', 'attachment', 'institution']
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'assignment': 1,
                'submission_text': 'Implemented linked list as per the requirements.',
                'attachment': None,
            }
        }

    def validate_attachment(self, value):
        if value:
            # Max 10MB
            if value.size > 10 * 1024 * 1024:
                raise serializers.ValidationError("File size cannot exceed 10MB")
            ext = value.name.split('.')[-1].lower()
            if ext not in ['pdf', 'doc', 'docx', 'zip']:
                raise serializers.ValidationError("Supported files: pdf, doc, docx, zip")
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)

        # Elective assignments may only be submitted by students registered
        # for that elective (approved ElectiveSelection as legacy fallback).
        assignment = attrs['assignment']
        course_subject = assignment.course_subject
        if course_subject.is_elective:
            request = self.context.get('request')
            student = getattr(getattr(request, 'user', None), 'student_profile', None)
            if student is not None:
                from student.models import StudentSubjectRegistration
                from enrollment.models import ElectiveSelection

                registered = StudentSubjectRegistration.objects.filter(
                    student=student,
                    course_subject=course_subject,
                ).exists()
                if not registered:
                    registered = ElectiveSelection.objects.filter(
                        student=student,
                        is_approved=True,
                        chosen_elective_subject__subject=course_subject.subject,
                    ).exists()

                if not registered:
                    raise serializers.ValidationError(
                        "You are not enrolled in this elective subject and cannot submit this assignment."
                    )

        return attrs

    def create(self, validated_data):
        assignment = validated_data['assignment']
        student = self.context['request'].user.student_profile
        
        # Check if already submitted
        submission, created = AssignmentSubmission.objects.get_or_create(
            assignment=assignment,
            student=student
        )
        
        if not created and submission.status not in ['not_submitted', 'reverted']:
             raise serializers.ValidationError("You have already submitted this assignment.")

        submission.submission_text = validated_data.get('submission_text', '')
        submission.attachment = validated_data.get('attachment')
        submission.submitted_at = timezone.now()
        
        if submission.submitted_at > assignment.due_date:
            submission.status = 'late'
        else:
            submission.status = 'submitted'
            
        submission.save()
        return submission

class AssignmentSubmissionEvaluateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = AssignmentSubmission
        fields = ['marks', 'feedback', 'institution']
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'marks': '85.00',
                'feedback': 'Well structured implementation with correct complexity analysis.',
            }
        }

    def validate_marks(self, value):
        assignment = self.instance.assignment
        if value > assignment.max_marks:
            raise serializers.ValidationError(f"Marks cannot exceed {assignment.max_marks}")
        return value

    def update(self, instance, validated_data):
        user = self.context['request'].user
        instance.marks = validated_data.get('marks')
        instance.feedback = validated_data.get('feedback', '')
        instance.evaluated_by = user
        instance.evaluated_at = timezone.now()
        instance.status = 'evaluated'
        instance.save()
        return instance
