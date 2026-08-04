from rest_framework import serializers
from django.db import transaction
from .models import (
    Designation, Employee, Recruitment, LeaveType, LeaveBalance,
    LeaveApplication, LeaveApprovalChain, EmployeeDocument, EmployeeResignation,
    ClearanceCertificate, FinalSettlement, PerformanceCycle, PerformanceReview,
    SalaryComponent, SalaryStructure, Payroll, Payslip
)
from accounts.models import CustomUser
from accounts.serializers import UserListSerializer

class DesignationSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True, allow_null=True)

    class Meta:
        model = Designation
        fields = '__all__'
        read_only_fields = ['institution']
        validators = []  # Remove default validators to use custom validation

    def validate(self, attrs):
        # Handle code uniqueness manually for better control
        code = attrs.get('code')
        instance = self.instance

        if code:
            queryset = Designation.objects.filter(code=code)
            if instance:
                queryset = queryset.exclude(id=instance.id)
            if queryset.exists():
                raise serializers.ValidationError({'code': ['A designation with this code already exists.']})
        return attrs

class EmployeeSerializer(serializers.ModelSerializer):
    user_details = UserListSerializer(source="user", read_only=True)

    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    user = serializers.IntegerField(required=False, allow_null=True, write_only=True)
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    employee_id = serializers.CharField(required=False)

    department_name = serializers.CharField(source="department.name", read_only=True, default='General')
    designation_name = serializers.CharField(source="designation.title", read_only=True)
    role_name = serializers.CharField(source="user.role.display_name", read_only=True)

    photo = serializers.ImageField(read_only=True)

    class Meta:
        model = Employee
        fields = "__all__"
        read_only_fields = ['institution']
        validators = []  # Remove default validators to use custom validation

    def validate(self, attrs):
        # Handle employee_id uniqueness manually for better control
        employee_id = attrs.get('employee_id')
        instance = self.instance

        if employee_id:
            queryset = Employee.objects.filter(employee_id=employee_id)
            if instance:
                queryset = queryset.exclude(id=instance.id)
            if queryset.exists():
                raise serializers.ValidationError({'employee_id': ['An employee with this ID already exists.']})
        return attrs

    def create(self, validated_data):
        # Remove fields that don't belong to Employee model
        validated_data.pop('first_name', None)
        validated_data.pop('last_name', None)
        return super().create(validated_data)

class PayrollEmployeeSerializer(serializers.ModelSerializer):
    """Lightweight serializer for employee details in payroll - no complex filtering"""
    employee_id = serializers.CharField(read_only=True)
    user_details = serializers.SerializerMethodField()
    department_name = serializers.CharField(source='department.name', read_only=True, allow_null=True)
    designation_name = serializers.CharField(source='designation.title', read_only=True, allow_null=True)
    pan_number = serializers.CharField(read_only=True, allow_null=True)
    bank_account = serializers.CharField(read_only=True, allow_null=True)

    class Meta:
        model = Employee
        fields = ['id', 'employee_id', 'user_details', 'department_name', 'designation_name', 'pan_number', 'bank_account']

    def get_user_details(self, obj):
        try:
            if obj.user:
                return {
                    'first_name': obj.user.first_name or '',
                    'last_name': obj.user.last_name or '',
                    'full_name': obj.user.get_full_name() or '',
                    'email': obj.user.email or ''
                }
        except Exception:
            pass
        return {
            'first_name': '',
            'last_name': '',
            'full_name': '',
            'email': ''
        }

