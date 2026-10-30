from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from django.db import transaction
from .models import AdmissionCycle, AdmissionApplication, AdmissionDocument, MeritList
from academic.models import AcademicYear, Program, CourseSubject
from accounts.models import CustomUser


class AdmissionCycleListSerializer(serializers.ModelSerializer):
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)
    program_name = serializers.CharField(source='program.name', read_only=True)
    program_short_name = serializers.CharField(source='program.short_name', read_only=True)
    available_seats = serializers.ReadOnlyField()
    applications_count = serializers.SerializerMethodField()

    class Meta:
        model = AdmissionCycle
        fields = [
            'id', 'name', 'academic_year', 'academic_year_name', 'program', 'program_name',
            'program_short_name', 'start_date', 'end_date', 'status', 'total_seats',
            'reserved_seats', 'available_seats', 'applications_count', 'created_at'
        ]

    def get_applications_count(self, obj):
        return obj.applications.count()


class AdmissionCycleDetailSerializer(serializers.ModelSerializer):
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)
    program_details = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)
    available_seats = serializers.ReadOnlyField()

    class Meta:
        model = AdmissionCycle
        fields = '__all__'

    def get_program_details(self, obj):
        return {
            'id': obj.program.id,
            'name': obj.program.name,
            'short_name': obj.program.short_name,
            'code': obj.program.code
        }


class AdmissionCycleCreateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = AdmissionCycle
        fields = [
            'name', 'academic_year', 'program', 'start_date', 'end_date',
            'status', 'total_seats', 'reserved_seats'
        ]
        swagger_schema_fields = {
            'example': {
                'name': 'BCA Admissions 2026-27',
                'academic_year': 1,
                'program': 1,
                'start_date': '2026-04-01',
                'end_date': '2026-06-30',
                'status': 'active',
                'total_seats': 120,
                'reserved_seats': 30,
            }
        }

    def validate(self, data):
        if data['start_date'] > data['end_date']:
            raise serializers.ValidationError("Start date cannot be after end date.")
        if data['reserved_seats'] > data['total_seats']:
            raise serializers.ValidationError("Reserved seats cannot exceed total seats.")

        from institution.models import Institution, get_current_institution
        institution = get_current_institution() or Institution.objects.first()
        duplicate = AdmissionCycle.objects.filter(
            institution=institution,
            name=data['name'],
            program=data['program'],
            academic_year=data['academic_year'],
        )
        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError(
                "An admission cycle with this name, program and academic year "
                "already exists in this institution."
            )
        return data

    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class AdmissionApplicationListSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    cycle_name = serializers.CharField(source='admission_cycle.name', read_only=True)
    program_preference_1_name = serializers.CharField(source='program_preference_1.name', read_only=True)
    program_preference_2_name = serializers.CharField(source='program_preference_2.name', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    documents_count = serializers.SerializerMethodField()
    elective_subjects = serializers.SerializerMethodField()

    class Meta:
        model = AdmissionApplication
        fields = [
            'id', 'application_number', 'full_name', 'cycle_name', 'email', 'phone',
            'category', 'category_display', 'status', 'status_display', 'merit_score',
            'program_preference_1_name', 'program_preference_2_name',
            'elective_subjects', 'created_at', 'documents_count'
        ]

    def get_elective_subjects(self, obj):
        subjects = obj.chosen_elective_subjects.all()
        return [{'id': s.id, 'name': s.subject.name, 'code': s.subject.code} for s in subjects]

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_documents_count(self, obj):
        return obj.documents.count()


class AdmissionApplicationDetailSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    admission_cycle_details = AdmissionCycleListSerializer(source='admission_cycle', read_only=True)
    program_preference_1_details = serializers.SerializerMethodField()
    program_preference_2_details = serializers.SerializerMethodField()
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True)
    documents = serializers.SerializerMethodField()

    class Meta:
        model = AdmissionApplication
        fields = '__all__'

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_program_preference_1_details(self, obj):
        return {
            'id': obj.program_preference_1.id,
            'name': obj.program_preference_1.name,
            'short_name': obj.program_preference_1.short_name
        }

    def get_program_preference_2_details(self, obj):
        if obj.program_preference_2:
            return {
                'id': obj.program_preference_2.id,
                'name': obj.program_preference_2.name,
                'short_name': obj.program_preference_2.short_name
            }
        return None

    def get_documents(self, obj):
        return AdmissionDocumentSerializer(obj.documents.all(), many=True).data


