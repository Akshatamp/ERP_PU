from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from django.db import transaction
from django.contrib.auth.hashers import make_password
from accounts.models import CustomUser, Role
from academic.models import Department, Program, CourseYear, Section, AcademicYear, CourseSubject
from .models import ParentInfo, Student, StudentAcademicRecord, StudentSubjectRegistration, Document, StudentLeave

class ParentInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ParentInfo
        fields = '__all__'
        read_only_fields = ['institution']

class UserMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ['id', 'email', 'first_name', 'last_name', 'username']

class StudentListSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    user_email = serializers.EmailField(source='user.email', read_only=True)
    first_name = serializers.CharField(source='user.first_name', read_only=True)
    last_name = serializers.CharField(source='user.last_name', read_only=True)
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    program_name = serializers.CharField(source='program.name', read_only=True)
    program_short_name = serializers.CharField(source='program.short_name', read_only=True)
    current_year_name = serializers.CharField(source='current_year.name', read_only=True)
    current_section_name = serializers.CharField(source='current_section.name', read_only=True)
    academic_year_year = serializers.CharField(source='academic_year.year', read_only=True)
    current_percentage = serializers.SerializerMethodField()
    fee_status = serializers.SerializerMethodField()
    pending_fee_amount = serializers.SerializerMethodField()
    is_final_year = serializers.SerializerMethodField()
    detained_status = serializers.SerializerMethodField()

    def get_current_percentage(self, obj):
        from result.models import GradeCard
        gc = GradeCard.objects.filter(student=obj, is_published=True).order_by('-generated_at').first()
        if gc and gc.percentage is not None:
            return float(gc.percentage)
        from student.models import StudentAcademicRecord
        sar = StudentAcademicRecord.objects.filter(student=obj, course_year=obj.current_year).first()
        if sar and sar.percentage is not None:
            return float(sar.percentage)
        return None

    def _get_fee_scope(self, obj):
        """
        Resolve year-scoped fee filtering when the request filters by current_year.

        Returns a dict of FeeAssignment filter kwargs scoped to that course year
        (year_number + program, matching the promotion validation logic), or None
        when no year filter is present (all-years behavior).
        """
        if getattr(self, '_fee_scope_cache', None) is not None:
            return self._fee_scope_cache.get('scope')

        request = self.context.get('request') if self.context else None
        year_id = request.query_params.get('current_year') if request else None

        scope = None
        if year_id:
            from academic.models import CourseYear
            course_year = CourseYear.objects.filter(pk=year_id).first()
            if course_year:
                scope = {
                    'fee_structure__year_number': course_year.year_number,
                    'fee_structure__program': course_year.program
                }

        # Cache per serializer instance (result: None or scope dict)
        self._fee_scope_cache = {'scope': scope}
        return scope

    def get_fee_status(self, obj):
        """Get fee status: 'not_assigned', 'paid', 'partial', or 'pending'"""
        from fees.models import FeeAssignment
        scope = self._get_fee_scope(obj)

        # First check if any assignments exist (optionally year-scoped)
        all_assignments = FeeAssignment.objects.filter(student=obj, **(scope or {}))
        if not all_assignments.exists():
            return 'not_assigned'

        # Check for active/unpaid assignments
        assignments = all_assignments.exclude(status__in=['paid', 'waived', 'refunded'])
        if not assignments.exists():
            return 'paid'
        # Check if any payment has been made
        for assignment in assignments:
            if assignment.paid_amount > 0:
                return 'partial'
        return 'pending'

    def get_pending_fee_amount(self, obj):
        """Get total pending fee amount (year-scoped when a year filter is present)"""
        from fees.models import FeeAssignment
        from django.db.models import Sum
        scope = self._get_fee_scope(obj)
        assignments = FeeAssignment.objects.filter(student=obj, **(scope or {})).exclude(
            status__in=['paid', 'waived', 'refunded']
        )
        total_pending = sum(a.remaining_balance for a in assignments)
        return float(total_pending) if total_pending > 0 else 0

    def get_is_final_year(self, obj):
        """Check if student is in their final year"""
        if obj.current_year and obj.program:
            max_year_number = obj.program.course_years.order_by('-year_number').values_list('year_number', flat=True).first()
            return max_year_number is not None and obj.current_year.year_number >= max_year_number
        return False

    def get_detained_status(self, obj):
        """Check if student is detained based on grade card"""
        from result.models import GradeCard
        if obj.current_year:
            gc = GradeCard.objects.filter(
                student=obj,
                course_year=obj.current_year
            ).first()
            if gc and gc.result_status == 'fail':
                return True
        return False

    class Meta:
        model = Student
        fields = [
            'id', 'student_id', 'roll_number', 'user_email', 'first_name', 'last_name', 'full_name',
            'department', 'department_name', 'program', 'program_name', 'program_short_name',
            'current_year', 'current_year_name', 'current_section', 'current_section_name',
            'academic_year', 'academic_year_year',
            'status', 'admission_type', 'admission_date', 'is_active', 'username',
            'current_percentage', 'fee_status', 'pending_fee_amount', 'is_final_year', 'detained_status'
        ]

