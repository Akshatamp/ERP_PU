from rest_framework import serializers
from utils.swagger import LiveExampleMeta
from django.db import transaction
from django.core.exceptions import ValidationError
from .models import FeeComponent, FeeStructure, FeeAssignment, FeePayment, Scholarship, StudentScholarship, FeeRefund
from academic.models import AcademicYear, Program
from student.models import Student
import uuid

class FeeComponentSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = FeeComponent
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'name': 'Tuition Fee',
                'code': 'TUITION',
                'fee_type': 'mandatory',
                'description': 'Annual tuition fee for all programs',
                'is_active': True,
            }
        }

    def validate_code(self, value):
        """Validate that the code is unique within the same institution"""
        # Skip validation on updates (only validate on creation)
        if self.instance:
            return value

        # Get current institution from request context
        request = self.context.get('request')
        institution = None
        if request:
            # Try to get institution from the request's user context
            from institution.models import get_current_institution
            institution = get_current_institution()

        # Check if code already exists within the same institution
        queryset = FeeComponent.objects.filter(code=value)
        if institution:
            queryset = queryset.filter(institution=institution)

        if queryset.exists():
            raise serializers.ValidationError(
                f"A fee component with code '{value}' already exists in your institution. Please use a unique code."
            )
        return value

class FeeStructureSerializer(serializers.ModelSerializer):
    component_name = serializers.CharField(source='fee_component.name', read_only=True)
    component_code = serializers.CharField(source='fee_component.code', read_only=True)
    program_code = serializers.CharField(source='program.code', read_only=True)
    program_name = serializers.CharField(source='program.name', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.name', read_only=True)
    year_name = serializers.CharField(source='year_label', read_only=True)
    year_label = serializers.CharField(read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = FeeStructure
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'academic_year': 1,
                'program': 1,
                'year_number': 1,
                'fee_component': 1,
                'amount': '45000.00',
                'due_date': '2026-09-30',
                'is_active': True,
            }
        }

    def validate_due_date(self, value):
        """Reject newly-supplied past due dates.

        Legacy structures can keep their historical past date (it is not
        being changed when the field is absent on PATCH, and unchanged on
        PUT), but any date being set to the past is a mistake.
        """
        if value is None:
            return value
        from django.utils import timezone
        today = timezone.localdate()
        if value < today:
            unchanged = self.instance and self.instance.due_date == value
            if not unchanged:
                raise serializers.ValidationError(
                    "Due date cannot be in the past."
                )
        return value

class FeeAssignmentSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField(read_only=True)
    student_id_display = serializers.CharField(source='student.student_id', read_only=True)
    component_name = serializers.CharField(source='fee_structure.fee_component.name', read_only=True)
    year_number = serializers.IntegerField(source='fee_structure.year_number', read_only=True)
    year_label = serializers.CharField(source='fee_structure.year_label', read_only=True)
    paid_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    remaining_balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    # Make amount fields read-only - they will be calculated from fee_structure
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    original_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    # Auto-populate due_date from fee_structure if not provided
    due_date = serializers.DateField(required=False)

    class Meta(metaclass=LiveExampleMeta):
        model = FeeAssignment
        fields = [
            'id', 'student', 'student_id_display', 'student_name', 'fee_structure', 'component_name',
            'year_number', 'year_label',
            'amount', 'original_amount', 'concession_amount', 'concession_reason',
            'due_date', 'status', 'paid_amount', 'remaining_balance'
        ]
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'student': 1,
                'fee_structure': 1,
                'concession_amount': '5000.00',
                'concession_reason': 'Sports quota concession',
                'due_date': '2026-09-30',
                'status': 'pending',
            }
        }

    def get_student_name(self, obj):
        """Safely get student full name"""
        if obj.student and obj.student.user:
            return obj.student.user.get_full_name()
        return ""

    def validate_concession_amount(self, value):
        """Reject negative concessions; the upper bound is clamped in create/update."""
        if value is not None and value < 0:
            raise serializers.ValidationError("Concession amount cannot be negative.")
        return value

    def get_unique_together_validators(self):
        """Allow re-assignment: create() updates an existing (student, fee_structure)
        row instead of rejecting the duplicate pair."""
        return []

    @staticmethod
    def _clamped_concession(concession_amount, fee_structure):
        """Clamp the concession to the fee structure amount (amount never goes negative)."""
        if concession_amount is None:
            concession_amount = 0
        return min(concession_amount, fee_structure.amount)

    def create(self, validated_data):
        """Create fee assignment with amounts calculated from fee_structure"""
        # Attribute the assignment to the acting user so sent_by/audit is accurate
        request = self.context.get('request')
        if request and getattr(request.user, 'is_authenticated', False):
            validated_data.setdefault('assigned_by', request.user)

        fee_structure = validated_data.get('fee_structure')
        student = validated_data.get('student')
        concession_amount = self._clamped_concession(
            validated_data.get('concession_amount', 0), fee_structure
        )
        validated_data['concession_amount'] = concession_amount

        # Check if assignment already exists
        from .models import FeeAssignment
        existing = FeeAssignment.objects.filter(
            student=student,
            fee_structure=fee_structure
        ).first()

        if existing:
            # Update existing assignment
            original_amount = fee_structure.amount
            final_amount = original_amount - concession_amount

            existing.original_amount = original_amount
            existing.amount = final_amount
            existing.concession_amount = concession_amount
            existing.concession_reason = validated_data.get('concession_reason', '')
            existing.due_date = validated_data.get('due_date', fee_structure.due_date)
            existing.status = 'pending'  # Reset status when reassigned
            existing.save()
            return existing

        # Calculate amounts from fee structure
        original_amount = fee_structure.amount
        final_amount = original_amount - concession_amount

        # Set due_date from fee_structure if not provided
        if 'due_date' not in validated_data or not validated_data['due_date']:
            validated_data['due_date'] = fee_structure.due_date

        validated_data['original_amount'] = original_amount
        validated_data['amount'] = final_amount

        return super().create(validated_data)

    def update(self, instance, validated_data):
        """
        Update a fee assignment, recomputing original/final amounts from the
        (new or existing) fee structure minus the clamped concession.
        Without this override the read-only amount fields were never
        recomputed, so concession edits appeared to do nothing.
        """
        fee_structure = validated_data.get('fee_structure', instance.fee_structure)
        concession_amount = self._clamped_concession(
            validated_data.get('concession_amount', instance.concession_amount),
            fee_structure
        )

        original_amount = fee_structure.amount
        final_amount = original_amount - concession_amount

        instance.fee_structure = fee_structure
        instance.original_amount = original_amount
        instance.amount = final_amount
        instance.concession_amount = concession_amount
        instance.concession_reason = validated_data.get('concession_reason', instance.concession_reason)
        instance.due_date = validated_data.get('due_date', fee_structure.due_date)
        instance.status = 'pending'  # Reset status when reassigned (matches create)
        instance.save()
        return instance

class FeePaymentSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField(read_only=True)
    component_name = serializers.CharField(source='fee_assignment.fee_structure.fee_component.name', read_only=True)

    # Course year (1, 2, ...) the payment belongs to - used by the
    # Year 1 / Year 2 toggle in Fee Collection & Fee Summary payment history
    year_number = serializers.IntegerField(source='fee_assignment.fee_structure.year_number', read_only=True)

    # Student details
    student_first_name = serializers.CharField(source='student.user.first_name', read_only=True)
    student_last_name = serializers.CharField(source='student.user.last_name', read_only=True)
    student_roll_number = serializers.CharField(source='student.roll_number', read_only=True)
    student_student_id = serializers.CharField(source='student.student_id', read_only=True)
    student_program_name = serializers.CharField(source='student.program.name', read_only=True)
    student_year_name = serializers.SerializerMethodField(read_only=True)

    # Assignment details
    assignment_concession_amount = serializers.DecimalField(source='fee_assignment.concession_amount', max_digits=12, decimal_places=2, read_only=True)
    assignment_concession_reason = serializers.CharField(source='fee_assignment.concession_reason', read_only=True, allow_blank=True, allow_null=True)
    assignment_amount = serializers.DecimalField(source='fee_assignment.amount', max_digits=12, decimal_places=2, read_only=True)
    assignment_paid_amount = serializers.SerializerMethodField(read_only=True)
    # Balance on the assignment AS OF this payment - keeps part-payment
    # receipts historically accurate when reprinted later
    balance_after_payment = serializers.SerializerMethodField(read_only=True)

    # For bulk payment support
    payment_components = serializers.ListField(
        child=serializers.DictField(),
        write_only=True,
        required=False,
        allow_empty=False
    )

    class Meta(metaclass=LiveExampleMeta):
        model = FeePayment
        fields = '__all__'
        read_only_fields = ['institution', 'receipt_number', 'collected_by']
        extra_kwargs = {
            'fee_assignment': {'required': False},
            'amount_paid': {'required': False}
        }
        swagger_schema_fields = {
            'example': {
                'student': 1,
                'fee_assignment': 1,
                'amount_paid': '20000.00',
                'payment_mode': 'online',
                'transaction_id': 'UTR123456789',
                'bank_name': 'HDFC Bank',
                'cheque_dd_number': '',
                'status': 'successful',
                'remarks': 'First installment payment',
                'payment_components': [
                    {'fee_assignment': 1, 'amount_paid': '20000.00'}
                ],
            }
        }

    def get_student_year_name(self, obj):
        if obj.student and obj.student.current_year:
            return obj.student.current_year.name
        # Fall back to the fee structure's year label when the student has no
        # current year set (receipts previously showed "-" for these)
        if obj.fee_assignment and obj.fee_assignment.fee_structure:
            return obj.fee_assignment.fee_structure.year_label
        return ""

    def get_balance_after_payment(self, obj):
        """Assignment balance as of this payment (inclusive).

        assignment.amount minus all successful payments on the same
        assignment up to and including this one, ordered by id. The latest
        payment therefore equals remaining_balance, while older part-payment
        receipts keep the balance they had at the time they were issued.
        """
        assignment = obj.fee_assignment
        if not assignment:
            return None
        from django.db.models import Sum
        paid_upto = FeePayment._base_manager.filter(
            fee_assignment=assignment,
            status='successful',
            id__lte=obj.id,
        ).aggregate(total=Sum('amount_paid'))['total'] or 0
        return assignment.amount - paid_upto

    def get_student_name(self, obj):
        """Get student's full name safely"""
        if obj.student and obj.student.user:
            return obj.student.user.get_full_name()
        return ""

    def get_assignment_paid_amount(self, obj):
        from django.db.models import Sum
        paid = obj.fee_assignment.payments.aggregate(total=Sum('amount_paid'))['total'] or 0
        return paid

    def validate_payment_components(self, value):
        """Validate payment_components structure and values"""
        if not value:
            return value

        for component in value:
            if not isinstance(component, dict):
                raise serializers.ValidationError("Each payment component must be a dictionary")

            if 'fee_assignment' not in component:
                raise serializers.ValidationError("Each payment component must have 'fee_assignment' field")

            if 'amount_paid' not in component:
                raise serializers.ValidationError("Each payment component must have 'amount_paid' field")

            # Validate amount_paid is positive
            amount_paid = component.get('amount_paid')
            if amount_paid is not None and float(amount_paid) <= 0:
                raise serializers.ValidationError("Amount paid must be greater than 0")

            # Validate fee_assignment exists
            from .models import FeeAssignment
            try:
                assignment = FeeAssignment.objects.get(id=component['fee_assignment'])
                # Validate amount doesn't exceed remaining balance
                remaining_balance = assignment.amount - assignment.paid_amount
                if float(amount_paid) > remaining_balance:
                    raise serializers.ValidationError(
                        f"Amount paid (₹{amount_paid}) exceeds remaining balance (₹{remaining_balance}) for fee assignment"
                    )
            except FeeAssignment.DoesNotExist:
                raise serializers.ValidationError(f"Fee assignment with ID {component['fee_assignment']} does not exist")

        return value

    def validate(self, data):
        """Validate minimum payment amount.

        Minimum payment is 25% (total / 4) of the PENDING balance for the fee
        year(s) being paid - matching the "Total Due / 4" rule of the Fees
        Collection screen. Because the base is the remaining due (not the
        gross assigned amount), the minimum shrinks with each installment and
        paying off a small final balance always passes. The rule is applied to
        both the bulk payment_components path used by the collection UI and
        the legacy single-assignment path.
        """
        from decimal import Decimal
        from .models import FeeAssignment

        student = data.get('student')
        if not student:
            return data

        payment_components = data.get('payment_components')

        if payment_components:
            total_payment = sum(
                (Decimal(str(comp.get('amount_paid', 0))) for comp in payment_components),
                Decimal('0')
            )
            year_numbers = set(
                FeeAssignment.objects.filter(
                    id__in=[comp['fee_assignment'] for comp in payment_components]
                ).values_list('fee_structure__year_number', flat=True)
            )
        elif data.get('fee_assignment') is not None and data.get('amount_paid') is not None:
            # Legacy single-assignment path: enforce the same per-assignment
            # sanity checks the bulk path applies per component
            assignment = data['fee_assignment']
            amount_paid = data['amount_paid']
            if float(amount_paid) <= 0:
                raise serializers.ValidationError("Amount paid must be greater than 0")
            remaining_balance = assignment.amount - assignment.paid_amount
            if float(amount_paid) > remaining_balance:
                raise serializers.ValidationError(
                    f"Amount paid (₹{amount_paid}) exceeds remaining balance (₹{remaining_balance}) for fee assignment"
                )
            total_payment = Decimal(str(amount_paid))
            year_numbers = {assignment.fee_structure.year_number}
        else:
            return data

        # Pending balance across the student's open assignments for the same
        # fee year(s) the payment targets (open = not paid/waived/refunded)
        open_assignments = FeeAssignment.objects.filter(
            student=student,
            fee_structure__year_number__in=year_numbers
        ).exclude(status__in=['paid', 'waived', 'refunded'])

        total_due = sum((a.remaining_balance for a in open_assignments), Decimal('0'))

        if total_due > 0:
            min_payment = total_due / Decimal('4')
            if total_payment < min_payment:
                years_label = ', '.join(f'Year {y}' for y in sorted(year_numbers))
                raise serializers.ValidationError(
                    f"Minimum payment amount is ₹{min_payment:.2f} (25% of the ₹{total_due:.2f} total due for {years_label})"
                )

        return data

    @transaction.atomic
    def create(self, validated_data):
        # Handle bulk payment (multiple fee components)
        payment_components = validated_data.pop('payment_components', None)
        
        if payment_components:
            # Create multiple payments for each component
            payments = []
            import random
            import time
            from django.utils import timezone
            
            # Handle student - DRF may have already deserialized it to a Student instance
            student = validated_data.get('student')
            from student.models import Student
            if not isinstance(student, Student):
                # If it's an ID, convert to Student instance
                try:
                    student = Student.objects.get(id=student)
                except Student.DoesNotExist:
                    raise serializers.ValidationError(f"Student with ID {student} does not exist")
            
            # Generate a single receipt number for the entire bulk payment
            date_str = timezone.now().strftime('%Y%m%d')
            receipt = None

            # Try to generate a unique receipt number
            for attempt in range(50):
                # Use UUID portion + random for guaranteed uniqueness
                uuid_part = uuid.uuid4().hex[:6].upper()
                random_part = random.randint(1000, 9999)
                receipt = f"REC-{date_str}-{uuid_part}{random_part}"

                from .models import FeePayment
                if not FeePayment.objects.filter(receipt_number=receipt).exists():
                    break

            # Use the same receipt number for all components in this bulk payment
            for i, component in enumerate(payment_components):
                payment_data = validated_data.copy()
                # Convert fee_assignment ID to actual FeeAssignment instance
                fee_assignment_id = component['fee_assignment']
                from .models import FeeAssignment
                payment_data['fee_assignment'] = FeeAssignment.objects.get(id=fee_assignment_id)
                payment_data['amount_paid'] = component['amount_paid']
                payment_data['student'] = student
                payment_data['receipt_number'] = receipt  # Same receipt for all components
                payment = FeePayment.objects.create(**payment_data)
                payments.append(payment)
            
            # Return the first payment (for backward compatibility)
            return payments[0]
        
        # Single payment (legacy behavior) - receipt_number is passed from view
        # Handle student - DRF may have already deserialized it to a Student instance
        student = validated_data.get('student')
        from student.models import Student
        if student and not isinstance(student, Student):
            # If it's an ID, convert to Student instance
            try:
                validated_data['student'] = Student.objects.get(id=student)
            except Student.DoesNotExist:
                raise serializers.ValidationError(f"Student with ID {student} does not exist")
        
        return super().create(validated_data)

