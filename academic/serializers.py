from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from .models import (
    normalize_year_label, AcademicYear, Department, Program, CourseYear,
    Section, SubjectMaster, CourseSubject, FacultySubjectAllocation, StudyMaterial
)
from accounts.serializers import UserListSerializer


class AcademicYearSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True, allow_null=True)

    class Meta(metaclass=LiveExampleMeta):
        model = AcademicYear
        fields = [
            'id', 'year', 'start_date', 'end_date', 'is_current', 'status',
            'institution', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'institution']
        swagger_schema_fields = {
            'example': {
                'year': '2026-2027',
                'start_date': '2026-06-01',
                'end_date': '2027-03-31',
                'is_current': True,
                'status': 'active',
            }
        }

        def validate_year(self, value):
            start_date = self.initial_data.get('start_date')
            end_date = self.initial_data.get('end_date')
            if not start_date and self.instance:
                start_date = self.instance.start_date
            if not end_date and self.instance:
                end_date = self.instance.end_date
            value = normalize_year_label(value, start_date, end_date)

            user = self.context.get('request').user if self.context.get('request') else None
            institution_id = getattr(user, 'institution_id', None)
            if self.instance:
                institution_id = self.instance.institution_id

            if institution_id:
                queryset = AcademicYear.objects.filter(year=value, institution_id=institution_id)
                if self.instance:
                    queryset = queryset.exclude(id=self.instance.id)
                if queryset.exists():
                    raise serializers.ValidationError(
                        f'Academic year {value} already exists for this institution.'
                    )
            return value


class DepartmentSerializer(serializers.ModelSerializer):
    hod_name = serializers.CharField(source='hod.full_name', read_only=True)
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = Department
        fields = [
            'id', 'code', 'name', 'short_name', 'description', 'hod', 'hod_name',
            'is_active', 'created_by', 'created_by_name',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'created_by_name']
        swagger_schema_fields = {
            'example': {
                'code': 'BCA',
                'name': 'Bachelor of Computer Applications',
                'short_name': 'BCA',
                'description': 'Undergraduate program in computer applications',
                'hod': 2,
                'is_active': True,
            }
        }

    def validate_code(self, value):
        queryset = Department.objects.filter(code=value)
        if self.instance:
            queryset = queryset.exclude(id=self.instance.id)
        if queryset.exists():
            raise serializers.ValidationError("A department with this code already exists in this institution.")
        return value

    def validate_name(self, value):
        queryset = Department.objects.filter(name__iexact=value)
        if self.instance:
            queryset = queryset.exclude(id=self.instance.id)
        if queryset.exists():
            raise serializers.ValidationError("A department with this name already exists in this institution.")
        return value

    def validate_hod(self, value):
        import logging
        logger = logging.getLogger(__name__)

        # Allow None/empty values - convert empty string to None
        if value is None or value == '':
            return None

        # Ensure role is loaded (DRF might pass User object without role relationship)
        if hasattr(value, 'id'):
            from accounts.models import CustomUser
            try:
                value = CustomUser.objects.select_related('role').get(id=value.id)
            except CustomUser.DoesNotExist:
                raise serializers.ValidationError("Selected user does not exist")

        # Debug logging
        logger.info(f"Validating HOD: {value}, type: {type(value)}")
        logger.info(f"Has role attr: {hasattr(value, 'role')}")
        if hasattr(value, 'role'):
            logger.info(f"Role value: {value.role}")
            logger.info(f"Role name: {getattr(value.role, 'name', 'NO NAME')}")

        # Check if HOD has the correct role
        if not hasattr(value, 'role'):
            logger.error(f"HOD object missing role attribute: {value}")
            raise serializers.ValidationError("Selected user does not have a valid role")

        if not value.role:
            logger.error(f"HOD has no role assigned: {value}")
            raise serializers.ValidationError("Selected user does not have a role assigned")

        if value.role.name != 'hod':
            logger.error(f"HOD has incorrect role: {value.role.name} instead of 'hod'")
            raise serializers.ValidationError("HOD must have role=hod")

        # Check if HOD is already assigned to another department
        queryset = Department.objects.filter(hod=value)
        if self.instance:
            queryset = queryset.exclude(id=self.instance.id)
        if queryset.exists():
            logger.error(f"HOD already assigned to another department: {value}")
            raise serializers.ValidationError("This HOD is already assigned to another department")

        return value


class ProgramSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    department_code = serializers.CharField(source='department.code', read_only=True)
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = Program
        fields = [
            'id', 'department', 'department_name', 'department_code',
            'code', 'name', 'short_name', 'is_active', 'created_by', 'created_by_name',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
        swagger_schema_fields = {
            'example': {
                'department': 1,
                'code': 'BCA-CA',
                'name': 'BCA Computer Applications',
                'short_name': 'BCA-CA',
                'is_active': True,
            }
        }


class ProgramDetailSerializer(serializers.ModelSerializer):
    department = DepartmentSerializer(read_only=True)
    created_by = UserListSerializer(read_only=True)

    class Meta:
        model = Program
        fields = [
            'id', 'department', 'code', 'name', 'short_name',
            'is_active', 'created_by', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class DynamicAcademicYearRelatedField(serializers.PrimaryKeyRelatedField):
    """Institution-scoped AcademicYear choices, resolved at request time.

    Passing ``queryset=AcademicYear.objects.all()`` directly would bake the
    InstitutionAwareManager's filter in at import time (no institution
    context yet -> empty queryset), so the queryset is resolved lazily here.
    """
    def get_queryset(self):
        return AcademicYear.objects.all()


class CourseYearSerializer(serializers.ModelSerializer):
    program_code = serializers.CharField(source='program.code', read_only=True)
    program_name = serializers.CharField(source='program.name', read_only=True)
    program_short_name = serializers.CharField(source='program.short_name', read_only=True)
    academic_year_year = serializers.CharField(source='academic_year.year', read_only=True)
    academic_year = DynamicAcademicYearRelatedField(allow_null=False)

    class Meta(metaclass=LiveExampleMeta):
        model = CourseYear
        fields = [
            'id', 'program', 'program_code', 'program_name', 'program_short_name', 'year_number',
            'name', 'academic_year', 'academic_year_year', 'is_current',
            'start_date', 'end_date', 'status', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
        swagger_schema_fields = {
            'example': {
                'program': 1,
                'year_number': 1,
                'name': 'BCA - Year I',
                'academic_year': 1,
                'is_current': True,
                'start_date': '2026-06-01',
                'end_date': '2027-03-31',
                'status': 'active',
            }
        }

    def get_academic_year_year(self, obj):
        """Safely get academic year name, handling null values"""
        if obj.academic_year:
            return obj.academic_year.year
        return None


class CourseYearDetailSerializer(serializers.ModelSerializer):
    program = ProgramSerializer(read_only=True)
    academic_year = AcademicYearSerializer(read_only=True)
    program_id = serializers.IntegerField(read_only=True)
    academic_year_id = serializers.IntegerField(allow_null=True)

    class Meta:
        model = CourseYear
        fields = [
            'id', 'program', 'program_id', 'year_number', 'name',
            'academic_year', 'academic_year_id',
            'is_current', 'start_date', 'end_date', 'status', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class SectionSerializer(serializers.ModelSerializer):
    course_year_name = serializers.CharField(source='course_year.name', read_only=True)
    course_year_program = serializers.CharField(source='course_year.program.short_name', read_only=True)
    program_name = serializers.CharField(source='course_year.program.name', read_only=True)
    year_number = serializers.IntegerField(source='course_year.year_number', read_only=True)
    class_teacher_name = serializers.SerializerMethodField(read_only=True)
    academic_year = serializers.IntegerField(source='course_year.academic_year_id', read_only=True, allow_null=True)
    academic_year_year = serializers.CharField(source='course_year.academic_year.year', read_only=True, allow_null=True)

    class Meta(metaclass=LiveExampleMeta):
        model = Section
        fields = [
            'id', 'course_year', 'course_year_name', 'course_year_program',
            'program_name', 'year_number',
            'name', 'capacity', 'class_teacher', 'class_teacher_name',
            'is_active', 'academic_year', 'academic_year_year', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
        swagger_schema_fields = {
            'example': {
                'course_year': 1,
                'name': 'A',
                'capacity': 60,
                'class_teacher': 1,
                'is_active': True,
            }
        }

    def get_class_teacher_name(self, obj):
        if obj.class_teacher:
            return f"{obj.class_teacher.user.first_name} {obj.class_teacher.user.last_name}".strip()
        return None

    def validate(self, data):
        """
        Year-1 (intake) sections cannot push the program's total section
        capacity beyond the open admission cycle's total seats.
        """
        from .services import get_program_year1_seat_status

        instance = self.instance

        course_year = data.get('course_year', instance.course_year if instance else None)
        if not course_year or course_year.year_number != 1:
            return data

        # A section being deactivated no longer counts toward the allocation
        is_active = data.get('is_active', instance.is_active if instance else True)
        if not is_active:
            return data

        program = course_year.program
        status = get_program_year1_seat_status(program, academic_year_id=course_year.academic_year_id)
        cycle = status['cycle']
        if cycle is None:
            # No open admission cycle for this program — nothing to enforce
            return data

        capacity = data.get('capacity', instance.capacity if instance else None)
        if capacity is None:
            return data

        # Sum of OTHER active Year-1 sections (exclude this one on update)
        others_allocated = sum(
            section.capacity
            for section in status['sections']
            if not instance or section.id != instance.id
        )
        new_total = others_allocated + capacity

        if new_total > cycle.total_seats:
            raise serializers.ValidationError(
                {
                    'capacity': (
                        f"Total Year-1 section capacity ({new_total}) would exceed the "
                        f"admission cycle's {cycle.total_seats} seats for "
                        f"{program.short_name or program.name}. "
                        f"Currently allocated: {others_allocated}."
                    )
                }
            )

        return data


class SubjectMasterSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = SubjectMaster
        fields = [
            'id', 'code', 'name', 'short_name', 'description', 'credit',
            'subject_type', 'is_active', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
        swagger_schema_fields = {
            'example': {
                'code': 'CS101',
                'name': 'Programming in C',
                'short_name': 'Prog C',
                'description': 'Introduction to C programming',
                'credit': 4,
                'subject_type': 'theory',
                'is_active': True,
            }
        }

    def validate_code(self, value):
        queryset = SubjectMaster.objects.filter(code=value)
        if self.instance:
            queryset = queryset.exclude(id=self.instance.id)
        if queryset.exists():
            raise serializers.ValidationError("A subject with this code already exists in this institution.")
        return value


class CourseSubjectSerializer(serializers.ModelSerializer):
    subject_code = serializers.CharField(source='subject.code', read_only=True)
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    subject_type = serializers.CharField(source='subject.subject_type', read_only=True)
    course_year_name = serializers.CharField(source='course_year.name', read_only=True)
    course_year_program = serializers.CharField(source='course_year.program.short_name', read_only=True)
    year_number = serializers.IntegerField(source='course_year.year_number', read_only=True)
    academic_year = serializers.IntegerField(source='course_year.academic_year_id', read_only=True, allow_null=True)

    class Meta(metaclass=LiveExampleMeta):
        model = CourseSubject
        fields = [
            'id', 'course_year', 'course_year_name', 'course_year_program', 'year_number',
            'subject', 'subject_code', 'subject_name', 'subject_type',
            'is_elective', 'is_practical', 'lecture_hours_per_week', 'practical_hours_per_week',
            'academic_year', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
        swagger_schema_fields = {
            'example': {
                'course_year': 1,
                'subject': 1,
                'is_elective': False,
                'is_practical': False,
                'lecture_hours_per_week': 3,
                'practical_hours_per_week': 0,
            }
        }


class CourseSubjectDetailSerializer(serializers.ModelSerializer):
    course_year = CourseYearSerializer(read_only=True)
    subject = SubjectMasterSerializer(read_only=True)
    
    class Meta:
        model = CourseSubject
        fields = [
            'id', 'course_year', 'subject', 'is_elective', 'is_practical',
            'lecture_hours_per_week', 'practical_hours_per_week',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class FacultySubjectAllocationSerializer(serializers.ModelSerializer):
    faculty_name = serializers.SerializerMethodField()
    faculty_first_name = serializers.SerializerMethodField()
    faculty_last_name = serializers.SerializerMethodField()
    faculty_email = serializers.CharField(source='faculty.email', read_only=True, allow_null=True, default='')
    course_subject_name = serializers.SerializerMethodField()
    course_subject_code = serializers.SerializerMethodField()
    course_subject_is_elective = serializers.BooleanField(source='course_subject.is_elective', read_only=True, default=False)
    section_name = serializers.CharField(source='section.name', read_only=True, allow_null=True, default='')
    course_year = serializers.IntegerField(source='course_subject.course_year_id', read_only=True)
    year_name = serializers.SerializerMethodField()
    year_number = serializers.SerializerMethodField()
    program_name = serializers.SerializerMethodField()
    academic_year_year = serializers.CharField(source='academic_year.year', read_only=True, allow_null=True, default='')
    allocated_by_name = serializers.SerializerMethodField()

    def get_faculty_name(self, obj):
        if obj.faculty:
            return obj.faculty.get_full_name()
        return ''

    def get_faculty_first_name(self, obj):
        if obj.faculty:
            return obj.faculty.first_name or ''
        return ''

    def get_faculty_last_name(self, obj):
        if obj.faculty:
            return obj.faculty.last_name or ''
        return ''

    def get_course_subject_name(self, obj):
        if obj.course_subject and obj.course_subject.subject:
            return obj.course_subject.subject.name or ''
        return ''

    def get_course_subject_code(self, obj):
        if obj.course_subject and obj.course_subject.subject:
            return obj.course_subject.subject.code or ''
        return ''

    def get_allocated_by_name(self, obj):
        if obj.allocated_by:
            return f"{obj.allocated_by.first_name} {obj.allocated_by.last_name}".strip()
        return None

    def get_year_name(self, obj):
        if obj.course_subject and obj.course_subject.course_year:
            return obj.course_subject.course_year.name or ''
        return ''

    def get_year_number(self, obj):
        if obj.course_subject and obj.course_subject.course_year:
            return obj.course_subject.course_year.year_number
        return None

    def get_program_name(self, obj):
        if obj.course_subject and obj.course_subject.course_year and obj.course_subject.course_year.program:
            return obj.course_subject.course_year.program.short_name or ''
        return ''
    
    class Meta(metaclass=LiveExampleMeta):
        model = FacultySubjectAllocation
        fields = [
            'id', 'course_subject', 'course_subject_name', 'course_subject_code', 'course_subject_is_elective',
            'faculty', 'faculty_name', 'faculty_first_name', 'faculty_last_name', 'faculty_email',
            'section', 'section_name', 'course_year', 'year_name', 'year_number', 'program_name',
            'academic_year', 'academic_year_year',
            'is_active', 'allocated_by', 'allocated_by_name', 'allocated_at'
        ]
        read_only_fields = ['id', 'allocated_at']
        swagger_schema_fields = {
            'example': {
                'course_subject': 1,
                'faculty': 3,
                'section': 1,
                'academic_year': 1,
                'is_active': True,
            }
        }

    def validate_faculty(self, value):
        if value and value.role.name != 'faculty':
            raise serializers.ValidationError("Faculty must have role=faculty")
        return value


class FacultySubjectAllocationDetailSerializer(serializers.ModelSerializer):
    course_subject = CourseSubjectDetailSerializer(read_only=True)
    faculty = UserListSerializer(read_only=True)
    section = SectionSerializer(read_only=True)
    academic_year = AcademicYearSerializer(read_only=True)
    allocated_by = UserListSerializer(read_only=True)
    
    class Meta:
        model = FacultySubjectAllocation
        fields = [
            'id', 'course_subject', 'faculty', 'section', 'academic_year',
            'is_active', 'allocated_by', 'allocated_at'
        ]
        read_only_fields = ['id', 'allocated_at']


class StudyMaterialSerializer(serializers.ModelSerializer):
    faculty_name = serializers.CharField(source='faculty.get_full_name', read_only=True)
    course_subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)
    course_subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    section_name = serializers.CharField(source='section.name', read_only=True, allow_null=True, default='')
    academic_year_year = serializers.CharField(source='academic_year.year', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = StudyMaterial
        fields = [
            'id', 'title', 'description', 'material_type', 'file', 'file_name', 'file_size',
            'faculty', 'faculty_name', 'course_subject', 'course_subject_name', 'course_subject_code',
            'section', 'section_name', 'academic_year', 'academic_year_year',
            'is_active', 'uploaded_at', 'updated_at'
        ]
        read_only_fields = ['id', 'uploaded_at', 'updated_at']
        swagger_schema_fields = {
            'example': {
                'title': 'Unit 1 - Introduction to C',
                'description': 'Lecture notes for Unit 1',
                'material_type': 'lecture_notes',
                'faculty': 3,
                'course_subject': 1,
                'section': 1,
                'academic_year': 1,
                'is_active': True,
            }
        }


class StudyMaterialUploadSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = StudyMaterial
        fields = ['title', 'description', 'material_type', 'file', 'course_subject', 'section', 'academic_year']
        swagger_schema_fields = {
            'example': {
                'title': 'Unit 1 - Introduction to C',
                'description': 'Lecture notes for Unit 1',
                'material_type': 'lecture_notes',
                'course_subject': 1,
                'section': 1,
                'academic_year': 1,
            }
        }

    def validate_file(self, value):
        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("File size cannot exceed 10MB")
        ext = value.name.split('.')[-1].lower()
        if ext not in ['pdf', 'doc', 'docx', 'ppt', 'pptx', 'xls', 'xlsx', 'jpg', 'jpeg', 'png']:
            raise serializers.ValidationError("Supported files: pdf, doc, docx, ppt, pptx, xls, xlsx, jpg, jpeg, png")
        return value

    def create(self, validated_data):
        file_obj = validated_data.get('file')
        if file_obj:
            validated_data['file_size'] = round(file_obj.size / 1024, 2)
            if not validated_data.get('file_name'):
                validated_data['file_name'] = file_obj.name
        validated_data['faculty'] = self.context['request'].user
        return super().create(validated_data)