class StudentDetailSerializer(serializers.ModelSerializer):
    user = UserMiniSerializer(read_only=True)
    parent_info = ParentInfoSerializer(read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    program_name = serializers.CharField(source='program.name', read_only=True)
    program_short_name = serializers.CharField(source='program.short_name', read_only=True)
    current_year_name = serializers.CharField(source='current_year.name', read_only=True)
    current_section_name = serializers.CharField(source='current_section.name', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)
    has_promotion_record = serializers.SerializerMethodField()
    promotion_record_status = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = '__all__'

    def _active_promotion_status(self, obj):
        from result.models import StudentPromotion
        cache = getattr(self, '_promotion_status_cache', None)
        if cache is None or cache[0] != obj.id:
            cache = (
                obj.id,
                StudentPromotion.objects.filter(student=obj)
                .exclude(status='rejected')
                .values_list('status', flat=True)
                .order_by('-created_at')
                .first()
            )
            self._promotion_status_cache = cache
        return cache[1]

    def get_has_promotion_record(self, obj):
        return self._active_promotion_status(obj) is not None

    def get_promotion_record_status(self, obj):
        return self._active_promotion_status(obj)

class StudentCreateSerializer(serializers.ModelSerializer):
    user_data = serializers.JSONField(write_only=True)
    parent_info_data = serializers.JSONField(required=False, write_only=True)
    elective = serializers.PrimaryKeyRelatedField(
        queryset=CourseSubject.objects.all(), required=False, allow_null=True, write_only=True,
        help_text="Elective language CourseSubject to auto-approve and register"
    )

    class Meta:
        model = Student
        fields = [
            'student_id', 'roll_number', 'department', 'program', 'current_year',
            'current_section', 'admission_date', 'admission_type', 'date_of_birth',
            'gender', 'blood_group', 'category', 'nationality', 'religion',
            'phone', 'address', 'permanent_address', 'emergency_contact_name',
            'emergency_contact_phone', 'photo', 'status', 'academic_year',
            'admission_cycle', 'user_data', 'parent_info_data', 'elective'
        ]
        extra_kwargs = {
            'student_id': {'required': False, 'allow_null': True},
            'date_of_birth': {'required': True}
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Re-evaluate at instantiation time so the institution-aware manager
        # scopes the queryset with the current request's institution context
        # (a queryset bound at class-definition time would be forever empty).
        self.fields['elective'].queryset = CourseSubject.objects.all()

    def validate_elective(self, value):
        if value and not value.is_elective:
            raise serializers.ValidationError("Selected subject is not an elective.")
        return value

    def validate(self, data):
        elective = data.get('elective')
        current_year = data.get('current_year')
        if elective and current_year and elective.course_year != current_year:
            raise serializers.ValidationError(
                {"elective": f"The elective does not belong to the selected year ({current_year})."}
            )
        return data

    def validate_user_data(self, value):
        if 'email' not in value:
            raise serializers.ValidationError("email is required in user_data")
        if 'first_name' not in value:
            raise serializers.ValidationError("first_name is required in user_data")
        if 'last_name' not in value:
            raise serializers.ValidationError("last_name is required in user_data")
        if CustomUser.objects.filter(email=value['email']).exists():
            raise serializers.ValidationError("User with this email already exists")
        return value

    @transaction.atomic
    def create(self, validated_data):
        from institution.models import get_current_institution
        from django.utils import timezone
        user_data = validated_data.pop('user_data')
        parent_info_data = validated_data.pop('parent_info_data', None)
        elective = validated_data.pop('elective', None)

        try:
            student_role = Role.objects.get(name='student')
        except Role.DoesNotExist:
            raise serializers.ValidationError("Student role not found in the system.")

        # Auto-generate username from email if not provided
        if 'username' not in user_data or not user_data.get('username'):
            user_data['username'] = user_data['email']

        # Check if username already exists
        if CustomUser.objects.filter(username=user_data['username']).exists():
            raise serializers.ValidationError("User with this username already exists")

        # Auto-generate password from date_of_birth if not provided
        password = user_data.pop('password', None)
        if not password:
            date_of_birth = validated_data.get('date_of_birth')
            if not date_of_birth:
                raise serializers.ValidationError("date_of_birth is required for password generation")
            # Format: DDMMYYYY (e.g., 15012000 for 15th January 2000)
            password = date_of_birth.strftime('%d%m%Y')

        # Resolve the institution before creating the login account. The
        # account - not just the Student profile - must carry the institution;
        # otherwise institution-scoped lists (e.g. User Management) hide it.
        institution = get_current_institution()
        if not institution:
            from institution.models import Institution
            institution = Institution.objects.first()

        user = CustomUser.objects.create(
            role=student_role,
            institution=institution,
            password=make_password(password),
            **user_data
        )

        # Keep the account phone in sync with the student profile phone so
        # notification delivery (e.g. WhatsApp) can resolve a number even
        # when the account itself was created without an explicit phone.
        student_phone = validated_data.get('phone', '')
        if student_phone and not user.phone:
            user.phone = student_phone
            user.save(update_fields=['phone'])

        parent_info = None
        if parent_info_data:
            # Remove emergency contact fields from parent_info_data as they belong to Student model
            parent_info_data.pop('emergency_contact_name', None)
            parent_info_data.pop('emergency_contact_phone', None)
            parent_info_data['institution'] = institution
            parent_info = ParentInfo.objects.create(**parent_info_data)

        # Set default status as 'enrolled' if not provided
        if 'status' not in validated_data:
            validated_data['status'] = 'enrolled'

        # Validate admission date - should not be in future
        if 'admission_date' in validated_data and validated_data['admission_date']:
            admission_date = validated_data['admission_date']
            if admission_date > timezone.now().date():
                raise serializers.ValidationError("Admission date cannot be in the future.")

        # Validate section capacity
        current_section = validated_data.get('current_section')
        if current_section:
            # Count existing students in this section
            current_count = Student.objects.filter(
                current_section=current_section,
                is_active=True
            ).count()
            if current_count >= current_section.capacity:
                # Find available sections for the same course year
                from academic.models import Section
                available_sections = Section.objects.filter(
                    course_year=current_section.course_year,
                    is_active=True
                ).exclude(id=current_section.id)

                # Check capacity for each section
                has_capacity = False
                for section in available_sections:
                    section_count = Student.objects.filter(
                        current_section=section,
                        is_active=True
                    ).count()
                    if section_count < section.capacity:
                        has_capacity = True
                        break

                if not has_capacity:
                    raise serializers.ValidationError(
                        f"All sections for {current_section.course_year} are at full capacity. "
                        f"Cannot assign more students."
                    )

        # Set institution for student
        validated_data['institution'] = institution
        student = Student.objects.create(
            user=user,
            parent_info=parent_info,
            **validated_data
        )
        
        # Create admission application if admission_cycle is provided
        admission_cycle = validated_data.get('admission_cycle')
        if admission_cycle:
            from admissions.models import AdmissionApplication
            from academic.models import Program
            
            program = validated_data.get('program')
            if program:
                application = AdmissionApplication.objects.create(
                    institution=institution,
                    admission_cycle=admission_cycle,
                    student=student,
                    first_name=user.first_name,
                    last_name=user.last_name,
                    email=user.email,
                    phone=validated_data.get('phone', ''),
                    date_of_birth=validated_data.get('date_of_birth'),
                    gender=validated_data.get('gender'),
                    category=validated_data.get('category', ''),
                    program_preference_1=program,
                    status='enrolled',
                    created_by=validated_data.get('created_by')
                )

        from .services import ensure_student_academic_setup, register_student_subjects
        ensure_student_academic_setup(student)
        register_student_subjects(student, elective_course_subject=elective)

        return student

class StudentUpdateSerializer(serializers.ModelSerializer):
    parent_info = ParentInfoSerializer(required=False)
    user_data = serializers.JSONField(required=False)

    class Meta(metaclass=LiveExampleMeta):
        model = Student
        fields = [
            'student_id',
            'roll_number',
            'department',
            'program',
            'current_year',
            'current_section',
            'academic_year',
            'admission_date',
            'admission_type',
            'date_of_birth',
            'gender',
            'blood_group',
            'category',
            'nationality',
            'religion',
            'phone',
            'address',
            'permanent_address',
            'emergency_contact_name',
            'emergency_contact_phone',
            'photo',
            'status',
            'is_active',
            'parent_info',
            'user_data'
        ]
        swagger_schema_fields = {
            'example': {
                'student_id': 'BCA260001',
                'roll_number': 'BCA260001',
                'department': 1,
                'program': 1,
                'current_year': 1,
                'current_section': 1,
                'academic_year': 1,
                'admission_date': '2026-06-01',
                'admission_type': 'regular',
                'date_of_birth': '2008-05-15',
                'gender': 'male',
                'blood_group': 'O+',
                'category': 'general',
                'nationality': 'Indian',
                'religion': 'Hindu',
                'phone': '9876543210',
                'address': '12 MG Road, Bengaluru',
                'permanent_address': '12 MG Road, Bengaluru',
                'emergency_contact_name': 'Ramesh Kumar',
                'emergency_contact_phone': '9876543211',
                'status': 'active',
                'is_active': True,
                'parent_info': {
                    'father_name': 'Ramesh Kumar',
                    'mother_name': 'Sunita Kumar',
                    'guardian_name': '',
                    'father_occupation': 'Engineer',
                    'mother_occupation': 'Teacher',
                    'father_phone': '9876543211',
                    'mother_phone': '9876543212',
                    'guardian_phone': '',
                    'father_email': 'father@example.com',
                    'annual_income': '1200000.00',
                    'address': '12 MG Road, Bengaluru'
                },
                'user_data': {
                    'first_name': 'Rahul',
                    'last_name': 'Kumar',
                    'email': 'rahul@example.com'
                }
            }
        }

    @transaction.atomic
    def update(self, instance, validated_data):
        parent_info_data = validated_data.pop('parent_info', None)
        user_data = validated_data.pop('user_data', None)
        
        if user_data:
            for key, value in user_data.items():
                setattr(instance.user, key, value)
            instance.user.save()

        if parent_info_data:
            if instance.parent_info:
                for attr, value in parent_info_data.items():
                    setattr(instance.parent_info, attr, value)
                instance.parent_info.save()
            else:
                instance.parent_info = ParentInfo.objects.create(**parent_info_data)
        
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance

class StudentAcademicRecordSerializer(serializers.ModelSerializer):
    student_id_str = serializers.CharField(source='student.student_id', read_only=True)
    year_name = serializers.CharField(source='course_year.name', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = StudentAcademicRecord
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'student': 1,
                'course_year': 1,
                'section': 1,
                'academic_year': 1,
                'total_marks': '850.00',
                'percentage': '85.00',
                'result_status': 'completed',
                'remarks': 'Promoted to next year',
            }
        }

class StudentSubjectRegistrationSerializer(serializers.ModelSerializer):
    subject_code = serializers.CharField(source='course_subject.subject.code', read_only=True)
    subject_name = serializers.CharField(source='course_subject.subject.name', read_only=True)
    credits = serializers.IntegerField(source='course_subject.subject.credit', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)
    original_subject_name = serializers.CharField(source='original_registration.course_subject.subject.name', read_only=True)
    original_academic_year = serializers.CharField(source='original_registration.academic_year.year', read_only=True)

    class Meta:
        model = StudentSubjectRegistration
        fields = '__all__'
        read_only_fields = ['institution']

class StudentSubjectRegistrationManageSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = StudentSubjectRegistration
        fields = ['id', 'student', 'course_subject', 'academic_year', 'status',
                  'is_carry_forward', 'carry_forward_reason']
        read_only_fields = ['institution', 'is_carry_forward', 'carry_forward_reason']
        swagger_schema_fields = {
            'example': {
                'student': 1,
                'course_subject': 1,
                'academic_year': 1,
                'status': 'registered',
            }
        }

    def validate(self, data):
        student = data['student']
        course_subject = data['course_subject']
        academic_year = data.get('academic_year')

        # Skip current year validation for carry-forward subjects
        is_carry_forward = getattr(self.instance, 'is_carry_forward', False) if self.instance else False

        if not is_carry_forward and student.current_year and course_subject.course_year != student.current_year:
            raise serializers.ValidationError(
                f"The subject {course_subject} does not belong to the student's current year ({student.current_year})."
            )
        if course_subject.is_elective and not student.elective_selections.filter(
            chosen_elective_subject=course_subject,
            is_approved=True
        ).exists():
            raise serializers.ValidationError(
                "An elective can only be registered after the student's choice is approved by HOD/Super Admin."
            )
        return data

class DocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(source='verified_by.full_name', read_only=True)
    entity_name = serializers.SerializerMethodField()
    entity_id = serializers.SerializerMethodField()

    class Meta(metaclass=LiveExampleMeta):
        model = Document
        fields = '__all__'
        read_only_fields = ['institution', 'file_size', 'is_verified', 'verified_by', 'verified_at']
        swagger_schema_fields = {
            'example': {
                'doc_for': 'student',
                'student': 1,
                'document_type': 'marksheet',
                'file_name': '10th_marksheet.pdf',
                'remarks': 'Original submitted',
            }
        }

    def get_entity_name(self, obj):
        if obj.student:
            try:
                return f"{obj.student.user.first_name} {obj.student.user.last_name}".strip()
            except:
                return obj.student.student_id or str(obj.student.id)
        elif obj.employee:
            try:
                return f"{obj.employee.first_name} {obj.employee.last_name}".strip()
            except:
                return str(obj.employee.id)
        return None

    def get_entity_id(self, obj):
        if obj.student:
            return obj.student.student_id or str(obj.student.id)
        elif obj.employee:
            # For employees, return the employee_id if available
            return getattr(obj.employee, 'employee_id', str(obj.employee.id))
        return None

class DocumentUploadSerializer(serializers.ModelSerializer):
    custom_document_type = serializers.CharField(required=False, allow_blank=True, max_length=100)

    class Meta(metaclass=LiveExampleMeta):
        model = Document
        fields = ['doc_for', 'student', 'employee', 'document_type', 'custom_document_type', 'file', 'file_name', 'remarks']
        swagger_schema_fields = {
            'example': {
                'doc_for': 'student',
                'student': 1,
                'document_type': 'marksheet',
                'file_name': '10th_marksheet.pdf',
                'remarks': 'Original submitted',
            }
        }

    def validate(self, data):
        doc_for = data.get('doc_for')
        student = data.get('student')
        employee = data.get('employee')

        if doc_for == 'student' and not student:
            raise serializers.ValidationError({'student': 'Student ID is required when doc_for is student'})
        if doc_for == 'employee' and not employee:
            raise serializers.ValidationError({'employee': 'Employee ID is required when doc_for is employee'})

        return data

    def validate_file(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("File size cannot exceed 5MB")

        ext = value.name.split('.')[-1].lower()
        if ext not in ['pdf', 'jpg', 'jpeg', 'png']:
            raise serializers.ValidationError("Unsupported file extension. Only pdf, jpg, jpeg, png are allowed.")

        return value

    def create(self, validated_data):
        custom_document_type = validated_data.pop('custom_document_type', None)
        file_obj = validated_data.get('file')
        if file_obj:
            validated_data['file_size'] = round(file_obj.size / 1024, 2)
            if not validated_data.get('file_name'):
                validated_data['file_name'] = file_obj.name

        # If document_type is 'other' and custom_document_type is provided, use it as the document_type
        document_type = validated_data.get('document_type')
        if document_type == 'other' and custom_document_type:
            validated_data['document_type'] = custom_document_type

        return super().create(validated_data)


class StudentLeaveSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_id_str = serializers.CharField(source='student.student_id', read_only=True)
    section_name = serializers.CharField(source='student.current_section.name', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = StudentLeave
        fields = '__all__'
        read_only_fields = ['institution', 'student', 'total_days', 'status', 'approved_by', 'approved_at', 'applied_at', 'updated_at']
        swagger_schema_fields = {
            'example': {
                'leave_type': 'sick',
                'from_date': '2026-08-20',
                'to_date': '2026-08-21',
                'reason': 'Fever and cold',
                'contact_number': '9876543210',
                'address_during_leave': '12 MG Road, Bengaluru',
            }
        }

    def validate(self, data):
        if data['from_date'] > data['to_date']:
            raise serializers.ValidationError({"to_date": "To date must be on or after from date"})
        return data

    def create(self, validated_data):
        validated_data['student'] = self.context['request'].user.student_profile
        return super().create(validated_data)


class StudentAdmissionCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(required=True, min_length=20, help_text="Detailed reason for cancellation (min 20 characters)")
    refund_mode = serializers.ChoiceField(choices=[
        ('bank_transfer', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('cash', 'Cash')
    ], required=True, help_text="Preferred refund mode")
    bank_details = serializers.JSONField(required=False, help_text="Bank account details for refund transfer")
    auto_refund_fees = serializers.BooleanField(default=True, help_text="Automatically create refund requests for all paid fees")
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=500)

    def validate_reason(self, value):
        if not value or len(value.strip()) < 20:
            raise serializers.ValidationError("Cancellation reason must be at least 20 characters long.")
        return value

    def validate_bank_details(self, value):
        if value and isinstance(value, dict):
            required_fields = ['account_number', 'ifsc_code', 'account_holder_name']
            missing_fields = [field for field in required_fields if not value.get(field)]
            if missing_fields:
                raise serializers.ValidationError(f"Bank details missing required fields: {', '.join(missing_fields)}")
        return value

    def validate(self, data):
        if data.get('refund_mode') == 'bank_transfer' and not data.get('bank_details'):
            raise serializers.ValidationError({
                'bank_details': 'Bank details are required when refund mode is bank_transfer.'
            })
        return data