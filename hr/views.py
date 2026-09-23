from rest_framework import generics, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError as DRFValidationError
from config.pagination import CustomPageNumberPagination
import os
from django.db import transaction
from django.db.models import Sum, Q, Count, F
from django.utils import timezone
from django.http import FileResponse, HttpResponseNotFound
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError
from django_filters.rest_framework import DjangoFilterBackend
from django.http import HttpResponse
from django.template.loader import render_to_string
from .models import (
    Designation, Employee, Recruitment, LeaveType, LeaveBalance,
    LeaveApplication, SalaryComponent, SalaryStructure, Payroll, Payslip,
    PerformanceCycle, PerformanceReview, EmployeeDocument, EmployeeResignation,
    ClearanceCertificate, FinalSettlement,
    # Phase 2: Multi-Level Leave Approval
    LeaveApprovalChain,
)
from .serializers import (
    DesignationSerializer, EmployeeSerializer, RecruitmentSerializer,
    LeaveTypeSerializer, LeaveBalanceSerializer, LeaveApplicationSerializer,
    SalaryComponentSerializer, SalaryStructureSerializer, PayrollSerializer,
    PayslipSerializer,
    PerformanceCycleSerializer, PerformanceReviewSerializer,
    EmployeeDocumentSerializer, EmployeeResignationSerializer,
    ClearanceCertificateSerializer, FinalSettlementSerializer
    # Phase 2: Multi-Level Leave Approval
    # LeaveApprovalChainSerializer,  # TODO: Implement serializer
)
from accounts.permissions import (
    IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsHRManager,
    IsSuperAdminOrHRManager, IsSuperAdminOrHRManagerOrPrincipal, IsPrincipal
)

from accounts.models import CustomUser
from academic.models import AcademicYear, Department
from audit.utils import create_audit_log
import datetime
import random
from decimal import Decimal

import logging

logger = logging.getLogger(__name__)


def _send_whatsapp_for_notification(notification):
    """Best-effort auto-send of a notification over WhatsApp. Never raises."""
    try:
        from utils.whatsapp import send_notification_via_whatsapp
        result = send_notification_via_whatsapp(notification)
        if not result.get("success"):
            logger.warning(
                "WhatsApp send for notification %s did not succeed: %s",
                notification.pk, result.get("error"),
            )
    except Exception:
        logger.exception("WhatsApp auto-send failed for notification %s", notification.pk)


def _send_email_for_notification(notification):
    """Best-effort auto-send of a notification over email. Never raises."""
    try:
        from utils.email import send_email_notification
        result = send_email_notification(notification)
        if not result.get("success"):
            logger.warning(
                "Email send for notification %s did not succeed: %s",
                notification.pk, result.get("error"),
            )
    except Exception:
        logger.exception("Email auto-send failed for notification %s", notification.pk)


def _format_leave_dates(from_date, to_date):
    """Compact '12 Sep – 13 Sep' style date range for leave messages."""
    fmt = "%b"
    start = f"{int(from_date.day)} {from_date.strftime(fmt)}"
    if from_date == to_date:
        return start
    return f"{start} – {int(to_date.day)} {to_date.strftime(fmt)}"


class DesignationListCreateView(generics.ListCreateAPIView):
    queryset = Designation.objects.all().order_by('title')
    serializer_class = DesignationSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['department', 'is_active']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

class DesignationDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Designation.objects.all().order_by('title')
    serializer_class = DesignationSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        """Override destroy to provide detailed feedback about related records."""
        from django.db.models.deletion import ProtectedError
        from django.db.models import Count
        instance = self.get_object()

        try:
            # Check for related records before deletion
            related_info = []
            employee_count = instance.employees.filter(designation=instance).count()
            if employee_count > 0:
                related_info.append(f"{employee_count} employee(s)")

            salary_count = instance.salary_structures.filter(designation=instance).count()
            if salary_count > 0:
                related_info.append(f"{salary_count} salary structure(s)")

            recruitment_count = instance.recruitments.filter(designation=instance).count()
            if recruitment_count > 0:
                related_info.append(f"{recruitment_count} recruitment(s)")

            # Perform deletion
            self.perform_destroy(instance)

            # Return success message with information about affected records
            message = 'Designation deleted successfully.'
            if related_info:
                message += f' Related records updated: {", ".join(related_info)}.'

            return Response(
                {'detail': message, 'related_records': related_info},
                status=status.HTTP_200_OK  # Return 200 with message instead of 204
            )

        except ProtectedError as e:
            # This shouldn't happen now with SET_NULL, but keep as fallback
            error_parts = ["Cannot delete designation because it is referenced by:"]
            for obj in e.protected_objects:
                error_parts.append(f"- {obj._meta.verbose_name}: {obj}")
            error_msg = "\n".join(error_parts)

            return Response(
                {'detail': error_msg},
                status=status.HTTP_400_BAD_REQUEST
            )

class EmployeeListCreateView(generics.ListCreateAPIView):
    serializer_class = EmployeeSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['department', 'designation', 'employment_type', 'status']
    search_fields = ['user__first_name', 'user__last_name', 'employee_id']
    pagination_class = CustomPageNumberPagination

    def get_queryset(self):
        user = self.request.user
        # Check if user.role is an object or string
        role_name = user.role.name if hasattr(user.role, 'name') else user.role

        # Base queryset based on user role
        if role_name in ['hr_manager', 'super_admin', 'principal', 'admin_staff']:
            queryset = Employee.objects.select_related('user', 'user__role', 'department', 'designation')
        elif role_name == 'hod':
            # HOD should see faculty members in their department AND general faculty (without department)
            # Get the department(s) this HOD heads - could be via Department.hod or their employee_profile.department
            from academic.models import Department

            # First, try to get department from the Department model where this user is the HOD
            headed_departments = Department.objects.filter(hod=user, is_active=True).values_list('id', flat=True)

            # Also check if HOD has an employee profile with a department
            if hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department:
                headed_departments = headed_departments | Department.objects.filter(
                    id=user.employee_profile.department_id,
                    is_active=True
                ).values_list('id', flat=True)

            if headed_departments:
                # Filter employees by the headed departments AND general faculty (department=None)
                queryset = Employee.objects.filter(
                    Q(department_id__in=headed_departments) | Q(department=None),
                    user__role__name='faculty'
                ).select_related('user', 'user__role', 'department', 'designation')
            else:
                # HOD doesn't have any department assigned - show only general faculty
                queryset = Employee.objects.filter(
                    department=None,
                    user__role__name='faculty'
                ).select_related('user', 'user__role', 'department', 'designation')
        else:
            queryset = Employee.objects.filter(user=user).select_related('user', 'user__role', 'department', 'designation')

        # Handle role filtering from query parameter (for dashboard links) - applies AFTER role-based filtering
        role_param = self.request.query_params.get('user__role')
        if role_param:
            queryset = queryset.filter(user__role__name=role_param)

        # Handle user_role parameter (legacy, same as user__role)
        user_role = self.request.query_params.get('user_role')
        if user_role:
            queryset = queryset.filter(user__role__name=user_role)

        return queryset

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManagerOrPrincipal()]
        return [permissions.IsAuthenticated()]

    @transaction.atomic
    def perform_create(self, serializer):
        # Get user by ID or find by name
        user_id = self.request.data.get('user')
        first_name = self.request.data.get('first_name', '').strip()
        last_name = self.request.data.get('last_name', '').strip()

        if user_id:
            user = get_object_or_404(CustomUser, id=user_id)
        elif first_name and last_name:
            # Try to find user by first and last name
            user = CustomUser.objects.filter(
                first_name__iexact=first_name,
                last_name__iexact=last_name,
                is_active=True
            ).first()
            if not user:
                raise DRFValidationError(
                    f"No user account found for '{first_name} {last_name}'. "
                    f"Every employee must have a user account. "
                    f"Please click the 'Create User Account' button above to create a new user first, "
                    f"or select an existing user from the dropdown."
                )
        else:
            raise DRFValidationError("Either user ID or first name and last name must be provided.")

        # Check if user already has an employee profile
        if hasattr(user, 'employee_profile') and user.employee_profile:
            raise DRFValidationError(
                f"User '{user.get_full_name()}' already has an employee profile. "
                f"Please edit the existing employee record instead."
            )

        # Check role
        role_name = user.role.name if hasattr(user.role, 'name') else user.role
        if role_name not in ['hod', 'faculty', 'admin_staff', 'accountant', 'hr_manager', 'principal']:
             raise DRFValidationError("User role must be a staff role.")

        # Generate unique employee_id with retry logic
        max_attempts = 10
        for attempt in range(max_attempts):
            emp_id = f"EMP{timezone.now().year}{random.randint(1000, 9999)}"
            if not Employee.objects.filter(employee_id=emp_id).exists():
                break
            # On last attempt, use timestamp for guaranteed uniqueness
            if attempt == max_attempts - 1:
                import time
                emp_id = f"EMP{timezone.now().year}{int(time.time() * 1000) % 10000:04d}"

        serializer.save(employee_id=emp_id, user=user, created_by=self.request.user)
        create_audit_log(user=self.request.user, action='CREATE', module='employee', description=f"Created employee {emp_id}", request=self.request)

class EmployeeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Employee.objects.all().order_by('-created_at')
    serializer_class = EmployeeSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHRManagerOrPrincipal()]
        return [permissions.IsAuthenticated()]
    
    def get_object(self):
        obj = super().get_object()
        role_name = self.request.user.role.name if hasattr(self.request.user.role, 'name') else self.request.user.role
        user = self.request.user

        # Allow HR managers, super admins, and principals to view any employee
        if role_name in ['hr_manager', 'super_admin', 'principal']:
            return obj

        # Allow users to view their own employee profile
        if obj.user == user:
            return obj

        # Allow HOD to view faculty members in their department
        if role_name == 'hod':
            from rest_framework.exceptions import PermissionDenied
            from academic.models import Department

            # Check if employee is a faculty member
            if obj.user.role.name != 'faculty':
                raise PermissionDenied("You do not have permission to view this employee record.")

            # Get the department(s) this HOD heads
            headed_departments = Department.objects.filter(hod=user, is_active=True).values_list('id', flat=True)

            # Also check if HOD has an employee profile with a department
            if hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department:
                headed_departments = headed_departments | Department.objects.filter(
                    id=user.employee_profile.department_id,
                    is_active=True
                ).values_list('id', flat=True)

            # Check if employee's department is one of the headed departments
            if obj.department_id in headed_departments:
                return obj

            raise PermissionDenied("You do not have permission to view this employee record.")

        # Deny access for all other cases
        from rest_framework.exceptions import PermissionDenied
        raise PermissionDenied("You do not have permission to view this employee record.")
        return obj

class EmployeeLeaveBalanceView(APIView):
    def get(self, request, pk=None):
        if pk:
             employee = get_object_or_404(Employee, id=pk)
        else:
             employee = request.user.employee_profile
             
        balances = LeaveBalance.objects.filter(employee=employee, academic_year__is_current=True)
        
        # Convert to flat object format expected by frontend
        balance_dict = {
            'casual_leave': 0,
            'sick_leave': 0,
            'earned_leave': 0,
            'medical_leave': 0
        }
        
        for balance in balances:
            code = balance.leave_type.code.upper()
            if code == 'CL':
                balance_dict['casual_leave'] = balance.balance_days
            elif code == 'SL':
                balance_dict['sick_leave'] = balance.balance_days
            elif code == 'EL':
                balance_dict['earned_leave'] = balance.balance_days
            elif code == 'ML':
                balance_dict['medical_leave'] = balance.balance_days
        
        return Response(balance_dict)

class RecruitmentListCreateView(generics.ListCreateAPIView):
    queryset = Recruitment.objects.all()
    serializer_class = RecruitmentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['department', 'designation', 'status']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

class RecruitmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Recruitment.objects.all()
    serializer_class = RecruitmentSerializer
    permission_classes = [IsSuperAdminOrHRManager]

class LeaveTypeListCreateView(generics.ListCreateAPIView):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer

    def get_queryset(self):
        from institution.models import get_current_institution
        institution = get_current_institution()
        
        queryset = LeaveType.objects.all()
        
        # Filter by institution - include records with null institution for backward compatibility
        if institution:
            from django.db.models import Q
            queryset = queryset.filter(
                Q(institution=institution) | Q(institution__isnull=True)
            )
        
        return queryset

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

class LeaveTypeDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = LeaveType.objects.all()
    serializer_class = LeaveTypeSerializer
    permission_classes = [IsSuperAdminOrHRManager]

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        from django.db.models import ProtectedError

        # Check for related leave balances
        balance_count = obj.balances.count()
        if balance_count > 0:
            return Response(
                {'detail': f'Cannot delete leave type with {balance_count} existing leave balance records. Deactivate it instead.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Check for related leave applications
        application_count = obj.applications.count()
        if application_count > 0:
            return Response(
                {'detail': f'Cannot delete leave type with {application_count} existing leave applications. Deactivate it instead.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            self.perform_destroy(obj)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except ProtectedError:
            return Response(
                {'detail': 'Cannot delete this leave type due to related records. Deactivate it instead.'},
                status=status.HTTP_400_BAD_REQUEST
            )

class LeaveBalanceListCreateView(generics.ListCreateAPIView):
    queryset = LeaveBalance.objects.all()
    serializer_class = LeaveBalanceSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'leave_type', 'academic_year']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

class LeaveApplicationListCreateView(generics.ListCreateAPIView):
    serializer_class = LeaveApplicationSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'leave_type', 'status']

    def get_queryset(self):
        # Handle swagger schema generation - AnonymousUser doesn't have role attribute
        if getattr(self, 'swagger_fake_view', False):
            return LeaveApplication.objects.none()
        
        queryset = LeaveApplication.objects.select_related('employee__user', 'employee__department', 'leave_type')
        
        # Custom filtering for leave_type - handle both ID and code
        leave_type_param = self.request.query_params.get('leave_type')
        if leave_type_param:
            # Check if it's a code (like 'CL', 'SL', etc.) or an ID
            if leave_type_param in ['CL', 'SL', 'EL', 'ML']:
                queryset = queryset.filter(leave_type__code=leave_type_param)
            else:
                # Assume it's an ID
                queryset = queryset.filter(leave_type_id=leave_type_param)
        
        # Custom filtering for department
        department_id = self.request.query_params.get('department')
        if department_id:
            queryset = queryset.filter(employee__department_id=department_id)
        
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
             return queryset
        if user.role.name == 'principal':
            # Principal can see all applications with pending approval at level 2 assigned to them
            return queryset.filter(
                Q(approval_chain__level=2, approval_chain__status='pending', approval_chain__approver=user) |
                Q(employee__user=user)
            ).distinct()
        if user.role.name == 'hod':
            # Get the department(s) this HOD heads
            from academic.models import Department

            # First, try to get department from the Department model where this user is the HOD
            headed_departments = Department.objects.filter(hod=user, is_active=True).values_list('id', flat=True)

            # Also check if HOD has an employee profile with a department
            if hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department:
                headed_departments = headed_departments | Department.objects.filter(
                    id=user.employee_profile.department_id,
                    is_active=True
                ).values_list('id', flat=True)

            if headed_departments:
                # HOD can see:
                # 1. Their own applications
                # 2. Department applications with pending approval at level 1 (HOD level) assigned to them
                return queryset.filter(
                    Q(employee__user=user) |
                    Q(employee__department_id__in=headed_departments, approval_chain__level=1, approval_chain__status='pending', approval_chain__approver=user)
                ).distinct()
            return queryset.filter(employee__user=user)
        return queryset.filter(employee__user=user)

    def perform_create(self, serializer):
        import logging
        logger = logging.getLogger(__name__)

        try:
            user = self.request.user

            # Users without an employee profile (e.g. super admins) get a
            # minimal one created on demand so they can apply for leave too.
            employee = getattr(user, 'employee_profile', None)
            if employee is None:
                from .models import Employee as EmpModel
                base_id = f"EMP-U{user.id:04d}"
                employee_id = base_id
                suffix = 1
                while EmpModel._base_manager.filter(employee_id=employee_id).exists():
                    suffix += 1
                    employee_id = f"{base_id}-{suffix}"

                employee = EmpModel._base_manager.create(
                    user=user,
                    employee_id=employee_id,
                    date_of_joining=timezone.localdate(),
                )
                logger.info(f"Auto-created employee profile {employee.employee_id} for {user.email}")

            leave_type = serializer.validated_data['leave_type']
            academic_year = AcademicYear.objects.filter(is_current=True).first()

            if not academic_year:
                raise DRFValidationError("No current academic year found. Please contact administration.")

            # Get institution - use fallback if not set
            from institution.models import get_current_institution, Institution
            institution = get_current_institution()
            if not institution:
                institution = Institution.objects.first()
                if not institution:
                    raise DRFValidationError("No institution found in the system. Please contact administration.")

            # Check for leave balance (unique per employee + leave_type + academic_year)
            balance, _ = LeaveBalance.objects.get_or_create(
                employee=employee,
                leave_type=leave_type,
                academic_year=academic_year,
                defaults={
                    'total_days': leave_type.total_days if leave_type.total_days > 0 else 10,
                    'used_days': 0,
                    'institution': institution,
                }
            )
            # Ensure the balance carries an institution even if it pre-dates institution support
            if not balance.institution and institution:
                balance.institution = institution
                balance.save(update_fields=['institution'])

            if balance.balance_days < serializer.validated_data['total_days']:
                raise DRFValidationError("Insufficient leave balance.")

            # Duplicate guard: block overlapping applications that are still active (pending/approved)
            overlapping = LeaveApplication.objects.filter(
                employee=employee,
                leave_type=leave_type,
                from_date__lte=serializer.validated_data['to_date'],
                to_date__gte=serializer.validated_data['from_date'],
            ).exclude(status__in=['rejected', 'cancelled'])
            if overlapping.exists():
                raise DRFValidationError(
                    "You already have an active leave application overlapping these dates. "
                    "Please wait for its decision before applying again."
                )

            # Save the leave application with institution
            leave_application = serializer.save(employee=employee, institution=institution)

            # Create approval chain entries
            # For HOD: Skip HOD level, send to Principal
            # For Faculty: HOD -> Principal
            # For other roles: Based on organizational hierarchy
            from academic.models import Department

            user = self.request.user

            # Get role name - handle both object and string
            role_name = user.role.name if hasattr(user.role, 'name') else user.role

            if role_name == 'hod':
                # HOD leave: Skip level 1 (HOD), send to Principal (level 2)
                principal = CustomUser.objects.filter(role__name='principal', is_active=True).first()

                LeaveApprovalChain.objects.create(
                    leave_application=leave_application,
                    level=1,
                    status='skipped',
                    remarks='Auto-skipped for HOD leave application',
                    institution=institution
                )

                if principal:
                    LeaveApprovalChain.objects.create(
                        leave_application=leave_application,
                        level=2,
                        approver=principal,
                        status='pending',
                        institution=institution
                    )
                else:
                    # If no principal found, mark as approved or escalate
                    LeaveApprovalChain.objects.create(
                        leave_application=leave_application,
                        level=2,
                        status='skipped',
                        remarks='No principal found - auto approved',
                        institution=institution
                    )
                    # Auto-approve if no principal
                    leave_application.status = 'approved'
                    leave_application.approved_by = user
                    leave_application.approved_at = timezone.now()
                    leave_application.save()

            elif role_name == 'faculty':
                # Faculty leave: HOD (level 1) is the FINAL approval (1-step)
                hod = None
                if employee.department:
                    dept_obj = Department.objects.filter(id=employee.department.id).first()
                    if dept_obj:
                        hod = dept_obj.hod

                if not hod:
                    # Fallback: any active HOD whose employee profile is in this department
                    from .models import Employee as EmpModel
                    hod_emp = EmpModel.objects.filter(
                        department=employee.department,
                        user__role__name='hod',
                        user__is_active=True
                    ).select_related('user').first()
                    if hod_emp:
                        hod = hod_emp.user

                LeaveApprovalChain.objects.create(
                    leave_application=leave_application,
                    level=1,
                    approver=hod,
                    status='pending' if hod else 'skipped',
                    institution=institution
                )
            else:
                # For other roles, create minimal approval chain
                LeaveApprovalChain.objects.create(
                    leave_application=leave_application,
                    level=1,
                    approver=None,
                    status='pending',
                    institution=institution
                )

            # Notify approvers (HOD + HR Manager) about the new leave request
            try:
                from notification.models import Notification
                total_days = leave_application.total_days
                days_label = int(total_days) if float(total_days).is_integer() else float(total_days)
                notification = Notification.objects.create(
                    title=f"New Leave Request: {leave_type.code}",
                    message=(
                        f"{employee.user.first_name} applied for {leave_type.code} "
                        f"({days_label} days, {_format_leave_dates(leave_application.from_date, leave_application.to_date)}). "
                        f"Reason: {leave_application.reason}."
                    ),
                    notification_type='leave',
                    priority='medium',
                    sent_by=user,
                    target_roles=['hod', 'hr_manager'],
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(notification)
                _send_email_for_notification(notification)
            except Exception:
                logger.exception("Leave application notification failed for %s", leave_application.pk)

            create_audit_log(user=self.request.user, action='CREATE', module='leave_application', description=f"Applied for leave", request=self.request)

        except DRFValidationError:
            # Validation failures already carry a clear message - re-raise
            # unchanged instead of wrapping them in a generic one
            raise
        except Exception as e:
            # Log the full error for debugging
            import traceback
            logger.error(f"Error creating leave application: {str(e)}\nTraceback: {traceback.format_exc()}")
            # Re-raise with more context
            raise DRFValidationError(f"Failed to create leave application: {str(e)}")

class LeaveApplicationDetailView(generics.RetrieveAPIView):
    queryset = LeaveApplication.objects.all()
    serializer_class = LeaveApplicationSerializer

class LeaveApproveView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsHRManager | IsPrincipal]

    def _is_department_hod(self, user, employee):
        if not user or not employee or not employee.department:
            return False
        dept_obj = Department.objects.filter(id=employee.department.id, is_active=True).first()
        if dept_obj and dept_obj.hod and dept_obj.hod == user:
            return True
        from .models import Employee as EmpModel
        return EmpModel.objects.filter(
            department=employee.department,
            user=user,
            user__role__name='hod',
            user__is_active=True
        ).exists()

    @transaction.atomic
    def post(self, request, pk):
        from .models import LeaveApprovalChain
        application = get_object_or_404(LeaveApplication, pk=pk)

        if application.status not in ['pending', 'approved']:
             return Response({"error": "Cannot approve this application"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if there's an approval chain
        approval_chain = application.approval_chain.all().order_by('level')

        def _finalize(approver):
            # Safe balance update: never 500 when the balance row is missing
            academic_year = AcademicYear.objects.filter(is_current=True).first()
            if academic_year:
                balance, _ = LeaveBalance.objects.get_or_create(
                    employee=application.employee,
                    leave_type=application.leave_type,
                    academic_year=academic_year,
                    defaults={
                        'total_days': application.leave_type.total_days if application.leave_type.total_days > 0 else 10,
                        'used_days': 0,
                        'institution': application.institution,
                    }
                )
                if not balance.institution and application.institution:
                    balance.institution = application.institution
                    balance.save(update_fields=['institution'])
                balance.used_days += application.total_days
                balance.save()

            application.status = 'approved'
            application.approved_by = approver
            application.approved_at = timezone.now()
            application.save()

            # Notify the applicant that their leave is finally approved
            try:
                from notification.models import Notification
                if application.employee and application.employee.user_id:
                    notification = Notification.objects.create(
                        title=f"Leave Approved: {application.leave_type.code}",
                        message=(
                            f"Your {application.leave_type.code} application "
                            f"({_format_leave_dates(application.from_date, application.to_date)}) "
                            "has been approved."
                        ),
                        notification_type='leave',
                        priority='high',
                        sent_by=approver,
                        target_users=[application.employee.user_id],
                        sent_at=timezone.now(),
                    )
                    _send_whatsapp_for_notification(notification)
                    _send_email_for_notification(notification)
            except Exception:
                logger.exception("Leave approval notification failed for %s", application.pk)

            create_audit_log(
                user=approver,
                action='UPDATE',
                module='leave_application',
                description=f"Final approval for leave of {application.employee}",
                request=request
            )
            return Response({"message": "Leave application fully approved."})

        is_faculty = bool(
            application.employee and application.employee.user
            and application.employee.user.role.name == 'faculty'
        )

        if approval_chain.exists():
            # Find the current pending approval for this user
            current_level = approval_chain.filter(status='pending').first()

            if not current_level:
                # No pending level (e.g. old chain where HOD level was skipped):
                # allow the current department HOD / principal / super_admin to finalize directly
                if request.user.role.name in ['super_admin', 'principal'] or self._is_department_hod(request.user, application.employee):
                    return _finalize(request.user)
                return Response({"error": "No pending approval found for this application"}, status=status.HTTP_400_BAD_REQUEST)

            # Verify the approver - also allow the current department HOD even if the
            # stored chain approver is stale/missing
            if current_level.approver and current_level.approver != request.user:
                if request.user.role.name not in ['super_admin', 'principal'] and not self._is_department_hod(request.user, application.employee):
                    return Response({"error": "You are not authorized to approve at this level"}, status=status.HTTP_403_FORBIDDEN)

            # Approve the current level
            current_level.status = 'approved'
            current_level.approved_at = timezone.now()
            current_level.remarks = request.data.get('remarks', '')
            current_level.save()

            # For faculty leaves, HOD approval is FINAL (1-step): never forward to a next level
            if is_faculty:
                approval_chain.filter(level__gt=current_level.level).update(status='skipped')
                return _finalize(request.user)

            # Check if there's a next level to approve
            next_level = approval_chain.filter(level__gt=current_level.level, status='pending').first()

            if not next_level:
                # All levels approved, finalize the leave application
                return _finalize(request.user)
            else:
                create_audit_log(
                    user=request.user,
                    action='UPDATE',
                    module='leave_application',
                    description=f"Approved level {current_level.level} for leave of {application.employee}",
                    request=request
                )

                # Notify the next approver that the leave now needs their approval
                try:
                    from notification.models import Notification
                    if next_level.approver_id:
                        employee_name = (
                            application.employee.user.first_name
                            if application.employee and application.employee.user else "An employee"
                        )
                        notification = Notification.objects.create(
                            title=f"Leave Approval: {application.leave_type.code}",
                            message=(
                                f"Level {current_level.level} approved. {employee_name}'s "
                                "leave request now needs your approval."
                            ),
                            notification_type='leave',
                            priority='high',
                            sent_by=request.user,
                            target_users=[next_level.approver_id],
                            sent_at=timezone.now(),
                        )
                        _send_whatsapp_for_notification(notification)
                        _send_email_for_notification(notification)
                except Exception:
                    logger.exception("Leave forward notification failed for %s", application.pk)

                return Response({
                    "message": f"Level {current_level.level} approved. Forwarded to next level.",
                    "next_level": next_level.level
                })
        else:
            # Fallback to old approval logic for applications without approval chain
            if application.status != 'pending':
                return Response({"error": "Only pending applications can be approved"}, status=status.HTTP_400_BAD_REQUEST)
            return _finalize(request.user)

class LeaveRejectView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsHRManager | IsPrincipal]

    def _is_department_hod(self, user, employee):
        if not user or not employee or not employee.department:
            return False
        dept_obj = Department.objects.filter(id=employee.department.id, is_active=True).first()
        if dept_obj and dept_obj.hod and dept_obj.hod == user:
            return True
        from .models import Employee as EmpModel
        return EmpModel.objects.filter(
            department=employee.department,
            user=user,
            user__role__name='hod',
            user__is_active=True
        ).exists()

    @transaction.atomic
    def post(self, request, pk):
        from .models import LeaveApprovalChain
        application = get_object_or_404(LeaveApplication, pk=pk)

        if application.status not in ['pending', 'approved']:
            return Response({"error": "Cannot reject this application"}, status=status.HTTP_400_BAD_REQUEST)

        rejection_reason = request.data.get('rejection_reason', '')

        # Check if there's an approval chain
        approval_chain = application.approval_chain.all().order_by('level')

        if approval_chain.exists():
            # Find the current pending approval for this user
            current_level = approval_chain.filter(status='pending').first()

            if not current_level:
                # No pending level (e.g. old chain where HOD level was skipped):
                # allow the current department HOD / principal / super_admin to reject directly
                if request.user.role.name in ['super_admin', 'principal'] or self._is_department_hod(request.user, application.employee):
                    current_level = None
                else:
                    return Response({"error": "No pending approval found for this application"}, status=status.HTTP_400_BAD_REQUEST)

            if current_level is not None:
                # Verify the approver - also allow the current department HOD even if the
                # stored chain approver is stale/missing
                if current_level.approver and current_level.approver != request.user:
                    if request.user.role.name not in ['super_admin', 'principal'] and not self._is_department_hod(request.user, application.employee):
                        return Response({"error": "You are not authorized to reject at this level"}, status=status.HTTP_403_FORBIDDEN)

                # Reject the current level
                current_level.status = 'rejected'
                current_level.approved_at = timezone.now()
                current_level.remarks = rejection_reason
                current_level.save()

                # Reject all subsequent levels
                approval_chain.filter(level__gt=current_level.level).update(status='skipped')

        # Mark the application as rejected
        application.status = 'rejected'
        application.rejection_reason = rejection_reason
        application.approved_by = request.user
        application.approved_at = timezone.now()
        application.save()

        # Notify the applicant that their leave was rejected
        try:
            from notification.models import Notification
            if application.employee and application.employee.user_id:
                notification = Notification.objects.create(
                    title=f"Leave Rejected: {application.leave_type.code}",
                    message=(
                        f"Your {application.leave_type.code} application "
                        f"({_format_leave_dates(application.from_date, application.to_date)}) was rejected. "
                        f"Reason: {rejection_reason}."
                    ),
                    notification_type='leave',
                    priority='high',
                    sent_by=request.user,
                    target_users=[application.employee.user_id],
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(notification)
                _send_email_for_notification(notification)
        except Exception:
            logger.exception("Leave rejection notification failed for %s", application.pk)

        create_audit_log(user=request.user, action='UPDATE', module='leave_application', description=f"Rejected leave for {application.employee}", request=request)
        return Response({"message": "Leave rejected."})

class LeaveCancelView(APIView):
    def post(self, request, pk):
        application = get_object_or_404(LeaveApplication, pk=pk)
        if application.employee.user != request.user:
             return Response({"error": "Cannot cancel others leave"}, status=status.HTTP_403_FORBIDDEN)

        if application.status == 'approved':
             # restore balance
             academic_year = AcademicYear.objects.filter(is_current=True).first()
             balance = LeaveBalance.objects.get(employee=application.employee, leave_type=application.leave_type, academic_year=academic_year)
             balance.used_days -= application.total_days
             balance.save()

        application.status = 'cancelled'
        application.save()
        return Response({"message": "Leave cancelled."})

class LeaveApplicationStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from django.db.models import Count
        from datetime import date

        today = date.today()

        stats = LeaveApplication.objects.aggregate(
            total_pending=Count('id', filter=Q(status='pending')),
            total_approved=Count('id', filter=Q(status='approved')),
            total_rejected=Count('id', filter=Q(status='rejected'))
        )

        # Count employees on leave today
        on_leave_today = LeaveApplication.objects.filter(
            status='approved',
            from_date__lte=today,
            to_date__gte=today
        ).count()

        return Response({
            'total_pending': stats['total_pending'] or 0,
            'total_approved': stats['total_approved'] or 0,
            'total_rejected': stats['total_rejected'] or 0,
            'on_leave_today': on_leave_today
        })

class SalaryComponentListCreateView(generics.ListCreateAPIView):
    queryset = SalaryComponent.objects.all()
    serializer_class = SalaryComponentSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        # Check for duplicate code within the same institution
        from institution.models import get_current_institution
        institution = get_current_institution()

        code = serializer.validated_data.get('code')
        if code:
            existing = SalaryComponent.objects.filter(
                code=code,
                institution=institution
            ).first()
            if existing:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({
                    'code': ['A salary component with this code already exists in this institution.']
                })

        serializer.save(institution=institution)

class SalaryComponentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = SalaryComponent.objects.all()
    serializer_class = SalaryComponentSerializer
    permission_classes = [IsSuperAdminOrHRManager]

class SalaryStructureListCreateView(generics.ListCreateAPIView):
    queryset = SalaryStructure.objects.all()
    serializer_class = SalaryStructureSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['designation', 'academic_year', 'is_active']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        # Calculate totals
        basic = Decimal(self.request.data.get('basic_pay', 0))
        components = self.request.data.get('components', {})
        
        total_earnings = basic
        total_deductions = Decimal(0)
        
        for code, data in components.items():
            ctype = data.get('type')
            val = Decimal(data.get('value', 0))
            amt = Decimal(0)
            if ctype == 'fixed':
                amt = val
            elif ctype == 'percentage_of_basic':
                amt = (val / 100) * basic
            
            # We don't have component_type in structure components JSON easily?
            # Let's get Component from DB
            comp = SalaryComponent.objects.filter(code=code).first()
            if comp:
                if comp.component_type == 'earning':
                    total_earnings += amt
                else:
                    total_deductions += amt
                    
        serializer.save(
            total_earnings=total_earnings,
            total_deductions=total_deductions,
            net_salary=total_earnings - total_deductions
        )

class SalaryStructureDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = SalaryStructure.objects.all()
    serializer_class = SalaryStructureSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        from django.db.models import ProtectedError

        # Check for related payroll records
        payroll_count = obj.payrolls.count()
        if payroll_count > 0:
            return Response(
                {'detail': f'Cannot delete salary structure with {payroll_count} existing payroll record(s). Deactivate it instead.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            self.perform_destroy(obj)
            return Response(status=status.HTTP_204_NO_CONTENT)
        except ProtectedError:
            return Response(
                {'detail': 'Cannot delete this salary structure due to related records. Deactivate it instead.'},
                status=status.HTTP_400_BAD_REQUEST
            )

class PayrollListCreateView(generics.ListCreateAPIView):
    serializer_class = PayrollSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'month', 'year', 'status']

    def get_queryset(self):
        # Handle swagger schema generation - AnonymousUser doesn't have role attribute
        if getattr(self, 'swagger_fake_view', False):
            return Payroll.objects.none()

        user = self.request.user
        role_name = user.role.name if hasattr(user.role, 'name') else user.role

        # For hr_manager, super_admin, accountant, admin_staff: show all payrolls for their institution
        if role_name in ['hr_manager', 'super_admin', 'accountant', 'admin_staff']:
            # Use the super admin's institution for filtering
            from institution.models import get_current_institution
            institution = get_current_institution()
            if institution:
                queryset = Payroll.objects.filter(institution=institution)
            else:
                queryset = Payroll.objects.all()
        else:
            queryset = Payroll.objects.filter(employee__user=user)

        dept_id = self.request.query_params.get('department')
        if dept_id:
             queryset = queryset.filter(employee__department_id=dept_id)
        return queryset

class PayrollDetailView(generics.RetrieveAPIView):
    serializer_class = PayrollSerializer

    def get_queryset(self):
        # Handle swagger schema generation - AnonymousUser doesn't have role attribute
        if getattr(self, 'swagger_fake_view', False):
            return Payroll.objects.none()

        user = self.request.user
        role_name = user.role.name if hasattr(user.role, 'name') else user.role

        # Get the user's institution explicitly
        institution = getattr(user, 'institution', None)
        if not institution:
            from institution.models import get_current_institution
            institution = get_current_institution()

        # Build queryset with institution filter
        if role_name in ['hr_manager', 'super_admin', 'accountant', 'admin_staff']:
            if institution:
                return Payroll.objects.filter(institution=institution)
            else:
                return Payroll.objects.all()
        return Payroll.objects.filter(employee__user=user)

class PayrollBulkGenerateView(APIView):
    permission_classes = [IsSuperAdminOrHRManager]

    @transaction.atomic
    def post(self, request):
        month = request.data.get('month')
        year = request.data.get('year')
        ay_id = request.data.get('academic_year_id') or request.data.get('academic_year')
        dept_id = request.data.get('department_id') or request.data.get('department')

        # Get institution - simplified to avoid errors
        from institution.models import get_current_institution
        institution = get_current_institution()

        if not ay_id:
            current_ay = AcademicYear.objects.filter(is_current=True).first()
            if current_ay:
                ay_id = current_ay.id

        # Use the super admin's institution for filtering
        employees = Employee.objects.filter(status='active')
        if institution:
            employees = employees.filter(institution=institution)
        if dept_id:
            employees = employees.filter(department_id=dept_id)

        # Debug logging
        print(f"[Payroll] Institution: {institution}, AY ID: {ay_id}, Dept ID: {dept_id}")
        print(f"[Payroll] Found {employees.count()} employees")
        for emp in employees:
            print(f"[Payroll] Employee: {emp.employee_id}, Inst: {emp.institution_id}, Designation: {emp.designation_id}, Dept: {emp.department_id}")

        count = 0
        employees_found = 0
        skipped_no_structure = []
        for emp in employees:
            employees_found += 1
            salary_struct = SalaryStructure.objects.filter(designation=emp.designation, academic_year_id=ay_id, is_active=True).first()
            if not salary_struct:
                skipped_no_structure.append(emp.employee_id)
                print(f"[Payroll] No salary structure for {emp.employee_id} (designation: {emp.designation_id})")
                continue
            print(f"[Payroll] Processing {emp.employee_id} with salary structure")

            # Calculate LOP (Loss of Pay)
            unpaid_leaves = LeaveApplication.objects.filter(
                employee=emp, status='approved', leave_type__is_paid=False,
                from_date__month=month, from_date__year=year
            ).aggregate(total=Sum('total_days'))['total'] or 0

            # Simple LOP Calculation: (Gross Salary / 30) * unpaid_days
            lop_deduction = (salary_struct.total_earnings / 30) * Decimal(unpaid_leaves)

            # Calculate actual components for this month
            # (In a real system, we'd store the actual cash values)
            earnings_map = {}
            deductions_map = {}

            basic = salary_struct.basic_pay
            for code, data in salary_struct.components.items():
                 val = Decimal(data.get('value', 0))
                 ctype = data.get('type')
                 amt = val if ctype == 'fixed' else (val / 100) * basic
                 comp = SalaryComponent.objects.filter(code=code).first()
                 if comp and comp.component_type == 'earning':
                      earnings_map[code] = float(amt)
                 else:
                      deductions_map[code] = float(amt)

            payroll, created = Payroll.objects.update_or_create(
                employee=emp, month=month, year=year,
                defaults={
                    'institution': institution,
                    'salary_structure': salary_struct,
                    'basic_pay': basic,
                    'earnings': earnings_map,
                    'total_earnings': salary_struct.total_earnings,
                    'deductions': deductions_map,
                    'total_deductions': salary_struct.total_deductions,
                    'leave_deduction': lop_deduction,
                    'net_salary': salary_struct.net_salary - lop_deduction,
                    'unpaid_days': unpaid_leaves,
                    'processed_by': request.user,
                    'processed_at': timezone.now()
                }
            )
            count += 1

        if count == 0:
            reason = f"No payroll generated. Found {employees_found} active employee(s)"
            if skipped_no_structure:
                reason += (f"; {len(skipped_no_structure)} had no active salary structure "
                           f"for the selected academic year (ids: {', '.join(skipped_no_structure)})")
            if dept_id:
                reason += f" in department {dept_id}"
            return Response({"detail": reason + "."}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "message": f"Generated payroll for {count} employees.",
            "generated": count,
            "employees_found": employees_found,
            "skipped_no_salary_structure": skipped_no_structure,
        })

class PayrollProcessView(APIView):
    def post(self, request):
        p_ids = request.data.get('payroll_ids', [])
        payrolls = Payroll.objects.filter(id__in=p_ids, status='draft')
        count = payrolls.update(status='processed', processed_by=request.user, processed_at=timezone.now())
        return Response({"message": f"Processed {count} payrolls."})

class PayrollPayView(APIView):
    def post(self, request):
        p_ids = request.data.get('payroll_ids', [])
        payrolls = Payroll.objects.filter(id__in=p_ids, status='processed')
        count = payrolls.update(status='paid', payment_date=timezone.now().date(), payment_mode=request.data.get('payment_mode', 'bank_transfer'))
        return Response({"message": f"Paid {count} payrolls."})

class PayslipGenerateView(APIView):
    permission_classes = [IsSuperAdminOrHRManager]

    def post(self, request):
        # Support both single payroll_id and bulk payroll_ids
        payroll_ids = request.data.get('payroll_ids', [])
        if not payroll_ids:
            # Fallback to singular payroll_id for backward compatibility
            p_id = request.data.get('payroll_id')
            if p_id:
                payroll_ids = [p_id]
            else:
                return Response({"detail": "No payroll IDs provided."}, status=status.HTTP_400_BAD_REQUEST)

        payrolls = Payroll.objects.filter(id__in=payroll_ids, status__in=['processed', 'paid'])
        if not payrolls.exists():
            return Response({"detail": "No processed or paid payroll entries found for the provided IDs."}, status=status.HTTP_400_BAD_REQUEST)

        # Get current institution - ensure we have one before proceeding
        from institution.models import get_current_institution, Institution
        institution = get_current_institution()
        if not institution:
            institution = Institution.objects.first()
            if not institution:
                return Response(
                    {"detail": "No institution found in the system. Please create at least one institution first."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        count = 0
        skipped = 0
        for payroll in payrolls:
            # Check if payslip already exists for this payroll
            if Payslip.objects.filter(payroll=payroll).exists():
                skipped += 1
                continue

            # Generate unique payslip number with retry logic
            max_attempts = 10
            for attempt in range(max_attempts):
                ps_num = f"PAY-{payroll.year}{payroll.month:02d}-{random.randint(1000, 9999)}"
                if not Payslip.objects.filter(payslip_number=ps_num).exists():
                    break
                # On last attempt, use timestamp for guaranteed uniqueness
                if attempt == max_attempts - 1:
                    import time
                    ps_num = f"PAY-{payroll.year}{payroll.month:02d}-{int(time.time() * 1000) % 10000:04d}"

            Payslip.objects.create(payroll=payroll, payslip_number=ps_num, institution=institution)
            count += 1

        message = f"Generated {count} payslips."
        if skipped > 0:
            message += f" Skipped {skipped} already existing payslips."

        return Response({"message": message})

class PayslipListView(generics.ListAPIView):
    serializer_class = PayslipSerializer

    def get_queryset(self):
        # Handle swagger schema generation - AnonymousUser doesn't have role attribute
        if getattr(self, 'swagger_fake_view', False):
            return Payslip.objects.none()

        user = self.request.user
        role_name = user.role.name if hasattr(user.role, 'name') else user.role

        # Use the requesting user's institution (super admin's institution)
        institution = getattr(user, 'institution', None)
        if not institution:
            # Fallback to current institution if user doesn't have one
            from institution.models import get_current_institution
            institution = get_current_institution()

        # Build base queryset with institution filter and select_related
        if role_name in ['hr_manager', 'super_admin', 'accountant', 'admin_staff']:
            if institution:
                from django.db.models import Q
                qs = Payslip.objects.filter(
                    Q(institution=institution) | Q(institution__isnull=True)
                ).select_related(
                    'payroll__employee__user', 'payroll__employee__department', 'payroll__employee__designation'
                )
            else:
                # No institution - show all (fallback for admin without institution)
                qs = Payslip.objects.select_related(
                    'payroll__employee__user', 'payroll__employee__department', 'payroll__employee__designation'
                )
        else:
            if institution:
                qs = Payslip.objects.filter(institution=institution, payroll__employee__user=user).select_related(
                    'payroll__employee__user', 'payroll__employee__department', 'payroll__employee__designation'
                )
            else:
                qs = Payslip.objects.filter(payroll__employee__user=user).select_related(
                    'payroll__employee__user', 'payroll__employee__department', 'payroll__employee__designation'
                )

        # Apply filters
        month = self.request.query_params.get('month')
        year = self.request.query_params.get('year')
        employee = self.request.query_params.get('employee')
        department = self.request.query_params.get('department')

        if month:
             qs = qs.filter(payroll__month=month)
        if year:
             qs = qs.filter(payroll__year=year)
        if employee:
             qs = qs.filter(payroll__employee_id=employee)
        if department:
             qs = qs.filter(payroll__employee__department_id=department)

        return qs

class PayslipPdfView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        payslip = get_object_or_404(Payslip, pk=pk)
        payroll = payslip.payroll
        employee = payroll.employee

        month_names = ['', 'January', 'February', 'March', 'April', 'May', 'June',
                       'July', 'August', 'September', 'October', 'November', 'December']

        context = {
            'month_name': month_names[payroll.month] if payroll.month else '',
            'year': payroll.year,
            'employee_name': employee.user.get_full_name() if employee.user else '',
            'employee_id': employee.employee_id,
            'designation': employee.designation.title if employee.designation else '',
            'department': employee.department.name if employee.department else '',
            'pan_number': employee.pan_number or '',
            'bank_account': employee.bank_account_number or '',
            'status': payroll.status,
            'earnings': payroll.earnings or {},
            'deductions': payroll.deductions or {},
            'total_earnings': payroll.total_earnings,
            'total_deductions': payroll.total_deductions,
            'net_salary': payroll.net_salary,
        }

        # Render the payslip as a PDF with reportlab (always available; the old
        # weasyprint path could silently return HTML, breaking mobile viewers).
        from io import BytesIO
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        )

        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=50, leftMargin=50,
            topMargin=50, bottomMargin=50,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'PayslipTitle', parent=styles['Title'],
            fontSize=16, alignment=TA_CENTER, spaceAfter=4,
        )
        subtitle_style = ParagraphStyle(
            'PayslipSubtitle', parent=styles['Normal'],
            fontSize=11, textColor=colors.HexColor('#4a4a6a'),
            alignment=TA_CENTER, spaceAfter=16,
        )
        label_style = ParagraphStyle(
            'PayslipLabel', parent=styles['Normal'],
            fontSize=10, fontName='Helvetica-Bold', leading=14,
        )
        value_style = ParagraphStyle(
            'PayslipValue', parent=styles['Normal'],
            fontSize=10, leading=14,
        )
        section_style = ParagraphStyle(
            'PayslipSection', parent=styles['Heading3'],
            fontSize=11, fontName='Helvetica-Bold',
            textColor=colors.white, backgroundColor=colors.HexColor('#4a90e2'),
            alignment=TA_CENTER, spaceAfter=10, leading=16,
        )

        def _detail_table(rows):
            data = [
                [Paragraph(label, label_style), Paragraph(str(value or '-'), value_style)]
                for label, value in rows
            ]
            table = Table(data, colWidths=[2.0 * inch, 4.4 * inch])
            table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#4a4a6a')),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
            ]))
            return table

        def _money_table(rows, label):
            data = [[Paragraph(label, label_style), Paragraph('Amount (₹)', label_style)]]
            for name, amount in rows:
                data.append([
                    Paragraph(str(name), value_style),
                    Paragraph(f'{amount:.2f}' if isinstance(amount, (int, float, Decimal)) else str(amount), value_style),
                ])
            table = Table(data, colWidths=[3.2 * inch, 3.2 * inch])
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e8f4f8')),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
            ]))
            return table

        story = []
        story.append(Paragraph('PAYSLIP', title_style))
        story.append(Paragraph(
            f"{context['month_name']} {context['year']}".strip(), subtitle_style))

        story.append(_detail_table([
            ('Employee Name', context['employee_name']),
            ('Employee ID', context['employee_id']),
            ('Designation', context['designation']),
            ('Department', context['department']),
            ('PAN Number', context['pan_number']),
            ('Bank Account', context['bank_account']),
            ('Status', context['status']),
        ]))
        story.append(Spacer(1, 0.25 * inch))

        story.append(Paragraph('EARNINGS', section_style))
        story.append(_money_table(
            list(context['earnings'].items()), 'Earnings'))
        story.append(Paragraph(
            f"Total Earnings: ₹{context['total_earnings']:.2f}",
            ParagraphStyle('EarnTotal', parent=value_style,
                           fontName='Helvetica-Bold', alignment=2, spaceBefore=6),
        ))
        story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph('DEDUCTIONS', section_style))
        story.append(_money_table(
            list(context['deductions'].items()), 'Deductions'))
        story.append(Paragraph(
            f"Total Deductions: ₹{context['total_deductions']:.2f}",
            ParagraphStyle('DedTotal', parent=value_style,
                           fontName='Helvetica-Bold', alignment=2, spaceBefore=6),
        ))
        story.append(Spacer(1, 0.25 * inch))

        net_style = ParagraphStyle(
            'NetTotal', parent=styles['Normal'],
            fontSize=12, fontName='Helvetica-Bold', alignment=TA_CENTER,
            textColor=colors.HexColor('#1a1a2e'), spaceBefore=6,
        )
        story.append(Paragraph(
            f"NET SALARY: ₹{context['net_salary']:.2f}", net_style))

        doc.build(story)
        pdf_value = buffer.getvalue()
        buffer.close()

        response = HttpResponse(pdf_value, content_type='application/pdf')
        response['Content-Disposition'] = (
            f'attachment; filename="payslip_{payslip.payslip_number}.pdf"')
        response['Content-Length'] = len(pdf_value)
        return response