class RecruitmentSerializer(serializers.ModelSerializer):
    designation_title = serializers.CharField(source='designation.title', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = Recruitment
        fields = '__all__'
        read_only_fields = ['institution', 'created_by', 'created_at', 'updated_at']

class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = '__all__'
        read_only_fields = ['institution']
        validators = []  # Remove default validators to use custom validation

    def validate(self, attrs):
        code = attrs.get('code')
        instance = self.instance
        if code:
            queryset = LeaveType.objects.filter(code=code)
            if instance:
                queryset = queryset.exclude(id=instance.id)
            if queryset.exists():
                raise serializers.ValidationError({'code': ['A leave type with this code already exists.']})
        return attrs

class LeaveBalanceSerializer(serializers.ModelSerializer):
    leave_type_name = serializers.CharField(source='leave_type.name', read_only=True)
    leave_type_code = serializers.CharField(source='leave_type.code', read_only=True)

    class Meta:
        model = LeaveBalance
        fields = '__all__'
        read_only_fields = ['institution', 'balance_days']

class LeaveApplicationSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.full_name', read_only=True)
    leave_type_name = serializers.CharField(source='leave_type.name', read_only=True)
    department_name = serializers.CharField(source='employee.department.name', read_only=True, default='General')
    designation_name = serializers.CharField(source='employee.designation.title', read_only=True)
    employee_details = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = LeaveApplication
        fields = '__all__'
        read_only_fields = ['institution', 'employee', 'approved_by', 'approved_at', 'status', 'applied_at']

    def get_employee_details(self, obj):
        if obj.employee:
            return {
                'id': obj.employee.id,
                'employee_id': obj.employee.employee_id,
                'department': obj.employee.department.name if obj.employee.department else 'General',
                'department_id': obj.employee.department.id if obj.employee.department else None,
                'designation': obj.employee.designation.title if obj.employee.designation else None,
                'user_details': {
                    'id': obj.employee.user.id,
                    'username': obj.employee.user.username,
                    'first_name': obj.employee.user.first_name,
                    'last_name': obj.employee.user.last_name,
                    'email': obj.employee.user.email,
                    'full_name': obj.employee.user.get_full_name(),
                }
            }
        return None

class SalaryComponentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalaryComponent
        fields = '__all__'
        read_only_fields = ['institution']
        validators = []  # Remove default validators to use custom validation

    def validate(self, attrs):
        code = attrs.get('code')
        instance = self.instance
        if code:
            queryset = SalaryComponent.objects.filter(code=code)
            if instance:
                queryset = queryset.exclude(id=instance.id)
            if queryset.exists():
                raise serializers.ValidationError({'code': ['A salary component with this code already exists.']})
        return attrs

class SalaryStructureSerializer(serializers.ModelSerializer):
    designation_name = serializers.CharField(source='designation.title', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)

    class Meta:
        model = SalaryStructure
        fields = '__all__'
        read_only_fields = ['institution', 'total_earnings', 'total_deductions', 'net_salary']

class PayrollSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.full_name', read_only=True)
    employee_id_val = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_details = PayrollEmployeeSerializer(source='employee', read_only=True)

    class Meta:
        model = Payroll
        fields = '__all__'
        read_only_fields = ['institution', 'processed_by', 'processed_at']

class PayslipSerializer(serializers.ModelSerializer):
    employee_details = serializers.SerializerMethodField()
    earnings = serializers.SerializerMethodField()
    deductions = serializers.SerializerMethodField()
    month = serializers.SerializerMethodField()
    year = serializers.SerializerMethodField()
    basic_pay = serializers.SerializerMethodField()
    net_salary = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = Payslip
        fields = '__all__'
        read_only_fields = ['institution', 'payslip_number', 'generated_at']

    def get_employee_details(self, obj):
        if obj.payroll and obj.payroll.employee:
            emp = obj.payroll.employee
            return {
                'id': emp.id,
                'employee_id': emp.employee_id,
                'full_name': emp.user.get_full_name() if emp.user else '',
                'email': emp.user.email if emp.user else '',
                'department': emp.department.name if emp.department else 'General',
                'department_name': emp.department.name if emp.department else 'General',
                'designation': emp.designation.title if emp.designation else None,
                'designation_name': emp.designation.title if emp.designation else None,
                'pan_number': emp.pan_number if emp.pan_number else None,
                'bank_account': emp.bank_account_number if emp.bank_account_number else None,
                'bank_ifsc': emp.bank_ifsc if emp.bank_ifsc else None,
            }
        return None

    def get_earnings(self, obj):
        return obj.payroll.earnings if obj.payroll else {}

    def get_deductions(self, obj):
        return obj.payroll.deductions if obj.payroll else {}

    def get_month(self, obj):
        return obj.payroll.month if obj.payroll else None

    def get_year(self, obj):
        return obj.payroll.year if obj.payroll else None

    def get_basic_pay(self, obj):
        return obj.payroll.basic_pay if obj.payroll else None

    def get_net_salary(self, obj):
        return obj.payroll.net_salary if obj.payroll else None

    def get_status(self, obj):
        return obj.payroll.status if obj.payroll else None

class PerformanceCycleSerializer(serializers.ModelSerializer):
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)

    class Meta:
        model = PerformanceCycle
        fields = ['id', 'name', 'academic_year', 'academic_year_name', 'start_date', 'end_date', 'is_active', 'created_at']
        read_only_fields = ['institution', 'created_at']

class PerformanceReviewSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    cycle_name = serializers.CharField(source='cycle.name', read_only=True)
    reviewer_name = serializers.CharField(source='reviewer.get_full_name', read_only=True)

    class Meta:
        model = PerformanceReview
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'cycle', 'cycle_name',
                  'reviewer', 'reviewer_name', 'rating', 'strengths', 'areas_for_improvement',
                  'comments', 'goals_for_next_period', 'status', 'created_at', 'updated_at']
        read_only_fields = ['institution', 'created_at', 'updated_at']

class EmployeeDocumentSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    verified_by_name = serializers.CharField(source='verified_by.get_full_name', read_only=True)

    class Meta:
        model = EmployeeDocument
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'document_type',
                  'file', 'file_name', 'file_size', 'is_verified', 'verified_by',
                  'verified_by_name', 'verified_at', 'remarks', 'uploaded_at']
        read_only_fields = ['institution', 'uploaded_at', 'verified_at']


class EmployeeResignationSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True)

    class Meta:
        model = EmployeeResignation
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'notice_date',
                  'resignation_date', 'reason', 'status', 'approved_by',
                  'approved_by_name', 'approved_at', 'rejection_reason', 'created_at', 'updated_at']
        read_only_fields = ['institution', 'created_at', 'updated_at', 'approved_at']


class ClearanceCertificateSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    cleared_by_name = serializers.CharField(source='cleared_by.get_full_name', read_only=True)

    class Meta:
        model = ClearanceCertificate
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'department',
                  'status', 'remarks', 'cleared_by', 'cleared_by_name',
                  'cleared_at', 'created_at']
        read_only_fields = ['institution', 'created_at', 'cleared_at']


class FinalSettlementSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    processed_by_name = serializers.CharField(source='processed_by.get_full_name', read_only=True)

    class Meta:
        model = FinalSettlement
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'settlement_date',
                  'total_payable', 'deductions', 'net_amount', 'payment_mode',
                  'payment_reference', 'status', 'processed_by',
                  'processed_by_name', 'created_at']
        read_only_fields = ['institution', 'created_at']
