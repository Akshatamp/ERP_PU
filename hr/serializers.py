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
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = Designation
        fields = '__all__'

class EmployeeSerializer(serializers.ModelSerializer):
    user_details = UserListSerializer(source="user", read_only=True)

    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    user = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.all(), required=False, allow_null=True)
    employee_id = serializers.CharField(required=False)

    department_name = serializers.CharField(source="department.name", read_only=True, default='General')
    designation_name = serializers.CharField(source="designation.title", read_only=True)
    role_name = serializers.CharField(source="user.role.display_name", read_only=True)

    photo = serializers.ImageField(read_only=True)

    class Meta:
        model = Employee
        fields = "__all__"

    def create(self, validated_data):
        # Remove fields that don't belong to Employee model
        validated_data.pop('first_name', None)
        validated_data.pop('last_name', None)
        return super().create(validated_data)

class RecruitmentSerializer(serializers.ModelSerializer):
    designation_title = serializers.CharField(source='designation.title', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = Recruitment
        fields = '__all__'
        read_only_fields = ['created_by', 'created_at', 'updated_at']

class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = '__all__'

class LeaveBalanceSerializer(serializers.ModelSerializer):
    leave_type_name = serializers.CharField(source='leave_type.name', read_only=True)
    leave_type_code = serializers.CharField(source='leave_type.code', read_only=True)

    class Meta:
        model = LeaveBalance
        fields = '__all__'
        read_only_fields = ['balance_days']

class LeaveApplicationSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.full_name', read_only=True)
    leave_type_name = serializers.CharField(source='leave_type.name', read_only=True)
    department_name = serializers.CharField(source='employee.department.name', read_only=True, default='General')
    designation_name = serializers.CharField(source='employee.designation.title', read_only=True)
    employee_details = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = LeaveApplication
        fields = '__all__'
        read_only_fields = ['employee', 'approved_by', 'approved_at', 'status', 'applied_at']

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

class SalaryStructureSerializer(serializers.ModelSerializer):
    designation_name = serializers.CharField(source='designation.title', read_only=True)
    academic_year_name = serializers.CharField(source='academic_year.year', read_only=True)

    class Meta:
        model = SalaryStructure
        fields = '__all__'
        read_only_fields = ['total_earnings', 'total_deductions', 'net_salary']

class PayrollSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.full_name', read_only=True)
    employee_id_val = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_details = EmployeeSerializer(source='employee', read_only=True)

    class Meta:
        model = Payroll
        fields = '__all__'
        read_only_fields = ['processed_by', 'processed_at']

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
        read_only_fields = ['payslip_number', 'generated_at']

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
        read_only_fields = ['created_at']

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
        read_only_fields = ['created_at', 'updated_at']

class EmployeeDocumentSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    verified_by_name = serializers.CharField(source='verified_by.get_full_name', read_only=True)

    class Meta:
        model = EmployeeDocument
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'document_type',
                  'file', 'file_name', 'file_size', 'is_verified', 'verified_by',
                  'verified_by_name', 'verified_at', 'remarks', 'uploaded_at']
        read_only_fields = ['uploaded_at', 'verified_at']


class EmployeeResignationSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True)

    class Meta:
        model = EmployeeResignation
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'notice_date',
                  'resignation_date', 'reason', 'status', 'approved_by',
                  'approved_by_name', 'approved_at', 'rejection_reason', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at', 'approved_at']


class ClearanceCertificateSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source='employee.user.get_full_name', read_only=True)
    employee_id = serializers.CharField(source='employee.employee_id', read_only=True)
    cleared_by_name = serializers.CharField(source='cleared_by.get_full_name', read_only=True)

    class Meta:
        model = ClearanceCertificate
        fields = ['id', 'employee', 'employee_name', 'employee_id', 'department',
                  'status', 'remarks', 'cleared_by', 'cleared_by_name',
                  'cleared_at', 'created_at']
        read_only_fields = ['created_at', 'cleared_at']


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
        read_only_fields = ['created_at']