class PayrollReportView(APIView):
    def get(self, request):
        month = request.query_params.get('month')
        year = request.query_params.get('year')
        payrolls = Payroll.objects.filter(month=month, year=year, status='paid')

        total = payrolls.aggregate(Sum('net_salary'))['net_salary__sum'] or 0
        by_dept = payrolls.values('employee__department__name').annotate(total=Sum('net_salary'))

        return Response({
            "total_salaries_paid": total,
            "by_department": by_dept
        })


# ============================================================================
# EMPLOYEE DOCUMENTS
# ============================================================================

class EmployeeDocumentListCreateView(generics.ListCreateAPIView):
    serializer_class = EmployeeDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'document_type', 'is_verified']

    def get_queryset(self):
        qs = EmployeeDocument.objects.select_related('employee__user', 'verified_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        # Employees can only see their own documents
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return EmployeeDocument.objects.none()

    def perform_create(self, serializer):
        # Set file_name from uploaded file if not provided
        if 'file' in self.request.FILES and not serializer.validated_data.get('file_name'):
            file = self.request.FILES['file']
            serializer.validated_data['file_name'] = file.name
            # Calculate file size in KB
            serializer.validated_data['file_size'] = file.size // 1024 if file.size else 0
        doc = serializer.save()

        # Notify the review staff (hr_manager / super_admin / admin_staff so
        # uploaded employee documents get verified promptly, and acknowledge
        # the upload to the document owner. When a super_admin or admin_staff
        # performs the upload, EVERYONE gets notified instead.
        try:
            from notification.models import Notification
            user = self.request.user

            owner_label = None
            if doc.employee and doc.employee.user_id:
                owner_label = doc.employee.user.get_full_name()
            owner_uid = doc.employee.user_id if doc.employee else None

            if user.role.name in ['super_admin', 'admin_staff']:
                notification = Notification.objects.create(
                    title=f"Document Uploaded: {doc.document_type}",
                    message=(
                        f"{user.get_full_name()} uploaded {doc.document_type} for employee"
                        f"{' - ' + owner_label if owner_label else ''}. Please review it."
                    ),
                    notification_type='document',
                    priority='high',
                    sent_by=user,
                    is_global=True,
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(notification)
                _send_email_for_notification(notification)
                return

            staff_ids = list(
                CustomUser.objects.filter(
                    role__name__in=['hr_manager', 'super_admin', 'admin_staff'],
                    is_active=True,
                ).exclude(id=user.id).values_list('id', flat=True)
            )
            if staff_ids:
                notification = Notification.objects.create(
                    title=f"Document Uploaded: {doc.document_type}",
                    message=(
                        f"{user.get_full_name()} uploaded {doc.document_type} for employee"
                        f"{' - ' + owner_label if owner_label else ''}. Please review it."
                    ),
                    notification_type='document',
                    priority='medium',
                    sent_by=user,
                    target_users=staff_ids,
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(notification)
                _send_email_for_notification(notification)

            if owner_uid:
                owner_notification = Notification.objects.create(
                    title=f"Document Uploaded: {doc.document_type}",
                    message=(
                        f"Your document ({doc.document_type}) has been uploaded successfully."
                    ),
                    notification_type='document',
                    priority='low',
                    sent_by=user,
                    target_users=[owner_uid],
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(owner_notification)
                _send_email_for_notification(owner_notification)
        except Exception:
            logger.exception("Employee document upload notification failed for %s", doc.pk)


class EmployeeDocumentDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EmployeeDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = EmployeeDocument.objects.select_related('employee__user', 'verified_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return EmployeeDocument.objects.none()


class EmployeeDocumentVerifyView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        document = get_object_or_404(EmployeeDocument, pk=pk)
        is_verified = request.data.get('is_verified', False)
        remarks = request.data.get('remarks', '')

        document.is_verified = is_verified
        document.verified_by = request.user
        document.verified_at = timezone.now()
        document.remarks = remarks
        document.save()

        # Notify the document owner about the review outcome
        try:
            from notification.models import Notification
            if document.employee and document.employee.user_id:
                if document.is_verified:
                    title = f"Document Verified: {document.document_type}"
                    message = f"Your document ({document.document_type}) has been verified."
                else:
                    title = f"Document Rejected: {document.document_type}"
                    message = f"Your document ({document.document_type}) was rejected."
                    if remarks:
                        message += f" Reason: {remarks}"
                notification = Notification.objects.create(
                    title=title,
                    message=message,
                    notification_type='document',
                    priority='medium',
                    sent_by=request.user,
                    target_users=[document.employee.user_id],
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(notification)
                _send_email_for_notification(notification)
        except Exception:
            logger.exception("Employee document review notification failed for %s", document.pk)

        serializer = EmployeeDocumentSerializer(document)
        return Response(serializer.data)


class EmployeeDocumentDownloadView(APIView):
    permission_classes = []

    def get(self, request, pk):
        # Authenticate using token from query parameter
        from rest_framework_simplejwt.tokens import AccessToken
        from rest_framework.exceptions import AuthenticationFailed
        
        token = request.GET.get('token')
        if not token:
            return HttpResponseNotFound('Token required')
        
        try:
            access_token = AccessToken(token)
            user_id = access_token['user_id']
            user = CustomUser.objects.get(id=user_id)
            request.user = user
        except Exception:
            return HttpResponseNotFound('Invalid token')
        
        document = get_object_or_404(EmployeeDocument, pk=pk)
        if not document.file:
            return HttpResponseNotFound('File not found')
        
        response = FileResponse(document.file, as_attachment=True, filename=document.file_name)
        return response


# ============================================================================
# EMPLOYEE EXIT & F&F SETTLEMENT
# ============================================================================

class EmployeeResignationListCreateView(generics.ListCreateAPIView):
    serializer_class = EmployeeResignationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'status']

    def get_queryset(self):
        qs = EmployeeResignation.objects.select_related('employee__user', 'approved_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return EmployeeResignation.objects.none()


class EmployeeResignationDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EmployeeResignationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = EmployeeResignation.objects.select_related('employee__user', 'approved_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return EmployeeResignation.objects.none()


class EmployeeResignationApproveView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        resignation = get_object_or_404(EmployeeResignation, pk=pk)
        resignation.status = 'approved'
        resignation.approved_by = request.user
        resignation.approved_at = timezone.now()
        resignation.save()

        serializer = EmployeeResignationSerializer(resignation)
        return Response(serializer.data)


class EmployeeResignationRejectView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        resignation = get_object_or_404(EmployeeResignation, pk=pk)
        rejection_reason = request.data.get('rejection_reason', '')
        
        resignation.status = 'rejected'
        resignation.rejection_reason = rejection_reason
        resignation.approved_by = request.user
        resignation.approved_at = timezone.now()
        resignation.save()

        serializer = EmployeeResignationSerializer(resignation)
        return Response(serializer.data)


class ClearanceCertificateListCreateView(generics.ListCreateAPIView):
    serializer_class = ClearanceCertificateSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'department', 'status']

    def get_queryset(self):
        qs = ClearanceCertificate.objects.select_related('employee__user', 'cleared_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return ClearanceCertificate.objects.none()


class ClearanceCertificateDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ClearanceCertificateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = ClearanceCertificate.objects.select_related('employee__user', 'cleared_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return ClearanceCertificate.objects.none()


class ClearanceCertificateClearView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        clearance = get_object_or_404(ClearanceCertificate, pk=pk)
        remarks = request.data.get('remarks', '')
        
        clearance.status = 'cleared'
        clearance.remarks = remarks
        clearance.cleared_by = request.user
        clearance.cleared_at = timezone.now()
        clearance.save()

        serializer = ClearanceCertificateSerializer(clearance)
        return Response(serializer.data)


class FinalSettlementListCreateView(generics.ListCreateAPIView):
    serializer_class = FinalSettlementSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'status']

    def get_queryset(self):
        qs = FinalSettlement.objects.select_related('employee__user', 'processed_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return FinalSettlement.objects.none()


class FinalSettlementDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FinalSettlementSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = FinalSettlement.objects.select_related('employee__user', 'processed_by')
        user = self.request.user
        if user.role.name in ['hr_manager', 'super_admin']:
            return qs.all()
        try:
            employee = Employee.objects.get(user=user)
            return qs.filter(employee=employee)
        except Employee.DoesNotExist:
            return FinalSettlement.objects.none()


class FinalSettlementProcessView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        settlement = get_object_or_404(FinalSettlement, pk=pk)
        settlement.status = 'processed'
        settlement.processed_by = request.user
        settlement.save()

        serializer = FinalSettlementSerializer(settlement)
        return Response(serializer.data)


# ============================================================================
# MY LEAVES FEATURE - Helper Function and New Views
# ============================================================================

def get_employee_for_user(user):
    """Helper function to get employee record for a user."""
    try:
        return Employee.objects.get(user=user)
    except Employee.DoesNotExist:
        return None


class MyLeaveBalanceView(APIView):
    """API view to get leave balance for current employee."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from institution.models import get_current_institution
        institution = get_current_institution()

        employee = get_employee_for_user(request.user)
        if not employee:
            # Return empty array instead of 404 - user has no employee record
            # This happens for super_admin, platform_admin, students, etc.
            # For super_admin, show available leave types instead
            if hasattr(request.user, 'role') and request.user.role is not None and request.user.role.name == 'super_admin':
                # Show ALL leave types for super admin to see what's configured (regardless of institution)
                leave_types = LeaveType.objects.filter(is_active=True)
                return Response([
                    {
                        'leave_type': lt.name,
                        'leave_type_code': lt.code,
                        'total_days': float(lt.total_days),
                        'used_days': 0,
                        'remaining_days': float(lt.total_days),
                        'note': 'No employee record - showing all configured leave types',
                        'institution': lt.institution.short_name if lt.institution else 'None'
                    }
                    for lt in leave_types
                ])
            return Response([])

        # Get leave balances for current academic year
        academic_year = AcademicYear.objects.filter(is_current=True).first()
        if not academic_year:
            return Response([])

        balances = LeaveBalance.objects.filter(employee=employee, academic_year=academic_year).select_related('leave_type')

        # Filter by institution if available
        if institution:
            balances = balances.filter(
                Q(institution=institution) | Q(institution__isnull=True)
            )

        # If no balances exist, create them for all active leave types
        if not balances.exists():
            leave_types = LeaveType.objects.filter(is_active=True)

            # Filter leave types by institution
            leave_types = leave_types.filter(
                Q(institution=institution) | Q(institution__isnull=True)
            )

            # Create balance records for each leave type
            balance_records = []
            for lt in leave_types:
                balance = LeaveBalance(
                    employee=employee,
                    leave_type=lt,
                    academic_year=academic_year,
                    total_days=lt.total_days if lt.total_days > 0 else 10,
                    used_days=0,
                    institution=institution
                )
                balance_records.append(balance)

            if balance_records:
                LeaveBalance.objects.bulk_create(balance_records)
                balances = LeaveBalance.objects.filter(employee=employee, academic_year=academic_year).select_related('leave_type')
                
                # Filter by institution again after creation
                if institution:
                    balances = balances.filter(
                        Q(institution=institution) | Q(institution__isnull=True)
                    )

        balance_list = []
        for balance in balances:
            balance_list.append({
                'leave_type': balance.leave_type.name,
                'leave_type_code': balance.leave_type.code,
                'total_days': float(balance.total_days),
                'used_days': float(balance.used_days),
                'remaining_days': float(balance.balance_days)
            })

        return Response(balance_list)


class MyLeaveApplicationsView(APIView):
    """API view to get current employee's leave applications."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        employee = get_employee_for_user(request.user)
        if not employee:
            # Return empty array instead of 404 - user has no employee record
            return Response([])

        leaves = LeaveApplication.objects.filter(employee=employee).order_by('-applied_at')
        serializer = LeaveApplicationSerializer(leaves, many=True)
        return Response(serializer.data)


class LeaveApplicationPendingApprovalsView(generics.ListAPIView):
    """
    API view to get pending leave applications for approval.
    STRICT ROLE-BASED ACCESS - No fallbacks that could leak data.
    """
    serializer_class = LeaveApplicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        role = user.role.name if hasattr(user.role, 'name') else user.role

        # Strict isolation: Only these 3 roles can even ACCESS this endpoint's data
        if role == 'hod':
            # HOD: Only see pending faculty leaves in their department
            from academic.models import Department

            # Get the department(s) this HOD heads
            headed_departments = Department.objects.filter(hod=user, is_active=True).values_list('id', flat=True)

            # Also check if HOD has an employee profile with a department
            if hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department:
                headed_departments = headed_departments | Department.objects.filter(
                    id=user.employee_profile.department_id,
                    is_active=True
                ).values_list('id', flat=True)

            if not headed_departments:
                return LeaveApplication.objects.none()

            return LeaveApplication.objects.filter(
                status='pending',
                employee__user__role__name='faculty',
                employee__department_id__in=headed_departments
            ).select_related('employee__user', 'employee__department', 'leave_type').order_by('-applied_at')

        elif role == 'principal':
            # Principal: HOD leaves at any pending level, plus any leave awaiting their level-2 approval
            # (e.g. faculty leaves forwarded by the HOD)
            return LeaveApplication.objects.filter(
                status='pending'
            ).filter(
                Q(employee__user__role__name='hod') |
                Q(approval_chain__level=2, approval_chain__status='pending', approval_chain__approver=user)
            ).select_related('employee__user', 'employee__department', 'leave_type').distinct().order_by('-applied_at')

        elif role == 'super_admin':
            # Super Admin: Only see pending leaves from principal, hr_manager, admin_staff, accountant
            return LeaveApplication.objects.filter(
                status='pending',
                employee__user__role__name__in=['principal', 'hr_manager', 'admin_staff', 'accountant']
            ).select_related('employee__user', 'employee__department', 'leave_type').order_by('-applied_at')

        # ABSOLUTE BLOCK: Faculty, Admin Staff, Accountant, HR Manager, Students get NOTHING.
        # Do not return an unfiltered queryset under any circumstances.
        return LeaveApplication.objects.none()


class AllLeaveApplicationsView(APIView):
    """API view to get all leave applications with filtering."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        role_name = user.role.name if hasattr(user.role, 'name') else user.role

        # Restrict access to HR manager and super_admin only
        if role_name not in ['hr_manager', 'super_admin']:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        queryset = LeaveApplication.objects.select_related(
            'employee__user', 'employee__department', 'leave_type', 'approved_by'
        ).order_by('-applied_at')

        # Apply filters
        status_filter = request.query_params.get('status')
        leave_type = request.query_params.get('leave_type')
        start_from = request.query_params.get('start_date_from')
        start_to = request.query_params.get('start_date_to')
        department = request.query_params.get('department')
        employee_id = request.query_params.get('employee')

        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if leave_type:
            queryset = queryset.filter(leave_type__code=leave_type)
        if start_from:
            queryset = queryset.filter(from_date__gte=start_from)
        if start_to:
            queryset = queryset.filter(from_date__lte=start_to)
        if department:
            queryset = queryset.filter(employee__department_id=department)
        if employee_id:
            queryset = queryset.filter(employee_id=employee_id)

        serializer = LeaveApplicationSerializer(queryset, many=True)
        return Response(serializer.data)


# ============================================================================
# HR REPORTS
# ============================================================================

class HREmployeeReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        department_id = request.query_params.get('department_id')
        
        queryset = Employee.objects.all()
        if department_id:
            queryset = queryset.filter(department_id=department_id)
        
        total = queryset.count()
        active = queryset.filter(status='active').count()
        inactive = queryset.exclude(status='active').count()
        
        # New hires and resigned this month
        from datetime import datetime
        current_month = datetime.now().month
        current_year = datetime.now().year
        
        new_hires = queryset.filter(
            date_of_joining__month=current_month,
            date_of_joining__year=current_year
        ).count()
        
        # Resigned this month (approved resignations whose last working day falls this month)
        resigned_qs = EmployeeResignation.objects.filter(
            status='approved',
            resignation_date__month=current_month,
            resignation_date__year=current_year
        )
        if department_id:
            resigned_qs = resigned_qs.filter(employee__department_id=department_id)
        resigned = resigned_qs.count()
        
        by_department = queryset.values('department__name').annotate(
            count=Count('id')
        ).order_by('-count')
        
        # Rename department__name to department_name for frontend
        by_department_list = []
        for dept in by_department:
            by_department_list.append({
                'department_name': dept['department__name'] or 'General',
                'count': dept['count']
            })
        
        by_designation = queryset.values('designation__title').annotate(
            count=Count('id')
        ).order_by('-count')
        
        # Rename designation__title to designation_title for frontend
        by_designation_list = []
        for desig in by_designation:
            by_designation_list.append({
                'designation_title': desig['designation__title'] or 'Unknown',
                'count': desig['count']
            })
        
        by_employment_type = queryset.values('employment_type').annotate(
            count=Count('id')
        ).order_by('-count')
        
        return Response({
            'total_employees': total,
            'active_employees': active,
            'inactive_employees': inactive,
            'new_hires_this_month': new_hires,
            'resigned_this_month': resigned,
            'by_department': by_department_list,
            'by_designation': by_designation_list,
            'by_employment_type': list(by_employment_type)
        })


class HRLeaveReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        department_id = request.query_params.get('department_id')
        month = request.query_params.get('month')
        year = request.query_params.get('year')
        
        queryset = LeaveApplication.objects.all()
        
        if department_id:
            queryset = queryset.filter(employee__department_id=department_id)
        if month:
            queryset = queryset.filter(from_date__month=month)
        if year:
            queryset = queryset.filter(from_date__year=year)
        
        total = queryset.count()
        approved_qs = queryset.filter(status='approved')
        total_days = approved_qs.aggregate(total=Sum('total_days'))['total'] or 0
        
        by_status = queryset.values('status').annotate(
            count=Count('id')
        ).order_by('-count')
        
        by_type = queryset.values('leave_type__name').annotate(
            count=Count('id'),
            leave_type_name=F('leave_type__name')
        ).order_by('-count')
        
        by_department = queryset.values('employee__department__name').annotate(
            count=Count('id'),
            total_days=Sum('total_days', filter=Q(status='approved')),
            department_name=F('employee__department__name')
        ).order_by('-count')
        
        return Response({
            'total_applications': total,
            'total_days': total_days,
            'by_status': list(by_status),
            'by_type': list(by_type),
            'by_department': list(by_department)
        })


class HRPayrollReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        department_id = request.query_params.get('department_id')
        month = request.query_params.get('month')
        year = request.query_params.get('year')
        
        queryset = Payroll.objects.all()
        
        if department_id:
            queryset = queryset.filter(employee__department_id=department_id)
        if month:
            queryset = queryset.filter(month=month)
        if year:
            queryset = queryset.filter(year=year)
        
        total = queryset.count()
        # Money totals only count processed/paid payrolls (draft + cancelled excluded)
        finalized = queryset.filter(status__in=['processed', 'paid'])
        total_net_salary = finalized.aggregate(total=Sum('net_salary'))['total'] or 0
        total_earnings = finalized.aggregate(total=Sum('total_earnings'))['total'] or 0
        total_deductions = finalized.aggregate(total=Sum('total_deductions'))['total'] or 0
        total_leave_deduction = finalized.aggregate(total=Sum('leave_deduction'))['total'] or 0
        
        by_status = queryset.values('status').annotate(
            count=Count('id'),
            total_amount=Sum('net_salary')
        ).order_by('-count')
        
        by_department = finalized.values('employee__department__name').annotate(
            count=Count('id'),
            total_amount=Sum('net_salary'),
            total_deductions=Sum('total_deductions')
        ).order_by('-count')
        
        return Response({
            'total_payrolls': total,
            'total_net_salary': total_net_salary,
            'total_earnings': total_earnings,
            'total_deductions': total_deductions,
            'total_leave_deduction': total_leave_deduction,
            'by_status': list(by_status),
            'by_department': list(by_department)
        })

# Phase 5: Performance Management
class PerformanceCycleListCreateView(generics.ListCreateAPIView):
    queryset = PerformanceCycle.objects.all().order_by('-created_at')
    serializer_class = PerformanceCycleSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['academic_year', 'is_active']
    search_fields = ['name']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

class PerformanceCycleDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = PerformanceCycle.objects.all()
    serializer_class = PerformanceCycleSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

class PerformanceReviewListCreateView(generics.ListCreateAPIView):
    queryset = PerformanceReview.objects.all().order_by('-created_at')
    serializer_class = PerformanceReviewSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['employee', 'cycle', 'status']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        # Set the reviewer to the current user
        serializer.save(reviewer=self.request.user)

class PerformanceReviewDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = PerformanceReview.objects.all()
    serializer_class = PerformanceReviewSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrHRManager()]
        return [permissions.IsAuthenticated()]

class PerformanceReviewSubmitView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            review = PerformanceReview.objects.get(pk=pk)
            if review.status != 'draft':
                return Response({'detail': 'Only draft reviews can be submitted'}, status=status.HTTP_400_BAD_REQUEST)

            review.status = 'submitted'
            review.save()

            # Create audit log
            create_audit_log(
                user=request.user,
                action='SUBMIT',
                model_name='PerformanceReview',
                object_id=str(review.id),
                details=f'Submitted performance review for employee {review.employee.employee_id}'
            )

            return Response({'detail': 'Review submitted successfully'}, status=status.HTTP_200_OK)
        except PerformanceReview.DoesNotExist:
            return Response({'detail': 'Review not found'}, status=status.HTTP_404_NOT_FOUND)