class DynamicInstitutionAwarePrimaryKeyRelatedField(serializers.PrimaryKeyRelatedField):
    """PrimaryKeyRelatedField that respects dynamic institution context."""
    def get_queryset(self):
        # Get the queryset dynamically when needed (not at __init__ time)
        from academic.models import CourseSubject
        queryset = CourseSubject.objects.filter(is_elective=True)
        # The InstitutionAwareManager will automatically filter by current institution
        return queryset.select_related('subject', 'course_year__program')


class AdmissionApplicationCreateSerializer(serializers.ModelSerializer):
    category = serializers.CharField(max_length=50, required=True)
    chosen_elective_subjects = DynamicInstitutionAwarePrimaryKeyRelatedField(
        many=True,
        required=True,
        allow_empty=False,
        error_messages={'required': 'Please select an elective language.'}
    )

    class Meta(metaclass=LiveExampleMeta):
        model = AdmissionApplication
        fields = [
            'admission_cycle', 'first_name', 'middle_name', 'last_name', 'email',
            'phone', 'date_of_birth', 'gender', 'category', 'program_preference_1',
            'program_preference_2', 'chosen_elective_subjects', 'previous_school',
            'previous_board', 'previous_qualification', 'previous_percentage', 'remarks'
        ]
        swagger_schema_fields = {
            'example': {
                'admission_cycle': 1,
                'first_name': 'Rahul',
                'middle_name': '',
                'last_name': 'Kumar',
                'email': 'rahul.kumar@example.com',
                'phone': '9876543210',
                'date_of_birth': '2008-05-15',
                'gender': 'male',
                'category': 'general',
                'program_preference_1': 1,
                'program_preference_2': 2,
                'chosen_elective_subjects': [5],
                'previous_school': 'St. Joseph School, Bengaluru',
                'previous_board': 'CBSE',
                'previous_qualification': 'SSLC',
                'previous_percentage': '85.50',
                'remarks': '',
            }
        }

    def validate_admission_cycle(self, value):
        if value.status not in ['upcoming', 'active']:
            raise serializers.ValidationError("Applications can only be submitted for active or upcoming cycles.")
        return value

    def validate_chosen_elective_subjects(self, value):
        for subject in value:
            if not subject.is_elective:
                raise serializers.ValidationError("The selected subject is not an optional language elective.")
        return value

    def validate_previous_percentage(self, value):
        """Validate that previous percentage meets the 35% eligibility minimum"""
        if value is not None:
            if value < 35 or value > 100:
                raise serializers.ValidationError("Previous percentage must be between 35 and 100 (minimum 35% required).")
        return value

    def validate(self, data):
        """Check for duplicate applications and include warning if found."""
        from .models import AdmissionApplication

        # Skip duplicate validation for bulk imports (admin-controlled operation)
        request = self.context.get('request')
        is_import = getattr(request, 'is_import', False) if request else False
        if is_import:
            # Initialize empty duplicate list for imports
            self._duplicate_applications = []
            return data

        # Get admission_cycle from data or instance
        admission_cycle = data.get('admission_cycle')
        if not admission_cycle and self.instance:
            admission_cycle = self.instance.admission_cycle

        # Only check duplicates if we have admission_cycle and the required fields
        if admission_cycle and all(field in data for field in ['email', 'phone', 'date_of_birth', 'first_name', 'last_name']):
            email = data.get('email', '').lower().strip()
            phone = data.get('phone', '').strip()
            date_of_birth = data.get('date_of_birth')
            first_name = data.get('first_name', '').strip().lower()
            last_name = data.get('last_name', '').strip().lower()

            # Check for duplicates in the same admission cycle
            # Match on email + phone + DOB (primary identifiers)
            # Or name + DOB + phone (in case email is shared among siblings)
            duplicates = AdmissionApplication.objects.filter(
                admission_cycle=admission_cycle,
                email__iexact=email,
                phone=phone,
                date_of_birth=date_of_birth
            ).exclude(
                status__in=['rejected', 'cancelled']
            )

            # Exclude current instance if updating
            if self.instance:
                duplicates = duplicates.exclude(id=self.instance.id)

            if duplicates.exists():
                # Store duplicate information as a warning (don't raise error)
                self._duplicate_applications = list(duplicates)
            else:
                # Check for name + DOB + phone match (for shared email scenarios)
                name_duplicates = AdmissionApplication.objects.filter(
                    admission_cycle=admission_cycle,
                    first_name__iexact=first_name,
                    last_name__iexact=last_name,
                    date_of_birth=date_of_birth,
                    phone=phone
                ).exclude(
                    status__in=['rejected', 'cancelled']
                )

                if self.instance:
                    name_duplicates = name_duplicates.exclude(id=self.instance.id)

                if name_duplicates.exists():
                    self._duplicate_applications = list(name_duplicates)
                else:
                    self._duplicate_applications = []
        else:
            self._duplicate_applications = []

        # Additional check: if status is being set to 'enrolled', check for enrolled duplicates
        if 'status' in data and data['status'] == 'enrolled':
            # Get values from data or instance
            check_email = data.get('email', self.instance.email if self.instance else None)
            check_phone = data.get('phone', self.instance.phone if self.instance else None)
            check_dob = data.get('date_of_birth', self.instance.date_of_birth if self.instance else None)
            check_cycle = data.get('admission_cycle', self.instance.admission_cycle if self.instance else None)

            if all([check_email, check_phone, check_dob, check_cycle]):
                enrolled_duplicates = AdmissionApplication.objects.filter(
                    admission_cycle=check_cycle,
                    email__iexact=check_email,
                    phone=check_phone,
                    date_of_birth=check_dob,
                    status='enrolled'
                )

                if self.instance:
                    enrolled_duplicates = enrolled_duplicates.exclude(id=self.instance.id)

                if enrolled_duplicates.exists():
                    duplicate_apps = enrolled_duplicates.values_list('application_number', flat=True)
                    raise serializers.ValidationError(
                        f"Cannot enroll - the same person already has enrolled application(s) "
                        f"in this cycle: {', '.join(duplicate_apps)}. "
                        f"Please cancel the existing enrollment first."
                    )

        return data

    def create(self, validated_data):
        from django.core.exceptions import ValidationError as DjangoValidationError

        # Extract ManyToMany fields before creating the instance
        elective_subjects = validated_data.pop('chosen_elective_subjects', [])

        user = self.context['request'].user
        validated_data['created_by'] = user if user.is_authenticated else None

        try:
            # Create the application without the ManyToMany field
            application = AdmissionApplication.objects.create(**validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict)

        # Set the ManyToMany field after the object is created
        if elective_subjects:
            application.chosen_elective_subjects.set(elective_subjects)

        return application


class AdmissionApplicationUpdateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = AdmissionApplication
        fields = [
            'status', 'merit_score', 'remarks'
        ]
        swagger_schema_fields = {
            'example': {
                'status': 'shortlisted',
                'merit_score': '92.5000',
                'remarks': 'Shortlisted based on merit',
            }
        }

    def validate_status(self, value):
        """
        Validate status transitions to ensure proper workflow.
        Only allow valid state transitions.
        """
        # Get the current status from the instance
        if not self.instance:
            return value

        current_status = self.instance.status

        # Define valid transitions
        valid_transitions = {
            'applied': ['shortlisted', 'rejected', 'cancelled'],
            'shortlisted': ['offered', 'waitlisted', 'rejected'],
            'waitlisted': ['offered', 'rejected'],
            'offered': ['accepted', 'rejected'],
            'accepted': ['enrolled', 'rejected', 'cancelled'],
            'rejected': [],
            'cancelled': [],
            'enrolled': [],
        }

        # If status hasn't changed, allow it
        if current_status == value:
            return value

        # Check if the transition is valid
        allowed_statuses = valid_transitions.get(current_status, [])
        if value not in allowed_statuses:
            raise serializers.ValidationError(
                f"Cannot transition from '{current_status}' to '{value}'. "
                f"Valid transitions from '{current_status}' are: {', '.join(allowed_statuses) or 'None'}"
            )

        return value


