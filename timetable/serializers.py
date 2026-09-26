import os

from django.urls import reverse
from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from .models import (
    Classroom, Laboratory, TimeSlot, TimetableColumn, TimetableEntry, TimetableImportBatch
)
from academic.models import CourseSubject, FacultySubjectAllocation
from accounts.models import CustomUser


def validate_import_attachment(value, allowed, label):
    """Shared size/extension gate for bulk-import source attachments."""
    if value is None:
        return value

    ext = os.path.splitext(value.name or '')[1].lower()
    if ext not in allowed:
        allowed_text = ', '.join(sorted(e.lstrip('.') for e in allowed))
        raise serializers.ValidationError(
            f"Unsupported {label} extension '{ext or 'unknown'}'. Allowed: {allowed_text}."
        )

    if value.size > TimetableImportBatch.MAX_ATTACHMENT_BYTES:
        limit_mb = TimetableImportBatch.MAX_ATTACHMENT_BYTES // (1024 * 1024)
        raise serializers.ValidationError(f"{label.capitalize()} size cannot exceed {limit_mb}MB.")

    return value


def validate_import_image(value):
    return validate_import_attachment(
        value, TimetableImportBatch.ALLOWED_IMAGE_EXTENSIONS, 'image'
    )


def validate_import_pdf(value):
    return validate_import_attachment(
        value, TimetableImportBatch.ALLOWED_PDF_EXTENSIONS, 'PDF'
    )


class TimetableImportBatchSerializer(serializers.ModelSerializer):
    """Full import-batch record for the admin import-history list."""

    academic_year_label = serializers.CharField(source='academic_year.year', read_only=True)
    section_names = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    has_image = serializers.BooleanField(read_only=True)
    has_pdf = serializers.BooleanField(read_only=True)
    image_url = serializers.SerializerMethodField()
    pdf_url = serializers.SerializerMethodField()

    class Meta:
        model = TimetableImportBatch
        fields = [
            'id', 'academic_year', 'academic_year_label', 'sections', 'section_names',
            'source_filename', 'has_image', 'has_pdf', 'image_url', 'pdf_url',
            'total_rows', 'created_count', 'skipped_count', 'error_count',
            'created_by', 'created_by_name', 'created_at',
        ]
        read_only_fields = fields

    def get_section_names(self, obj):
        return [section.name for section in obj.sections.all()]

    def get_image_url(self, obj):
        return self._file_url(obj, 'image')

    def get_pdf_url(self, obj):
        return self._file_url(obj, 'pdf')

    @staticmethod
    def _file_url(obj, kind):
        if not getattr(obj, kind):
            return None
        return reverse('timetable-import-batch-file', args=[obj.id, kind])


class TimetableImportAttachmentSerializer(TimetableImportBatchSerializer):
    """Trimmed projection exposed to students/faculty on View Timetable."""

    class Meta(TimetableImportBatchSerializer.Meta):
        fields = [
            'id', 'academic_year_label', 'source_filename', 'created_at',
            'has_image', 'has_pdf', 'image_url', 'pdf_url',
        ]
        read_only_fields = fields

class ClassroomSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Classroom
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'room_number': 'A-101',
                'building': 'Academic Block A',
                'floor': 1,
                'capacity': 60,
                'room_type': 'lecture',
                'has_projector': True,
                'has_ac': True,
                'has_whiteboard': True,
                'is_active': True,
            }
        }

class LaboratorySerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Laboratory
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'lab_code': 'CS-LAB-01',
                'name': 'Computer Science Lab 1',
                'building': 'Science Block',
                'capacity': 30,
                'lab_type': 'Computer Lab',
                'has_systems': True,
                'system_count': 30,
                'is_active': True,
            }
        }

class TimeSlotSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = TimeSlot
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'slot_number': 1,
                'start_time': '09:00:00',
                'end_time': '10:00:00',
                'break_type': 'none',
                'is_active': True,
            }
        }

    def validate(self, data):
        start_time = data.get('start_time', getattr(self.instance, 'start_time', None))
        end_time = data.get('end_time', getattr(self.instance, 'end_time', None))

        if start_time and end_time and start_time >= end_time:
            raise serializers.ValidationError("End time must be after start time.")

        # Duplicate + overlap check within the institution. Breaks are allowed
        # to overlap teaching slots (e.g. lunch covering periods), so they are
        # only checked for exact duplicates via the DB constraint.
        break_type = data.get('break_type', getattr(self.instance, 'break_type', 'none'))
        instance_pk = self.instance.pk if self.instance else None

        if break_type == 'none' and start_time and end_time:
            overlapping = TimeSlot.objects.filter(
                break_type='none',
                start_time__lt=end_time,
                end_time__gt=start_time,
            ).exclude(pk=instance_pk)
            if overlapping.exists():
                conflict = overlapping.first()
                raise serializers.ValidationError(
                    f"This time range overlaps Slot {conflict.slot_number} "
                    f"({conflict.start_time.strftime('%H:%M')}-{conflict.end_time.strftime('%H:%M')})."
                )

        slot_number = data.get('slot_number', getattr(self.instance, 'slot_number', None))
        if slot_number is not None:
            dupe = TimeSlot.objects.filter(slot_number=slot_number).exclude(pk=instance_pk)
            if dupe.exists():
                raise serializers.ValidationError(
                    f"Slot number {slot_number} already exists in this institution."
                )

        # Break slots cannot hold entries - block turning a used slot into a break
        if self.instance is not None:
            new_break_type = data.get('break_type', self.instance.break_type)
            if new_break_type != 'none' and self.instance.break_type == 'none':
                entry_count = TimetableEntry.objects.filter(time_slot=self.instance).count()
                if entry_count:
                    raise serializers.ValidationError(
                        f"Cannot mark this slot as a break: {entry_count} timetable "
                        f"entr{'y' if entry_count == 1 else 'ies'} exist{'s' if entry_count == 1 else ''} here. Delete them first."
                    )

        return data

class TimetableColumnSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimetableColumn
        fields = ['id', 'name', 'day_code', 'column_number', 'is_active']
        read_only_fields = ['day_code', 'column_number']
        swagger_schema_fields = {
            'example': {
                'name': 'Monday',
                'is_active': True,
            }
        }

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
    faculty = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.filter(role__name='faculty', is_active=True), required=False)
    course_subject = serializers.PrimaryKeyRelatedField(queryset=CourseSubject.objects, required=False)

    class Meta(metaclass=LiveExampleMeta):
        model = TimetableEntry
        fields = '__all__'
        read_only_fields = ['institution', 'created_by']
        swagger_schema_fields = {
            'example': {
                'course_year': 1,
                'section': 1,
                'faculty': 5,
                'course_subject': 1,
                'classroom': 1,
                'laboratory': None,
                'day': 'monday',
                'time_slot': 1,
                'academic_year': 1,
                'is_published': False,
                'faculty_subject_allocation': 1,
            }
        }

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