class ScholarshipSerializer(serializers.ModelSerializer):
    class Meta(metaclass=LiveExampleMeta):
        model = Scholarship
        fields = '__all__'
        read_only_fields = ['institution']
        swagger_schema_fields = {
            'example': {
                'name': 'State Government Post-Matric Scholarship',
                'code': 'SGPM',
                'scholarship_type': 'government',
                'description': 'Post-matric scholarship for eligible students',
                'concession_percentage': '25.00',
                'fixed_amount': '10000.00',
                'max_amount': '50000.00',
                'eligibility_criteria': 'Family annual income below 2.5 lakh',
                'is_active': True,
                'valid_from': '2026-06-01',
                'valid_till': '2027-03-31',
            }
        }

    def validate_code(self, value):
        """Validate that the code is unique within the same institution"""
        # Skip validation on updates (only validate on creation)
        if self.instance:
            return value

        # Get current institution from request context
        request = self.context.get('request')
        institution = None
        if request:
            # Try to get institution from the request's user context
            from institution.models import get_current_institution
            institution = get_current_institution()

        # Check if code already exists within the same institution
        queryset = Scholarship.objects.filter(code=value)
        if institution:
            queryset = queryset.filter(institution=institution)

        if queryset.exists():
            raise serializers.ValidationError(
                f"A scholarship with code '{value}' already exists in your institution. Please use a unique code."
            )
        return value

class StudentScholarshipSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    scholarship_name = serializers.CharField(source='scholarship.name', read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = StudentScholarship
        fields = '__all__'
        read_only_fields = ['institution', 'approved_by', 'approved_at']
        swagger_schema_fields = {
            'example': {
                'student': 1,
                'scholarship': 1,
                'academic_year': 1,
                'concession_amount': '10000.00',
                'status': 'applied',
                'remarks': 'Applied through the student portal',
            }
        }

class FeeRefundSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.user.full_name', read_only=True)
    student_details = serializers.SerializerMethodField(read_only=True)
    payment_details = serializers.SerializerMethodField(read_only=True)

    class Meta(metaclass=LiveExampleMeta):
        model = FeeRefund
        fields = '__all__'
        read_only_fields = ['institution', 'approved_by', 'approved_at', 'processed_at']
        swagger_schema_fields = {
            'example': {
                'student': 1,
                'fee_payment': 1,
                'refund_amount': '5000.00',
                'reason': 'Course cancelled by the institution',
                'status': 'requested',
                'refund_mode': 'bank_transfer',
                'remarks': 'Refund requested by the accounts department',
            }
        }

    def get_refundable_amount(self, obj):
        """
        Calculate the actual refundable amount considering previous refunds.
        """
        if not obj.fee_payment:
            return 0
        from django.db.models import Sum
        total_refunded = obj.fee_payment.refunds.filter(status__in=['approved', 'processed']).aggregate(
            total=Sum('refund_amount')
        )['total'] or 0
        return obj.fee_payment.amount_paid - total_refunded

    def get_student_details(self, obj):
        student = obj.student
        return {
            'id': student.id,
            'student_id': student.student_id,
            'roll_number': student.roll_number,
            'first_name': student.user.first_name,
            'last_name': student.user.last_name,
        }

    def get_payment_details(self, obj):
        payment = obj.fee_payment
        return {
            'id': payment.id,
            'receipt_number': payment.receipt_number,
            'amount_paid': str(payment.amount_paid),
        }

    def validate(self, data):
        """
        Comprehensive validation for refund requests.
        """
        fee_payment = data.get('fee_payment')
        refund_amount = data.get('refund_amount')
        reason = data.get('reason')

        # Skip validation on updates (only validate on creation)
        if self.instance:
            # Prevent processing refunds that have already been processed
            if self.instance.status in ['processed']:
                raise serializers.ValidationError({
                    'status': 'Cannot modify a processed refund.'
                })
            return data

        # Validate fee_payment exists
        if not fee_payment:
            raise serializers.ValidationError({
                'fee_payment': 'Fee payment is required.'
            })

        # Ensure fee_payment exists in database
        try:
            payment = FeePayment.objects.get(id=fee_payment.id if hasattr(fee_payment, 'id') else fee_payment)
        except (FeePayment.DoesNotExist, TypeError, ValueError):
            raise serializers.ValidationError({
                'fee_payment': 'Invalid fee payment.'
            })

        # Validate payment status - only successful payments can be refunded
        if payment.status != 'successful':
            raise serializers.ValidationError({
                'fee_payment': f'Cannot refund a payment with status "{payment.status}". Only successful payments can be refunded.'
            })

        # Validate refund amount is positive
        if refund_amount is not None and refund_amount <= 0:
            raise serializers.ValidationError({
                'refund_amount': 'Refund amount must be greater than zero.'
            })

        # Calculate total refunded for this payment
        from django.db.models import Sum
        total_refunded = payment.refunds.filter(status__in=['approved', 'processed']).aggregate(
            total=Sum('refund_amount')
        )['total'] or 0

        # Calculate remaining refundable amount
        refundable_balance = payment.amount_paid - total_refunded

        # Prevent refund exceeding refundable amount
        if refund_amount and refund_amount > refundable_balance:
            raise serializers.ValidationError({
                'refund_amount': f'Refund amount (₹{refund_amount}) exceeds refundable balance (₹{refundable_balance}). '
                               f'Payment amount: ₹{payment.amount_paid}, Already refunded: ₹{total_refunded}'
            })

        # Validate reason is provided
        if not reason or not reason.strip():
            raise serializers.ValidationError({
                'reason': 'Reason for refund is required.'
            })

        # Validate minimum refund reason length
        if reason and len(reason.strip()) < 10:
            raise serializers.ValidationError({
                'reason': 'Reason must be at least 10 characters long.'
            })

        # Validate refund mode
        refund_mode = data.get('refund_mode')
        if refund_mode:
            valid_modes = [choice[0] for choice in FeeRefund.MODE_CHOICES]
            if refund_mode not in valid_modes:
                raise serializers.ValidationError({
                    'refund_mode': f'Invalid refund mode. Must be one of: {", ".join(valid_modes)}'
                })

        return data