class AdmissionDocumentSerializer(serializers.ModelSerializer):
    document_type_display = serializers.CharField(source='get_document_type_display', read_only=True)
    verified_by_name = serializers.CharField(source='verified_by.full_name', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = AdmissionDocument
        fields = [
            'id', 'document_type', 'document_type_display', 'file', 'file_name',
            'file_size', 'is_verified', 'verified_by', 'verified_by_name',
            'verified_at', 'remarks', 'uploaded_at'
        ]
        read_only_fields = ['file_size', 'is_verified', 'verified_by', 'verified_at']
        swagger_schema_fields = {
            'example': {
                'document_type': 'sslc_marksheet',
                'file_name': 'sslc_marksheet.pdf',
                'remarks': 'Original submitted',
            }
        }


class AdmissionDocumentUploadSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = AdmissionDocument
        fields = ['application', 'document_type', 'file', 'file_name', 'remarks']
        swagger_schema_fields = {
            'example': {
                'application': 1,
                'document_type': 'sslc_marksheet',
                'file_name': 'sslc_marksheet.pdf',
                'remarks': 'Original submitted',
            }
        }

    def validate_file(self, value):
        # Max 5MB
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("File size cannot exceed 5MB")

        # File type validation
        ext = value.name.split('.')[-1].lower()
        if ext not in ['pdf', 'jpg', 'jpeg', 'png']:
            raise serializers.ValidationError("Unsupported file extension. Only pdf, jpg, jpeg, png are allowed.")

        return value

    def create(self, validated_data):
        file_obj = validated_data.get('file')
        if file_obj:
            validated_data['file_size'] = round(file_obj.size / 1024, 2)  # Store in KB
            if not validated_data.get('file_name'):
                validated_data['file_name'] = file_obj.name
        return super().create(validated_data)


class MeritListSerializer(serializers.ModelSerializer):
    application_number = serializers.CharField(source='application.application_number', read_only=True)
    applicant_name = serializers.SerializerMethodField()
    applicant_category = serializers.CharField(source='application.category', read_only=True)
    applicant_score = serializers.DecimalField(source='application.merit_score', max_digits=10, decimal_places=4,
                                                  read_only=True)

    class Meta:
        model = MeritList
        fields = [
            'id', 'rank', 'category_rank', 'application_number', 'applicant_name',
            'applicant_category', 'applicant_score', 'created_at'
        ]

    def get_applicant_name(self, obj):
        return obj.application.get_full_name()


class GenerateMeritListSerializer(serializers.Serializer):
    """Serializer for generating merit list request"""
    cycle_id = serializers.IntegerField()

    class Meta:
        swagger_schema_fields = {
            'example': {
                'cycle_id': 1,
            }
        }

    def validate_cycle_id(self, value):
        if not AdmissionCycle.objects.filter(id=value).exists():
            raise serializers.ValidationError("Admission cycle not found.")
        return value


class UpdateApplicationStatusSerializer(serializers.Serializer):
    """Serializer for bulk updating application status"""
    application_ids = serializers.ListField(child=serializers.IntegerField())
    new_status = serializers.ChoiceField(choices=AdmissionApplication.STATUS_CHOICES)
    remarks = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        swagger_schema_fields = {
            'example': {
                'application_ids': [1, 2, 3],
                'new_status': 'shortlisted',
                'remarks': 'Shortlisted based on merit',
            }
        }

    def validate_application_ids(self, value):
        if not value:
            raise serializers.ValidationError("At least one application ID must be provided.")
        existing_ids = AdmissionApplication.objects.filter(id__in=value).values_list('id', flat=True)
        missing_ids = set(value) - set(existing_ids)
        if missing_ids:
            raise serializers.ValidationError(f"Applications not found: {missing_ids}")
        return value


class AdmissionCycleUpdateSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = AdmissionCycle
        fields = ['name', 'start_date', 'end_date', 'status', 'total_seats', 'reserved_seats']

    def validate(self, data):
        if 'start_date' in data and 'end_date' in data and data['start_date'] > data['end_date']:
            raise serializers.ValidationError("Start date cannot be after end date.")
        if 'reserved_seats' in data and 'total_seats' in data and data['reserved_seats'] > data['total_seats']:
            raise serializers.ValidationError("Reserved seats cannot exceed total seats.")

        # Duplicate check across (institution, program, academic_year, name),
        # resolving fields not present in the payload from the instance.
        from institution.models import Institution, get_current_institution
        name = data.get('name', self.instance.name)
        program = data.get('program', self.instance.program)
        academic_year = data.get('academic_year', self.instance.academic_year)
        institution = self.instance.institution or get_current_institution() or Institution.objects.first()

        duplicate = AdmissionCycle.objects.filter(
            institution=institution,
            name=name,
            program=program,
            academic_year=academic_year,
        ).exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError(
                "An admission cycle with this name, program and academic year "
                "already exists in this institution."
            )
        return data

    def update(self, instance, validated_data):
        """
        Surface AdmissionCycle.clean() violations (e.g. total seats below the
        allocated Year-1 section capacity) as a 400 instead of a 500.
        """
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            return super().update(instance, validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict)
