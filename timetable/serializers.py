from rest_framework import serializers
from .models import Classroom, Laboratory, TimeSlot, TimetableEntry
from academic.models import CourseSubject, FacultySubjectAllocation
from accounts.models import CustomUser

class ClassroomSerializer(serializers.ModelSerializer):
    class Meta:
        model = Classroom
        fields = '__all__'
        read_only_fields = ['institution']

class LaboratorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Laboratory
        fields = '__all__'
        read_only_fields = ['institution']

class TimeSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimeSlot
        fields = '__all__'
        read_only_fields = ['institution']

class TimetableEntryListSerializer(serializers.ModelSerializer):
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)
    faculty_name = serializers.CharField(source='faculty.full_name', read_only=True)
    section_name = serializers.CharField(source='section.name', read_only=True)
    classroom_info = ClassroomSerializer(source='classroom', read_only=True)
    laboratory_info = LaboratorySerializer(source='laboratory', read_only=True)
    time_slot_info = TimeSlotSerializer(source='time_slot', read_only=True)
    program = serializers.IntegerField(source='course_year.program.id', read_only=True)
    is_lab = serializers.SerializerMethodField()
    faculty_subject_allocation = serializers.SerializerMethodField()

    class Meta:
        model = TimetableEntry
        fields = [
            'id', 'course_year', 'section', 'section_name', 'faculty', 'faculty_name',
            'course_subject', 'subject_code', 'subject_name', 'classroom', 'classroom_info',
            'laboratory', 'laboratory_info', 'day', 'time_slot', 'time_slot_info',
            'academic_year', 'is_published', 'program', 'is_lab', 'faculty_subject_allocation'
        ]

    def get_is_lab(self, obj):
        return obj.laboratory is not None

    def get_faculty_subject_allocation(self, obj):
        allocation = FacultySubjectAllocation.objects.filter(
            faculty=obj.faculty,
            course_subject=obj.course_subject,
            section=obj.section,
            academic_year=obj.academic_year,
            is_active=True
        ).first()
        return allocation.id if allocation else None

class TimetableEntryCreateUpdateSerializer(serializers.ModelSerializer):
    faculty_subject_allocation = serializers.IntegerField(write_only=True, required=False)
    # Make faculty and course_subject not required since we derive them from faculty_subject_allocation
    # NOTE: pass the Manager (not .all()) so institution-aware querysets are re-evaluated per request
    faculty = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.filter(role__name='faculty'), required=False)
    course_subject = serializers.PrimaryKeyRelatedField(queryset=CourseSubject.objects, required=False)

    class Meta:
        model = TimetableEntry
        fields = '__all__'
        read_only_fields = ['institution', 'created_by']

    def validate(self, attrs):
        # Get the current user from context (set by the view)
        user = self.context.get('request').user if self.context.get('request') else None
        if user and not attrs.get('created_by'):
            attrs['created_by'] = user

        # Set institution from context if not already set
        from institution.models import get_current_institution
        institution = get_current_institution()
        if institution and not attrs.get('institution'):
            attrs['institution'] = institution

        # Handle faculty_subject_allocation - convert to faculty and course_subject
        faculty_subject_allocation_id = attrs.pop('faculty_subject_allocation', None)

        if faculty_subject_allocation_id:
            try:
                from academic.models import FacultySubjectAllocation
                allocation = FacultySubjectAllocation.objects.get(id=faculty_subject_allocation_id, is_active=True)
                attrs['faculty'] = allocation.faculty
                attrs['course_subject'] = allocation.course_subject

                # Check if selected section matches allocation section
                selected_section = attrs.get('section')
                if selected_section and allocation.section and selected_section != allocation.section:
                    selected_section_name = selected_section.name if hasattr(selected_section, 'name') else f'Section {selected_section}'
                    allocation_section_name = allocation.section.name if hasattr(allocation.section, 'name') else f'Section {allocation.section}'
                    raise serializers.ValidationError({
                        'section': f'Selected section ({selected_section_name}) does not match the faculty-subject allocation section ({allocation_section_name}). Please select the matching section.'
                    })

                # Check if selected academic_year matches allocation academic_year
                selected_academic_year = attrs.get('academic_year')
                if selected_academic_year and allocation.academic_year and selected_academic_year != allocation.academic_year:
                    selected_year_name = selected_academic_year.year if hasattr(selected_academic_year, 'year') else f'Year {selected_academic_year}'
                    allocation_year_name = allocation.academic_year.year if hasattr(allocation.academic_year, 'year') else f'Year {allocation.academic_year}'
                    raise serializers.ValidationError({
                        'academic_year': f'Selected academic year ({selected_year_name}) does not match the faculty-subject allocation academic year ({allocation_year_name}). Please select the matching academic year.'
                    })

                # Use section and academic_year from allocation if not explicitly provided
                if not attrs.get('section'):
                    attrs['section'] = allocation.section
                if not attrs.get('academic_year'):
                    attrs['academic_year'] = allocation.academic_year
            except FacultySubjectAllocation.DoesNotExist:
                raise serializers.ValidationError({'faculty_subject_allocation': 'Invalid faculty-subject allocation'})
        else:
            # If not using faculty_subject_allocation, faculty and course_subject must be provided
            if not attrs.get('faculty'):
                raise serializers.ValidationError({'faculty': 'This field is required.'})
            if not attrs.get('course_subject'):
                raise serializers.ValidationError({'course_subject': 'This field is required.'})

        # Create an instance of TimetableEntry without saving it to call full_clean
        instance = TimetableEntry(**attrs)
        # Handle the case of update where instance already exists
        if self.instance:
            for attr, value in attrs.items():
                setattr(self.instance, attr, value)
            instance = self.instance

        try:
            # Exclude created_by from validation since it's set automatically
            instance.full_clean(exclude=['created_by'])
        except serializers.ValidationError as e:
            # Re-raise DRF ValidationErrors as-is
            raise e
        except Exception as e:
            # Convert other exceptions to DRF ValidationError
            # Check if it's a Django ValidationError with message_dict
            import django.core.exceptions
            if isinstance(e, django.core.exceptions.ValidationError):
                if hasattr(e, 'message_dict'):
                    # Convert Django ValidationError with dict to DRF format
                    errors = {}
                    for field, messages in e.message_dict.items():
                        errors[field] = messages
                    raise serializers.ValidationError(errors)
                elif hasattr(e, 'messages'):
                    # Django ValidationError with messages list
                    raise serializers.ValidationError({'__all__': list(e.messages)})
                else:
                    # Simple Django ValidationError
                    raise serializers.ValidationError({'__all__': [str(e)]})
            else:
                # Other exceptions
                raise serializers.ValidationError(str(e))

        return attrs
