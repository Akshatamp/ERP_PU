from rest_framework import generics, permissions, status, filters
import random
import re
import uuid
import logging
from decimal import Decimal, InvalidOperation
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.db.models import Sum, Q, Count
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from django.http import HttpResponse
from django.utils.dateparse import parse_date
from .models import FeeComponent, FeeStructure, FeeAssignment, FeePayment, Scholarship, StudentScholarship, FeeRefund
from .signals import _inr, _fee_component_label
from .serializers import (
    FeeComponentSerializer, FeeStructureSerializer, FeeAssignmentSerializer,
    FeePaymentSerializer, ScholarshipSerializer, StudentScholarshipSerializer,
    FeeRefundSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal, IsSuperAdminOrAccountant, IsSuperAdminOrAccountantOrHOD
from accounts.models import CustomUser
from audit.utils import create_audit_log
from academic.models import AcademicYear, Program, CourseYear
from student.models import Student, StudentAcademicRecord
import datetime
from django.db.models.functions import TruncMonth, TruncYear
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from io import BytesIO

logger = logging.getLogger(__name__)

class IsAccountant(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role.name == 'accountant'

class FeeComponentListCreateView(generics.ListCreateAPIView):
    queryset = FeeComponent.objects.all()
    serializer_class = FeeComponentSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save()
        create_audit_log(user=self.request.user, action='CREATE', module='fee_component', description=f"Created fee component {serializer.data['code']}", request=self.request)

    def create(self, request, *args, **kwargs):
        """Override create to handle IntegrityError gracefully"""
        try:
            return super().create(request, *args, **kwargs)
        except Exception as e:
            # Check if it's a unique constraint error (now per-institution)
            if 'UNIQUE constraint failed' in str(e) or 'unique_fee_component_code_per_institution' in str(e):
                return Response(
                    {'detail': 'A fee component with this code already exists in your institution. Please use a unique code within your institution.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            # Re-raise other exceptions
            raise

class FeeComponentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = FeeComponent.objects.all()
    serializer_class = FeeComponentSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

class FeeStructureListCreateView(generics.ListCreateAPIView):
    queryset = FeeStructure.objects.all().order_by('-created_at')
    serializer_class = FeeStructureSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['academic_year', 'program', 'year_number', 'fee_component', 'is_active']

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
        create_audit_log(user=self.request.user, action='CREATE', module='fee_structure', description=f"Created fee structure", request=self.request)

class FeeStructureDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = FeeStructure.objects.all()
    serializer_class = FeeStructureSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

class FeeAssignmentListCreateView(generics.ListCreateAPIView):
    serializer_class = FeeAssignmentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'fee_structure', 'status', 'due_date']

    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'student':
            return FeeAssignment.objects.filter(student__user=user)
        if user.role.name == 'hod':
             return FeeAssignment.objects.filter(student__current_section__course_year__program__department__hod=user)
        return FeeAssignment.objects.all()

    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

class FeeAssignmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = FeeAssignment.objects.all()
    serializer_class = FeeAssignmentSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        """Override destroy to handle fee assignments with existing payments."""
        instance = self.get_object()

        # Check if there are any payments associated with this assignment
        payment_count = instance.payments.count()
        if payment_count > 0:
            return Response(
                {
                    'detail': f'Cannot delete fee assignment. There {"is" if payment_count == 1 else "are"} {payment_count} payment{"s" if payment_count > 1 else ""} associated with this assignment. Please delete the payments first.'
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        # If no payments exist, proceed with deletion
        return super().destroy(request, *args, **kwargs)

class StudentFeeAssignmentListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        course_year = request.query_params.get('course_year')
        academic_year = request.query_params.get('academic_year')
        search = request.query_params.get('search', '').strip()
        language = request.query_params.get('language')
        recently_enrolled = request.query_params.get('recently_enrolled') == 'true'

        # Resolve the selected course year so fee totals can be scoped to it
        # (a promoted student must not show Year-1 totals in the Year-2 view)
        selected_course_year = None
        if course_year:
            selected_course_year = CourseYear.objects.filter(pk=course_year).first()

        def scoped_fee_totals(student):
            """
            Return (total_assigned, total_paid), scoped to the selected course
            year's year_number + program when a year filter is present.
            """
            assignment_qs = FeeAssignment.objects.filter(student=student)
            payment_qs = FeePayment.objects.filter(student=student, status='successful')
            if selected_course_year:
                assignment_qs = assignment_qs.filter(
                    fee_structure__year_number=selected_course_year.year_number,
                    fee_structure__program=selected_course_year.program
                )
                payment_qs = payment_qs.filter(
                    fee_assignment__fee_structure__year_number=selected_course_year.year_number,
                    fee_assignment__fee_structure__program=selected_course_year.program
                )
            total_assigned = assignment_qs.aggregate(Sum('amount'))['amount__sum'] or 0
            total_paid = payment_qs.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
            return total_assigned, total_paid
        
        # Special handling for recently_enrolled without fees
        if recently_enrolled:
            # Get students who were recently enrolled but have no fee assignments
            students = Student.objects.select_related(
                'user', 'department', 'program', 'current_year', 'academic_year'
            ).filter(is_active=True).order_by('-created_at')[:10]
            
            data = []
            for student in students:
                total_assigned, total_paid = scoped_fee_totals(student)
                
                # Only include students with NO fee assignments
                if total_assigned == 0:
                    data.append({
                        'id': student.id,
                        'student_id': student.student_id,
                        'roll_number': student.roll_number,
                        'first_name': student.user.first_name,
                        'last_name': student.user.last_name,
                        'department': student.department.name if student.department else None,
                        'program': student.program_id,
                        'program_name': student.program.name if student.program else None,
                        'course_year': student.current_year.id if student.current_year else None,
                        'academic_year': student.academic_year.id if student.academic_year else None,
                        'current_year': student.current_year_id,
                        'current_year_number': student.current_year.year_number if student.current_year else None,
                        'total_assigned': float(total_assigned),
                        'total_paid': float(total_paid),
                        'created_at': student.created_at.isoformat() if student.created_at else None,
                    })
            
            return Response(data)

        # Get students with academic records
        records = StudentAcademicRecord.objects.select_related(
            'student__user', 'student__department', 'course_year', 'academic_year'
        )
        if course_year:
            records = records.filter(course_year_id=course_year)
        if academic_year:
            records = records.filter(academic_year_id=academic_year)
        if language:
            records = records.filter(
                student__subject_registrations__course_subject__is_elective=True,
                student__subject_registrations__course_subject__subject__code=language,
            ).distinct()

        # Get student IDs from academic records
        student_ids_with_records = records.values_list('student_id', flat=True)

        # Get students without academic records
        students_without_records = Student.objects.select_related(
            'user', 'department', 'program', 'current_year', 'academic_year'
        ).filter(is_active=True).exclude(id__in=student_ids_with_records)

        # Apply filters to students without records if provided
        if course_year:
            students_without_records = students_without_records.filter(current_year_id=course_year)
        if academic_year:
            students_without_records = students_without_records.filter(academic_year_id=academic_year)
        if language:
            students_without_records = students_without_records.filter(
                subject_registrations__course_subject__is_elective=True,
                subject_registrations__course_subject__subject__code=language,
            ).distinct()

        data = []

        # Process students with academic records
        for rec in records:
            student = rec.student

            # Apply search filter if provided
            if search:
                search_lower = search.lower()
                student_id_str = str(student.student_id or '').lower()
                roll_number_str = str(student.roll_number or '').lower()
                first_name_str = (student.user.first_name or '').lower()
                last_name_str = (student.user.last_name or '').lower()
                full_name_str = f"{first_name_str} {last_name_str}".strip()

                if not (search_lower in student_id_str or
                        search_lower in roll_number_str or
                        search_lower in first_name_str or
                        search_lower in last_name_str or
                        search_lower in full_name_str):
                    continue  # Skip this student if search doesn't match

            total_assigned, total_paid = scoped_fee_totals(student)

            data.append({
                'id': student.id,
                'student_id': student.student_id,
                'roll_number': student.roll_number,
                'first_name': student.user.first_name,
                'last_name': student.user.last_name,
                'department': student.department.name if student.department else None,
                'program': student.program_id,
                'program_name': student.program.name if student.program else None,
                'course_year': rec.course_year.id,
                'academic_year': rec.academic_year.id if rec.academic_year else None,
                'current_year': student.current_year_id,
                'current_year_number': student.current_year.year_number if student.current_year else None,
                'total_assigned': float(total_assigned),
                'total_paid': float(total_paid),
            })

        # Process students without academic records
        for student in students_without_records:
            # Apply search filter if provided
            if search:
                search_lower = search.lower()
                student_id_str = str(student.student_id or '').lower()
                roll_number_str = str(student.roll_number or '').lower()
                first_name_str = (student.user.first_name or '').lower()
                last_name_str = (student.user.last_name or '').lower()
                full_name_str = f"{first_name_str} {last_name_str}".strip()

                if not (search_lower in student_id_str or
                        search_lower in roll_number_str or
                        search_lower in first_name_str or
                        search_lower in last_name_str or
                        search_lower in full_name_str):
                    continue  # Skip this student if search doesn't match

            total_assigned, total_paid = scoped_fee_totals(student)

            data.append({
                'id': student.id,
                'student_id': student.student_id,
                'roll_number': student.roll_number,
                'first_name': student.user.first_name,
                'last_name': student.user.last_name,
                'department': student.department.name if student.department else None,
                'program': student.program_id,
                'program_name': student.program.name if student.program else None,
                'course_year': student.current_year.id if student.current_year else None,
                'academic_year': student.academic_year.id if student.academic_year else None,
                'current_year': student.current_year_id,
                'current_year_number': student.current_year.year_number if student.current_year else None,
                'total_assigned': float(total_assigned),
                'total_paid': float(total_paid),
            })

        return Response(data)


def _pending_fee_summary(student, limit=5):
    """Summarize a student's open fee assignments.

    Returns ``(line_items, total_remaining, truncated, open_count)`` where
    ``line_items`` is a list of ``(label, remaining_balance)`` pairs capped at
    ``limit`` and ``total_remaining`` is the full outstanding across all open
    assignments.
    """
    open_assignments = FeeAssignment.objects.filter(student=student).exclude(
        status__in=['paid', 'waived', 'refunded']
    ).select_related('fee_structure', 'fee_structure__fee_component').order_by('id')

    total = Decimal('0')
    items = []
    count = 0
    for assignment in open_assignments:
        count += 1
        balance = assignment.remaining_balance
        total += balance
        if assignment.fee_structure and len(items) < limit:
            items.append((_fee_component_label(assignment.fee_structure), balance))
    return items, total, count > limit, count


class FeePendingReminderView(APIView):
    """
    Send a per-student pending-fee reminder (in-app + email).

    The message lists the open fee items and the total outstanding amount, so
    the student/parent sees the exact remaining balance (e.g. Rs 30,000). The
    fee summary UI calls this endpoint, which sends in-app + email, then offers
    a "Send WhatsApp" re-send action with the returned notification id. Only
    finance roles may trigger reminders.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = self.request.user
        if user.role.name not in ['super_admin', 'admin_staff', 'accountant'] and not user.is_superuser:
            raise permissions.exceptions.PermissionDenied(
                "Only accountants and admins can send fee reminders."
            )

        student_id = request.data.get('student_id')
        if not student_id:
            return Response({"error": "student_id is required."}, status=status.HTTP_400_BAD_REQUEST)

        student = get_object_or_404(Student, id=student_id)

        if not student.user_id:
            return Response(
                {"error": "This student has no linked user account to notify."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from notification.models import Notification
        from utils.messages import fee_pending_message

        line_items, total_remaining, truncated, open_count = _pending_fee_summary(student)

        if open_count == 0:
            return Response(
                {"message": "No pending fees to remind about.", "notification_id": None},
                status=status.HTTP_200_OK,
            )

        student_name = student.user.get_full_name() or student.student_id

        # Get the earliest due date from pending fee assignments for the template
        from fees.models import FeeAssignment
        earliest_due = FeeAssignment.objects.filter(
            student=student, status__in=['pending', 'partially_paid']
        ).order_by('due_date').first()
        due_date = earliest_due.due_date.strftime('%d %b %Y') if earliest_due and earliest_due.due_date else 'soon'

        notification = Notification.objects.create(
            title="Pending Fees Reminder",
            message=fee_pending_message(student_name, line_items, total_remaining, truncated=truncated),
            notification_type='fee',
            priority='high',
            sent_by=user,
            target_users=[student.user_id],
            target_roles=['super_admin', 'admin_staff', 'accountant'],
            whatsapp_audience='target_users_only',
            sent_at=timezone.now(),
        )

        try:
            from utils.email import send_email_notification, context_rows
            result = send_email_notification(
                notification,
                context={
                    "context_rows": context_rows({
                        "Student": student_name,
                        "Pending Items": ", ".join(
                            f"{label} ({_inr(amount)})" for label, amount in line_items
                        ) or "pending fees",
                        "Total Outstanding": _inr(total_remaining),
                    }),
                    "cta_label": "Pay Online",
                },
            )
            if not result.get("success"):
                logger.warning(
                    "Reminder email for notification %s did not succeed: %s",
                    notification.pk, result.get("error"),
                )
        except Exception:
            logger.exception("Fee reminder email failed for notification %s", notification.pk)

        # Send WhatsApp template for fee due reminder
        whatsapp_result = None
        try:
            from utils.whatsapp import send_notification_via_whatsapp
            from utils.whatsapp_templates import FEE_DUE_REMINDER
            # Approved template body has three variables:
            # "Dear {{1}}, a reminder that your fee of {{2}} is due on {{3}}."
            whatsapp_result = send_notification_via_whatsapp(
                notification, force=True,
                template_name=FEE_DUE_REMINDER,
                template_params=[student_name, _inr(total_remaining), due_date],
            )
            if not whatsapp_result.get("success"):
                logger.warning(
                    "Fee reminder WhatsApp for notification %s did not succeed: %s",
                    notification.pk, whatsapp_result.get("error"),
                )
        except Exception as e:
            logger.exception("Fee reminder WhatsApp failed for notification %s", notification.pk)
            whatsapp_result = {"success": False, "error": str(e)}

        create_audit_log(
            user=user,
            action='CREATE',
            module='fee_reminder',
            description=f"Sent pending fee reminder to {student_name} ({student.student_id})",
            request=request,
        )

        return Response({
            "message": "Fee reminder sent.",
            "notification_id": notification.pk,
            "student_id": student.id,
            "total_remaining": float(total_remaining),
            "whatsapp": whatsapp_result,
        }, status=status.HTTP_201_CREATED)


class FeePendingReminderBulkView(APIView):
    """Send pending-fee reminders (with total outstanding) to many students.

    Processes a chunk of students per request (``limit``, default 20) so a
    large cohort cannot time out a single HTTP call; the client loops with
    ``offset`` until ``done`` is true. One notification per student is created
    with in-app + email delivery. Students reminded within the cooldown
    window are skipped unless ``force`` is set, so a retry after a timed-out
    request (or a double click) never spams families. Set ``send_email`` to also
    email each reminder.
    """
    permission_classes = [permissions.IsAuthenticated]
    DEFAULT_LIMIT = 20
    MAX_LIMIT = 50
    # Re-sending the same pending-fee reminder within this window is skipped by
    # default so a retry after a timed-out request (or a double click) does not
    # spam every family. ``force`` bypasses it.
    COOLDOWN_DAYS = 7

    def post(self, request):
        user = self.request.user
        if user.role.name not in ['super_admin', 'admin_staff', 'accountant'] and not user.is_superuser:
            raise permissions.exceptions.PermissionDenied(
                "Only accountants and admins can send fee reminders."
            )

        from notification.models import Notification
        from utils.messages import fee_pending_message
        from utils.notify import (
            notification_recipient_ids,
            run_parallel,
        )
        from institution.models import get_current_institution

        try:
            offset = max(int(request.data.get('offset', 0) or 0), 0)
        except (TypeError, ValueError):
            offset = 0
        try:
            limit = int(request.data.get('limit', self.DEFAULT_LIMIT) or self.DEFAULT_LIMIT)
        except (TypeError, ValueError):
            limit = self.DEFAULT_LIMIT
        limit = max(1, min(limit, self.MAX_LIMIT))
        send_email = bool(request.data.get('send_email', False))

        section_id = request.data.get('section_id')
        program_id = request.data.get('program_id')
        academic_year_id = request.data.get('academic_year_id')

        students_qs = Student.objects.filter(is_active=True).exclude(user_id=None)
        if section_id:
            students_qs = students_qs.filter(current_section_id=section_id)
        if program_id:
            students_qs = students_qs.filter(program_id=program_id)
        if academic_year_id:
            students_qs = students_qs.filter(academic_year_id=academic_year_id)
        students_qs = students_qs.filter(
            fee_assignments__status__in=['pending', 'partially_paid']
        ).distinct().order_by('id')

        total_students = students_qs.count()
        batch = list(students_qs[offset:offset + limit])

        force = str(request.data.get('force', '')).lower() in ('1', 'true', 'yes', 'on')
        recent_user_ids = set()
        if not force:
            cutoff = timezone.now() - datetime.timedelta(days=self.COOLDOWN_DAYS)
            recent_user_ids = notification_recipient_ids(
                'fee', 'Pending Fees Reminder', since=cutoff
            )

        institution = get_current_institution()

        def make_job(student):
            def job():
                if student.user_id in recent_user_ids:
                    return {'skipped': True}
                line_items, total_remaining, truncated, open_count = _pending_fee_summary(student)
                if open_count == 0:
                    return {'no_pending': True}
                student_name = student.user.get_full_name() or student.student_id

                # Get the earliest due date from pending fee assignments for the template
                from fees.models import FeeAssignment
                earliest_due = FeeAssignment.objects.filter(
                    student=student, status__in=['pending', 'partially_paid']
                ).order_by('due_date').first()
                due_date = earliest_due.due_date.strftime('%d %b %Y') if earliest_due and earliest_due.due_date else 'soon'

                notification = Notification.objects.create(
                    title="Pending Fees Reminder",
                    message=fee_pending_message(student_name, line_items, total_remaining, truncated=truncated),
                    notification_type='fee',
                    priority='high',
                    sent_by=user,
                    target_users=[student.user_id],
                    target_roles=['super_admin', 'admin_staff', 'accountant'],
                    whatsapp_audience='target_users_only',
                    sent_at=timezone.now(),
                )

                if send_email:
                    try:
                        from utils.email import send_email_notification, context_rows
                        send_email_notification(
                            notification,
                            context={
                                "context_rows": context_rows({
                                    "Student": student_name,
                                    "Total Outstanding": _inr(total_remaining),
                                }),
                                "cta_label": "Pay Online",
                            },
                        )
                    except Exception:
                        logger.exception("Bulk reminder email failed for notification %s", notification.pk)

                # Send WhatsApp template for fee due reminder
                try:
                    from utils.whatsapp import send_notification_via_whatsapp
                    from utils.whatsapp_templates import FEE_DUE_REMINDER
                    # Approved template body has three variables:
                    # "Dear {{1}}, a reminder that your fee of {{2}} is due on {{3}}."
                    whatsapp_result = send_notification_via_whatsapp(
                        notification, force=True,
                        template_name=FEE_DUE_REMINDER,
                        template_params=[student_name, _inr(total_remaining), due_date],
                    )
                    if not whatsapp_result.get("success"):
                        logger.warning(
                            "Bulk fee reminder WhatsApp for notification %s did not succeed: %s",
                            notification.pk, whatsapp_result.get("error"),
                        )
                except Exception:
                    logger.exception("Bulk fee reminder WhatsApp failed for notification %s", notification.pk)

                return {'notification_id': notification.pk}
            return job

        notification_ids = []
        sent = 0
        failed = 0
        without_phone = 0
        no_pending = 0
        skipped = 0

        for result in run_parallel(institution, [make_job(s) for s in batch]):
            if not result:
                failed += 1
                continue
            if result.get('skipped'):
                skipped += 1
                continue
            if result.get('no_pending'):
                no_pending += 1
                continue
            notification_ids.append(result['notification_id'])
            sent += 1

        processed = len(batch)
        next_offset = offset + processed
        done = next_offset >= total_students

        create_audit_log(
            user=user,
            action='CREATE',
            module='fee_reminder',
            description=f"Bulk pending fee reminders: processed {processed} students (offset {offset})",
            request=request,
        )

        return Response({
            "done": done,
            "total_students": total_students,
            "offset": offset,
            "next_offset": next_offset,
            "processed": processed,
            "sent": sent,
            "failed": failed,
            "without_phone": without_phone,
            "no_pending": no_pending,
            "skipped": skipped,
            "notification_ids": notification_ids,
        }, status=status.HTTP_200_OK)


class FeeAssignmentBulkCreateView(APIView):
    permission_classes = [IsSuperAdminOrAccountant]

    @transaction.atomic
    def post(self, request):
        program_id = request.data.get('program_id')
        year_number = request.data.get('year_number')
        academic_year_id = request.data.get('academic_year_id')

        structures = FeeStructure.objects.filter(program_id=program_id, year_number=year_number, academic_year_id=academic_year_id, is_active=True)
        # Target students by their CURRENT course year so promoted students
        # (e.g. now in Year 2) are not bulk-assigned Year-1 fees
        students = Student.objects.filter(
            current_year__program_id=program_id,
            current_year__year_number=year_number
        )
        
        count = 0
        for student in students:
            for struct in structures:
                FeeAssignment.objects.get_or_create(
                    student=student,
                    fee_structure=struct,
                    defaults={
                        'amount': struct.amount,
                        'original_amount': struct.amount,
                        'due_date': struct.due_date,
                        'assigned_by': request.user
                    }
                )
                count += 1
                
        create_audit_log(user=request.user, action='CREATE', module='fee_assignment', description=f"Bulk assigned {count} fees", request=request)
        return Response({"message": f"Successfully assigned {count} fee records."})

class FeeAssignmentBulkAssignStudentsView(APIView):
    """Assign selected fee structures to a specific list of students.

    Unlike the per-(student, structure) POST flow, this endpoint applies the
    whole assignment set inside a single transaction: either every selected
    fee structure is assigned to every selected student, or none is. This
    prevents the silent partial assignments seen when a batch is interrupted.
    """
    permission_classes = [IsSuperAdminOrAccountant]

    @transaction.atomic
    def post(self, request):
        student_ids = request.data.get('student_ids') or request.data.get('students')
        assignment_items = request.data.get('assignments') or request.data.get('fee_structures')
        concession_reason = request.data.get('concession_reason', '') or ''

        if not isinstance(student_ids, list) or not student_ids:
            return Response({"error": "student_ids must be a non-empty list."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(assignment_items, list) or not assignment_items:
            return Response({"error": "assignments must be a non-empty list."}, status=status.HTTP_400_BAD_REQUEST)

        # Normalize + validate the requested fee structures before touching the DB
        items = []
        for item in assignment_items:
            if not isinstance(item, dict):
                return Response({"error": "Each assignment must be an object with 'fee_structure' and optional 'concession_amount'."}, status=status.HTTP_400_BAD_REQUEST)
            try:
                fs_id = int(item.get('fee_structure') or item.get('fee_structure_id'))
                concession = Decimal(str(item.get('concession_amount') or 0))
                if concession < 0:
                    return Response({"error": f"Concession amount cannot be negative for fee structure {fs_id}."}, status=status.HTTP_400_BAD_REQUEST)
            except (TypeError, ValueError, InvalidOperation):
                return Response({"error": "Each assignment must have a valid numeric 'fee_structure' id."}, status=status.HTTP_400_BAD_REQUEST)
            items.append({'fee_structure_id': fs_id, 'concession_amount': concession})

        # Load records through the institution-aware default managers
        student_qs = list(Student.objects.filter(pk__in=student_ids))
        structure_qs = list(FeeStructure.objects.filter(pk__in=[i['fee_structure_id'] for i in items]))

        missing_students = [sid for sid in student_ids if not any(s.id == int(sid) for s in student_qs)]
        structure_map = {fs.id: fs for fs in structure_qs}
        missing_structures = [i['fee_structure_id'] for i in items if i['fee_structure_id'] not in structure_map]

        if missing_students or missing_structures:
            return Response({
                "error": "Some selected records could not be found.",
                "missing_student_ids": missing_students,
                "missing_fee_structure_ids": missing_structures,
            }, status=status.HTTP_400_BAD_REQUEST)

        created_count = 0
        skipped_count = 0
        for item in items:
            structure = structure_map[item['fee_structure_id']]
            concession_amount = FeeAssignmentSerializer._clamped_concession(item['concession_amount'], structure)
            for student in student_qs:
                existing = FeeAssignment.objects.filter(student=student, fee_structure=structure).first()
                if existing:
                    # Fee heads are frozen once assigned — never overwrite terms.
                    skipped_count += 1
                    continue
                FeeAssignment.objects.create(
                    student=student,
                    fee_structure=structure,
                    amount=structure.amount - concession_amount,
                    original_amount=structure.amount,
                    concession_amount=concession_amount,
                    concession_reason=concession_reason,
                    due_date=structure.due_date,
                    status='pending',
                    assigned_by=request.user,
                )
                created_count += 1

        create_audit_log(
            user=request.user, action='CREATE', module='fee_assignment',
            description=f"Assigned {len(assignment_items)} fee structure(s) to {len(student_ids)} student(s) "
                        f"({created_count} created, {skipped_count} skipped as already assigned)",
            request=request
        )
        return Response({
            "message": f"{created_count} fee assignment(s) created, {skipped_count} skipped (already assigned).",
            "created": created_count,
            "skipped": skipped_count,
        })

class FeePaymentListCreateView(generics.ListCreateAPIView):
    serializer_class = FeePaymentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'fee_assignment', 'payment_mode', 'status', 'receipt_number']
    ordering = ['-payment_date']

    def get_queryset(self):
        user = self.request.user
        qs = FeePayment.objects.all().order_by('-payment_date')
        if user.role.name == 'student':
            qs = qs.filter(student__user=user)
        
        academic_year_id = self.request.query_params.get('academic_year_id')
        department_id = self.request.query_params.get('department_id')
        from_date = self.request.query_params.get('from_date')
        to_date = self.request.query_params.get('to_date')
        payment_mode = self.request.query_params.get('payment_mode')
        
        if academic_year_id:
            qs = qs.filter(fee_assignment__fee_structure__academic_year_id=academic_year_id)
        if department_id:
            qs = qs.filter(student__department_id=department_id)
        # Use aware datetime bounds: MySQL CONVERT_TZ/__date can return NULL when tz tables are missing.
        tz = timezone.get_current_timezone()
        if from_date:
            d = parse_date(from_date)
            if d:
                start = timezone.make_aware(datetime.datetime.combine(d, datetime.time.min), tz)
                qs = qs.filter(payment_date__gte=start)
        if to_date:
            d = parse_date(to_date)
            if d:
                end = timezone.make_aware(datetime.datetime.combine(d, datetime.time.max), tz)
                qs = qs.filter(payment_date__lte=end)
        if payment_mode:
            qs = qs.filter(payment_mode=payment_mode)
        
        return qs

    @transaction.atomic
    def perform_create(self, serializer):
        from django.db import IntegrityError
        from .models import FeePayment, FeeAssignment

        user = self.request.user
        if user.role.name not in ['super_admin', 'accountant']:
            raise permissions.exceptions.PermissionDenied("Only accountants can collect fees.")

        # Check if this is a bulk payment (payment_components present)
        payment_components = serializer.validated_data.get('payment_components')
        
        if payment_components:
            # Bulk payment - serializer handles receipt generation for each component
            transaction_id = serializer.validated_data.get('transaction_id')
            # transaction_id is optional; the DB column is NOT NULL, so pass an
            # empty string when the client omits it (the UI always sends one)
            # Don't pass receipt_number to serializer.save() - serializer generates unique receipts for each component
            payment = serializer.save(collected_by=user, transaction_id=transaction_id or '')

            # Bulk payments share one receipt number; expose a single
            # notification id (the first component's receipt notification).
            if payment and payment.pk:
                self._last_created_payment = payment

            # Update all affected assignment statuses (for bulk payments)
            for component in payment_components:
                fee_assignment_id = component['fee_assignment']
                try:
                    assignment = FeeAssignment.objects.get(id=fee_assignment_id)
                    total_paid = assignment.paid_amount
                    if total_paid >= assignment.amount:
                        assignment.status = 'paid'
                    elif total_paid > 0:
                        assignment.status = 'partially_paid'
                    assignment.save()
                except FeeAssignment.DoesNotExist:
                    pass
            
            # Use the first payment's receipt for logging
            create_audit_log(user=user, action='CREATE', module='fee_payment', 
                           description=f"Collected bulk payment with receipt {payment.receipt_number}", request=self.request)
            
            create_audit_log(user=user, action='CREATE', module='fee_payment', 
                           description=f"Collected bulk payment with receipt {payment.receipt_number}", request=self.request)
        else:
            # Single payment (legacy behavior)
            # Generate unique receipt number with improved retry logic
            date_str = timezone.now().strftime('%Y%m%d')
            receipt = None

            # Try to generate a unique receipt number
            for attempt in range(50):
                # Use UUID portion + random for guaranteed uniqueness
                uuid_part = uuid.uuid4().hex[:6].upper()
                random_part = random.randint(1000, 9999)
                receipt = f"REC-{date_str}-{uuid_part}{random_part}"

                if not FeePayment.objects.filter(receipt_number=receipt).exists():
                    break

            if not receipt or FeePayment.objects.filter(receipt_number=receipt).exists():
                return Response(
                    {"detail": "Failed to generate unique receipt number. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )

            fee_assignment = serializer.validated_data.get('fee_assignment')
            student = fee_assignment.student if fee_assignment else None
            # Only record a transaction id when one was actually supplied.
            # Cash payments previously fell back to the receipt number, which
            # then showed up as a meaningless "Transaction ID" on reports.
            transaction_id = serializer.validated_data.get('transaction_id') or ''
            # For single payments, pass receipt_number (not handled by serializer)
            # Don't pass student - it's already in validated_data from DRF deserialization
            payment = serializer.save(receipt_number=receipt, collected_by=user, transaction_id=transaction_id)
            
            if payment and payment.pk:
                self._last_created_payment = payment

            assignment = payment.fee_assignment
            total_paid = assignment.paid_amount
            if total_paid >= assignment.amount:
                assignment.status = 'paid'
            elif total_paid > 0:
                assignment.status = 'partially_paid'
            assignment.save()
            
            create_audit_log(user=user, action='CREATE', module='fee_payment', description=f"Collected payment {receipt}", request=self.request)

        return payment

    def create(self, request, *args, **kwargs):
        """Create a fee payment and expose the receipt notification id for the
        button-driven WhatsApp send."""
        self._last_created_payment = None
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        response = Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

        if self._last_created_payment is not None:
            from .signals import _PAYMENT_NOTIFICATION_IDS
            notification_id = _PAYMENT_NOTIFICATION_IDS.pop(self._last_created_payment.pk, None)
            response.data['notification_id'] = notification_id

        return response

class FeePaymentDetailView(generics.RetrieveAPIView):
    queryset = FeePayment.objects.all()
    serializer_class = FeePaymentSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        # Students can only view their own payments
        if user.role.name == 'student' and obj.student.user != user:
             self.permission_denied(self.request)
        return obj

class StudentFeeSummaryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        student_id = request.query_params.get('student_id')
        if not student_id:
            if request.user.role.name == 'student':
                # A student login without a linked Student row gets a clean
                # 400, not a 500 (RelatedObjectDoesNotExist).
                student = getattr(request.user, 'student_profile', None)
                if student is None:
                    return Response(
                        {"error": "No student profile is linked to this account"},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            else:
                 return Response({"error": "student_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        else:
             student = get_object_or_404(Student, id=student_id)

        assignments = FeeAssignment.objects.filter(student=student).select_related(
            'fee_structure__academic_year', 'fee_structure__program', 'fee_structure__fee_component'
        ).prefetch_related('payments__refunds')
        total_fee = float(assignments.aggregate(Sum('amount'))['amount__sum'] or 0)
        total_paid = sum(float(a.paid_amount) for a in assignments)

        # Get payment history
        payments = FeePayment.objects.filter(student=student).order_by('-payment_date')
        payments_data = FeePaymentSerializer(payments, many=True).data

        # Get refund history
        refunds = FeeRefund.objects.filter(student=student).order_by('-created_at')
        refunds_data = FeeRefundSerializer(refunds, many=True).data
        total_refunded = float(FeeRefund.objects.filter(
            student=student,
            status__in=['approved', 'processed']
        ).aggregate(total=Sum('refund_amount'))['total'] or 0)

        # Calculate carried-forward breakdown
        current_year = student.current_year
        carried_forward_total = 0  # Unpaid fees from previous years
        current_year_total = 0     # Total assigned fees for current year
        current_year_unpaid = 0    # Unpaid fees for current year
        breakdown_by_year = []

        if current_year:
            # Group assignments by year
            year_groups = {}
            for assignment in assignments:
                # Skip if fee_structure is None
                if not assignment.fee_structure:
                    continue

                year_number = assignment.fee_structure.year_number or 0
                year_name = f"Year {year_number}"
                original = float(assignment.original_amount) if assignment.original_amount else 0
                current = float(assignment.amount) if assignment.amount else 0
                paid = float(assignment.paid_amount) if hasattr(assignment, 'paid_amount') else 0
                unpaid = max(0, current - paid)  # Unpaid amount for this assignment

                # Initialize year group if not exists
                if year_number not in year_groups:
                    year_groups[year_number] = {
                        'year_number': year_number,
                        'year_name': year_name,
                        'total_assigned': 0,
                        'total_paid': 0,
                        'total_unpaid': 0
                    }

                year_groups[year_number]['total_assigned'] += current
                year_groups[year_number]['total_paid'] += paid
                year_groups[year_number]['total_unpaid'] += unpaid

            # Build breakdown from grouped data
            for year_num, year_data in sorted(year_groups.items()):
                year_breakdown = {
                    'year_number': year_data['year_number'],
                    'year_name': year_data['year_name'],
                    'total_assigned': year_data['total_assigned'],
                    'carried_forward_amount': year_data['total_unpaid'],
                    'is_carried_forward': year_data['total_unpaid'] > 0
                }
                breakdown_by_year.append(year_breakdown)

                # If this is a previous year (less than current), add unpaid to carried forward
                if year_num < current_year.year_number:
                    carried_forward_total += year_data['total_unpaid']
                # If this is current year, add total assigned and unpaid
                elif year_num == current_year.year_number:
                    current_year_total += year_data['total_assigned']
                    current_year_unpaid += year_data['total_unpaid']

        # Total Balance = Previous year unpaid + Current year unpaid (no double subtraction of paid)
        total_balance = carried_forward_total + current_year_unpaid
        total_payable = carried_forward_total + current_year_total

        # Per-course-year stats so the UI Year 1 / Year 2 toggle can drive the
        # summary cards (assigned/paid/balance/refunded scoped to that year)
        year_stats = {}
        for assignment in assignments:
            if not assignment.fee_structure:
                continue
            year_number = str(assignment.fee_structure.year_number)
            stats = year_stats.setdefault(year_number, {
                'year_label': assignment.fee_structure.year_label,
                'total_assigned': 0.0,
                'total_paid': 0.0,
                'total_refunded': 0.0,
                'total_balance': 0.0,
            })
            assigned = float(assignment.amount) if assignment.amount else 0.0
            paid = float(assignment.paid_amount) if hasattr(assignment, 'paid_amount') else 0.0
            stats['total_assigned'] += assigned
            stats['total_paid'] += paid

        refunds_by_year = FeeRefund.objects.filter(
            student=student,
            status__in=['approved', 'processed'],
            fee_payment__fee_assignment__fee_structure__isnull=False,
        ).values(
            'fee_payment__fee_assignment__fee_structure__year_number'
        ).annotate(total=Sum('refund_amount'))
        for row in refunds_by_year:
            year_number = str(row['fee_payment__fee_assignment__fee_structure__year_number'])
            stats = year_stats.setdefault(year_number, {
                'year_label': f"Year {year_number}",
                'total_assigned': 0.0,
                'total_paid': 0.0,
                'total_refunded': 0.0,
                'total_balance': 0.0,
            })
            stats['total_refunded'] += float(row['total'] or 0)

        for stats in year_stats.values():
            stats['total_assigned'] = round(stats['total_assigned'], 2)
            stats['total_paid'] = round(stats['total_paid'], 2)
            stats['total_refunded'] = round(stats['total_refunded'], 2)
            stats['total_balance'] = round(stats['total_assigned'] - stats['total_paid'], 2)

        return Response({
            "total_assigned": total_fee,
            "total_paid": total_paid,
            "total_refunded": total_refunded,
            "total_fee": total_fee,
            "total_pending": float(total_fee) - float(total_paid),
            "total_balance": total_balance,
            "current_year_number": current_year.year_number if current_year else None,
            "year_stats": year_stats,
            "fee_assignments": FeeAssignmentSerializer(assignments, many=True).data,
            "payments": payments_data,
            "refunds": refunds_data,
            "fee_breakdown": {
                "previous_pending": carried_forward_total,
                "current_year_assigned": current_year_total,
                "current_year_unpaid": current_year_unpaid,
                "total_payable": total_payable,
                "total_balance": total_balance,
                "breakdown_by_year": breakdown_by_year
            }
        })

class FeeDueReportView(APIView):
    permission_classes = [IsSuperAdminOrAccountantOrHOD]

    def get(self, request):
        program_id = request.query_params.get('program_id')
        assignments = FeeAssignment.objects.exclude(status='paid')
        if program_id:
            assignments = assignments.filter(fee_structure__program_id=program_id)
            
        student_dues = assignments.values('student', 'student__user__first_name', 'student__user__last_name', 'student__student_id').annotate(
            total_due=Sum('amount'),
            # Note: Complex aggregation for paid per student might need a loop or separate query
        )
        
        data = []
        for student in student_dues:
            s_assignments = FeeAssignment.objects.filter(student_id=student['student'], status__in=['pending', 'partially_paid'])
            paid = sum(a.paid_amount for a in s_assignments)
            data.append({
                "student_id": student['student__student_id'],
                "student_name": f"{student['student__user__first_name']} {student['student__user__last_name']}",
                "total_fee": student['total_due'],
                "total_paid": paid,
                "balance": student['total_due'] - paid
            })
            
        return Response(data)

class DailyCollectionReportView(APIView):
    permission_classes = [IsSuperAdminOrAccountant]

    def get(self, request):
        date_str = request.query_params.get('date', timezone.now().date().isoformat())
        payments = FeePayment.objects.filter(payment_date__date=date_str, status='successful')
        total = payments.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        by_mode = payments.values('payment_mode').annotate(total=Sum('amount_paid'))
        
        return Response({
            "date": date_str,
            "total_collection": total,
            "by_mode": by_mode
        })

class RevenueReportView(APIView):
    permission_classes = [IsSuperAdmin | IsAccountant | IsPrincipal]

    def get(self, request):

        academic_year = request.query_params.get("academic_year_id")
        department = request.query_params.get("department_id")
        from_date = request.query_params.get("from_date")
        to_date = request.query_params.get("to_date")
        payment_mode = request.query_params.get("payment_mode")

        payments = FeePayment.objects.filter(status="successful")

        # Academic Year
        if academic_year:
            payments = payments.filter(
                fee_assignment__fee_structure__academic_year_id=academic_year
            )

        # Department
        if department:
            payments = payments.filter(
                student__department_id=department
            )

        # Payment Mode
        if payment_mode:
            payments = payments.filter(
                payment_mode=payment_mode
            )

        # Date range: use aware datetime bounds (avoids MySQL CONVERT_TZ/__date returning NULL when tz tables are missing).
        tz = timezone.get_current_timezone()
        start_dt = end_dt = None
        if from_date:
            d = parse_date(from_date)
            if d:
                start_dt = timezone.make_aware(datetime.datetime.combine(d, datetime.time.min), tz)
                payments = payments.filter(payment_date__gte=start_dt)
        if to_date:
            d = parse_date(to_date)
            if d:
                end_dt = timezone.make_aware(datetime.datetime.combine(d, datetime.time.max), tz)
                payments = payments.filter(payment_date__lte=end_dt)

        total_revenue = (
            payments.aggregate(total=Sum("amount_paid"))["total"] or 0
        )

        total_transactions = payments.count()

        # Calculate refunds with same filters
        refunds = FeeRefund.objects.filter(status__in=['approved', 'processed'])
        if academic_year:
            refunds = refunds.filter(fee_payment__fee_assignment__fee_structure__academic_year_id=academic_year)
        if department:
            refunds = refunds.filter(student__department_id=department)
        if start_dt:
            refunds = refunds.filter(created_at__gte=start_dt)
        if end_dt:
            refunds = refunds.filter(created_at__lte=end_dt)

        total_refunded = refunds.aggregate(total=Sum('refund_amount'))['total'] or 0
        net_revenue = total_revenue - total_refunded

        refund_transactions = FeeRefundSerializer(refunds.order_by('-created_at'), many=True).data

        payment_modes = payments.values(
            "payment_mode"
        ).annotate(
            total=Sum("amount_paid")
        )

        monthly = payments.annotate(
            month=TruncMonth("payment_date", tzinfo=datetime.timezone.utc)
        ).values(
            "month"
        ).annotate(
            total=Sum("amount_paid")
        ).order_by("month")

        yearly = payments.annotate(
            year=TruncYear("payment_date", tzinfo=datetime.timezone.utc)
        ).values(
            "year"
        ).annotate(
            total=Sum("amount_paid")
        ).order_by("year")

        by_program = payments.values(
            "fee_assignment__fee_structure__program__name"
        ).annotate(
            total=Sum("amount_paid")
        )

        by_component = payments.values(
            "fee_assignment__fee_structure__fee_component__name"
        ).annotate(
            total=Sum("amount_paid")
        )

        return Response({

            "total_revenue": total_revenue,

            "total_refunded": total_refunded,

            "net_revenue": net_revenue,

            "total_transactions": total_transactions,

            "payment_mode_breakdown": list(payment_modes),

            "revenue_by_month": list(monthly),

            "revenue_by_year": list(yearly),

            "by_program": list(by_program),

            "by_component": list(by_component),
            "refund_transactions": refund_transactions

        })

class ScholarshipListCreateView(generics.ListCreateAPIView):
    queryset = Scholarship.objects.all()
    serializer_class = ScholarshipSerializer
    
    def get_permissions(self):
        if getattr(self.request, 'method', None) == 'POST':
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

class ScholarshipDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Scholarship.objects.all()
    serializer_class = ScholarshipSerializer

    def get_permissions(self):
        if getattr(self.request, 'method', None) in ['PUT', 'PATCH', 'DELETE']:
            return [IsSuperAdminOrAccountant()]
        return [permissions.IsAuthenticated()]

class StudentScholarshipListCreateView(generics.ListCreateAPIView):
    serializer_class = StudentScholarshipSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'student':
            return StudentScholarship.objects.filter(student__user=user)
        return StudentScholarship.objects.all()

class StudentScholarshipApproveView(APIView):
    permission_classes = [IsSuperAdminOrAccountant]

    @transaction.atomic
    def post(self, request, pk):
        ss = get_object_or_404(StudentScholarship, pk=pk)
        ss.status = 'approved'
        ss.approved_by = request.user
        ss.approved_at = timezone.now()
        ss.save()
        
        # Apply concession to Tuition Fee assignment, but only while the
        # assignment is unpaid — fee heads are frozen once money is collected.
        tuition_assignment = FeeAssignment.objects.filter(student=ss.student, fee_structure__fee_component__code='TUITION').first()
        concession_applied = False
        if tuition_assignment and not tuition_assignment.payments.filter(status='successful').exists():
            tuition_assignment.concession_amount += ss.concession_amount
            tuition_assignment.concession_reason = f"Scholarship: {ss.scholarship.name}"
            tuition_assignment.amount -= ss.concession_amount
            tuition_assignment.save()
            concession_applied = True

        if concession_applied:
            return Response({"message": "Scholarship approved and fee adjusted."})
        return Response({
            "message": "Scholarship approved.",
            "note": "Concession not applied to the tuition fee assignment because it has already been paid.",
        })

class FeeRefundListCreateView(generics.ListCreateAPIView):
    serializer_class = FeeRefundSerializer
    
    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'student':
            return FeeRefund.objects.filter(student__user=user)
        return FeeRefund.objects.all()

class FeeRefundDetailView(generics.RetrieveAPIView):
    queryset = FeeRefund.objects.all()
    serializer_class = FeeRefundSerializer

class FeeRefundProcessView(APIView):
    permission_classes = [IsSuperAdminOrAccountant]

    @transaction.atomic
    def post(self, request, pk):
        refund = get_object_or_404(FeeRefund, pk=pk)
        action = request.data.get('action')

        # Validate current status
        if refund.status not in ['requested', 'approved']:
            return Response(
                {"error": f"Cannot {action} a refund with status '{refund.status}'"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if action == 'approve':
            # Validate refund can be approved
            if refund.status == 'approved':
                return Response({"error": "Refund is already approved"}, status=status.HTTP_400_BAD_REQUEST)

            refund.status = 'approved'
            refund.approved_by = request.user
            refund.approved_at = timezone.now()
            refund.remarks = request.data.get('remarks', '')
            refund.save()

            create_audit_log(
                user=request.user,
                action='APPROVE',
                module='fee_refund',
                description=f"Approved refund request {refund.id} for ₹{refund.refund_amount}",
                request=request
            )

            return Response({"message": "Refund approved successfully"})

        elif action == 'process':
            # Final step - mark as processed and update related records
            if refund.status != 'approved':
                return Response(
                    {"error": "Can only process approved refunds"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            refund.status = 'processed'
            refund.processed_at = timezone.now()
            refund.remarks = request.data.get('remarks', refund.remarks)
            refund.save()

            # Update the original payment status
            fee_payment = refund.fee_payment
            if fee_payment:
                # Check if this refund covers the full payment amount
                total_refunded = fee_payment.refunds.filter(status='processed').aggregate(
                    total=Sum('refund_amount')
                )['total'] or 0

                if total_refunded >= fee_payment.amount_paid:
                    # Full refund - mark payment as refunded
                    fee_payment.status = 'refunded'
                    fee_payment.save()

                    # Update the fee assignment status
                    fee_assignment = fee_payment.fee_assignment
                    if fee_assignment:
                        # Recalculate paid amount
                        paid_amount = fee_assignment.paid_amount
                        if paid_amount <= 0:
                            fee_assignment.status = 'refunded'
                        else:
                            # Partial refund - status remains paid/partially_paid
                            pass
                        fee_assignment.save()

                create_audit_log(
                    user=request.user,
                    action='PROCESS',
                    module='fee_refund',
                    description=f"Processed refund {refund.id} for payment {fee_payment.receipt_number}",
                    request=request
                )

            return Response({"message": "Refund processed successfully"})

        elif action == 'reject':
            if refund.status == 'processed':
                return Response(
                    {"error": "Cannot reject a processed refund"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            refund.status = 'rejected'
            refund.remarks = request.data.get('remarks', '')
            refund.save()

            create_audit_log(
                user=request.user,
                action='REJECT',
                module='fee_refund',
                description=f"Rejected refund request {refund.id}",
                request=request
            )

            return Response({"message": "Refund rejected"})

        return Response({"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST)


def _format_rs(amount):
    """Format a decimal amount as 'Rs. 50,000.00' (Indian digit grouping)."""
    try:
        cents = int(round(float(amount) * 100))
    except (TypeError, ValueError):
        return f"Rs. {amount}"
    sign = '-' if cents < 0 else ''
    cents = abs(cents)
    whole, frac = divmod(cents, 100)
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ','.join(groups) + ',' + tail
    return f"Rs. {sign}{s}.{frac:02d}"


def generate_fee_receipt_pdf(payment, institution=None, student_only=False):
    """Build a fee receipt PDF for a successful payment.

    Returns (pdf_bytes, filename). Used by the download endpoint and by the
    payment "received" notification (which attaches the PDF).

    By default the PDF contains two copies (Student Copy + Office Copy) for
    printing/downloading. When ``student_only`` is True, only the Student Copy
    page is generated - this is the variant attached to student-facing
    notifications (in-app, email and WhatsApp).
    """
    from io import BytesIO

    # Fetch all payments with the same receipt number (for consolidated bulk payments)
    receipt_number = payment.receipt_number
    student_id = payment.student_id
    all_payments = FeePayment.objects.filter(
        student_id=student_id,
        receipt_number=receipt_number,
        status='successful'
    ).select_related('fee_assignment__fee_structure__fee_component', 'student__user', 'student__program', 'student__department')

    # Fetch all fee assignments
    assignments = FeeAssignment.objects.filter(student_id=student_id).select_related(
        'fee_structure__fee_component', 'fee_structure__academic_year', 'fee_structure__program'
    )

    # Create PDF buffer
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    # Create styles
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1a1a2e'),
        alignment=TA_CENTER,
        spaceAfter=12,
        fontName='Helvetica-Bold'
    )

    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=12,
        textColor=colors.HexColor('#4a4a6a'),
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName='Helvetica'
    )

    header_style = ParagraphStyle(
        'CustomHeader',
        parent=styles['Heading3'],
        fontSize=11,
        textColor=colors.white,
        backgroundColor=colors.HexColor('#4a90e2'),
        alignment=TA_CENTER,
        spaceAfter=10,
        fontName='Helvetica-Bold',
        leading=14
    )

    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        alignment=TA_LEFT,
        fontName='Helvetica',
        leading=12
    )

    label_style = ParagraphStyle(
        'CustomLabel',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#4a4a6a'),
        alignment=TA_LEFT,
        fontName='Helvetica-Bold',
        leading=12
    )

    amount_style = ParagraphStyle(
        'CustomAmount',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.black,
        alignment=TA_RIGHT,
        fontName='Helvetica',
        leading=12
    )

    total_style = ParagraphStyle(
        'CustomTotal',
        parent=styles['Normal'],
        fontSize=11,
        textColor=colors.black,
        alignment=TA_RIGHT,
        fontName='Helvetica-Bold',
        leading=14
    )

    # Get institution name and logo
    institution_name = institution.name if institution else 'College'
    institution_logo = getattr(institution, 'logo', None) if institution else None

    # Load the logo through the storage layer rather than `logo.path`, which
    # only resolves on the machine where the upload was recorded. On shared
    # hosts the file may live elsewhere (or not at all), so a missing or
    # undecodable image falls back to a text-only header instead of silently
    # dropping the logo or aborting the whole receipt.
    logo_img = None
    if institution_logo:
        try:
            from reportlab.platypus import Image as RLImage
            with institution_logo.open('rb') as fh:
                logo_bytes = fh.read()
            logo_img = RLImage(BytesIO(logo_bytes), width=0.75*inch, height=0.75*inch)
        except Exception:
            logo_img = None

    def _build_story(logo_img):
        # Print/download keeps both copies; student-facing notifications get
        # only the Student Copy so the Office Copy never reaches the student.
        story = []
        copy_types = ["Student Copy"] if student_only else ["Student Copy", "Office Copy"]

        for copy_number, copy_type in enumerate(copy_types):

            # Header (logo + institution name, if a logo is uploaded)
            if logo_img:
                header_table = Table(
                    [[logo_img, Paragraph(f"{institution_name}<br/><font size=12>FEE RECEIPT ({copy_type})</font>", title_style)]],
                    colWidths=[1.0*inch, 5.0*inch]
                )
                header_table.setStyle(TableStyle([
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('ALIGN', (0, 0), (0, 0), 'CENTER'),
                    ('ALIGN', (1, 0), (1, 0), 'CENTER'),
                ]))
                story.append(header_table)
                story.append(Spacer(1, 0.2*inch))
            elif institution_logo is not None:
                # A logo is on record but could not be decoded; keep a per-copy
                # text heading instead of a broken image.
                story.append(Paragraph(f"{institution_name} - FEE RECEIPT ({copy_type})", title_style))
                story.append(Spacer(1, 0.2*inch))
            else:
                story.append(Paragraph(f"{institution_name} - FEE RECEIPT", title_style))
                story.append(Paragraph(f"({copy_type})", subtitle_style))
                story.append(Spacer(1, 0.2*inch))

            # Receipt info box
            receipt_info = [
                ['Receipt Number:', receipt_number],
                ['Date:', payment.payment_date.strftime('%d/%m/%Y') if payment.payment_date else '-'],
                ['Student Name:', f"{payment.student.user.first_name} {payment.student.user.last_name}"],
                ['Student ID:', payment.student.student_id or '-'],
                ['Roll Number:', payment.student.roll_number or '-'],
                ['Program:', payment.student.program.name if payment.student.program else '-'],
            ]

            receipt_table = Table(receipt_info, colWidths=[1.5*inch, 4*inch])
            receipt_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#4a4a6a')),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
            ]))
            story.append(receipt_table)
            story.append(Spacer(1, 0.3*inch))

            # Fee details table header
            story.append(Paragraph("Fee Details", header_style))

            # Fee details table
            fee_data = [['Fee Component', 'Assigned (Rs.)', 'Paid (Rs.)', 'Balance (Rs.)']]

            total_assigned = 0
            total_paid = 0
            total_balance = 0

            # Balance as of each payment (inclusive): assignment.amount
            # minus all successful payments up to that payment. Older
            # part-payment receipts keep their historical balance when
            # reprinted, and the final payment correctly shows zero.
            assignment_amounts = {a.id: float(a.amount) for a in assignments}
            paid_upto = {}
            balance_after = {}
            for p in FeePayment.objects.filter(
                fee_assignment__in=assignments, status='successful'
            ).order_by('id'):
                running = paid_upto.get(p.fee_assignment_id, 0.0) + float(p.amount_paid)
                paid_upto[p.fee_assignment_id] = running
                balance_after[p.id] = assignment_amounts.get(p.fee_assignment_id, 0.0) - running

            for pay in all_payments:
                assignment = pay.fee_assignment
                component_name = (assignment.fee_structure.fee_component.name
                                 if assignment and assignment.fee_structure
                                 else pay.component_name or 'Fee')

                assigned_amount = float(assignment.amount) if assignment and assignment.amount else float(pay.amount_paid)
                paid_amount = float(pay.amount_paid)
                balance = balance_after.get(pay.id)
                if balance is None:
                    balance = float(assignment.remaining_balance) if assignment else (assigned_amount - paid_amount)

                total_assigned += assigned_amount
                total_paid += paid_amount
                total_balance += balance

                # Add concession info if present
                component_display = component_name
                if assignment and assignment.concession_amount > 0:
                    component_display += f"<br/><font size='8' color='#00aa00'>Concession: ₹{assignment.concession_amount}</font>"

                fee_data.append([
                    Paragraph(component_display, normal_style),
                    Paragraph(_format_rs(assigned_amount), amount_style),
                    Paragraph(_format_rs(paid_amount), amount_style),
                    Paragraph(_format_rs(balance), amount_style)
                ])

            # Total row
            fee_data.append([
                'TOTAL',
                _format_rs(total_assigned),
                _format_rs(total_paid),
                _format_rs(total_balance)
            ])

            fee_table = Table(fee_data, colWidths=[2.5*inch, 1*inch, 1*inch, 1*inch])
            fee_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4a90e2')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('FONTNAME', (0, 1), (0, -1), 'Helvetica'),
                ('FONTNAME', (-1, 1), (-1, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8f9fa')]),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e8f4f8')),
            ]))

            story.append(fee_table)
            story.append(Spacer(1, 0.3*inch))

            # Payment details
            payment_info = [
                ['Payment Mode:', (payment.payment_mode or '').upper()],
            ]

            # Cash payments carry no transaction reference - the legacy
            # receipt-number fallback showed up as a bogus Transaction ID
            if payment.transaction_id and payment.payment_mode != 'cash':
                label = 'Transaction ID/UTR:' if payment.payment_mode not in ['cheque', 'dd'] else 'Instrument No:'
                payment_info.append([label, payment.transaction_id])

            if payment.remarks:
                payment_info.append(['Remarks:', payment.remarks])

            payment_table = Table(payment_info, colWidths=[1.5*inch, 4*inch])
            payment_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#4a4a6a')),
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ('TOPPADDING', (0, 0), (-1, -1), 4),
            ]))
            story.append(payment_table)
            story.append(Spacer(1, 0.5*inch))

            # Footer
            footer_data = [
                [
                    Paragraph("This is a computer-generated receipt.", normal_style),
                    Paragraph("Authorized Signatory", label_style)
                ],
                [
                    Paragraph("No signature required.", normal_style),
                    Paragraph(f"Generated: {timezone.now().strftime('%d/%m/%Y %H:%M')}", normal_style)
                ]
            ]

            footer_table = Table(footer_data, colWidths=[3.5*inch, 2*inch])
            footer_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                ('ALIGN', (1, 0), (1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'BOTTOM'),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ('LINEABOVE', (1, 0), (1, 0), 1, colors.grey),
            ]))
            story.append(footer_table)

            # Add page break between copies (never for the single student copy)
            if copy_number == 0 and not student_only:
                story.append(PageBreak())

        return story

    story = _build_story(logo_img)

    # Build PDF
    try:
        doc.build(story)
    except Exception:
        # The logo is the only element that can abort the build (e.g. a corrupt
        # image that decodes at load time but not at layout time). Rebuild
        # without it so a receipt is always produced and can be attached to
        # notifications instead of being lost on every channel.
        logger.warning("Fee receipt PDF build failed with logo; rebuilding without it", exc_info=True)
        story = _build_story(None)
        doc.build(story)

    # Get PDF value
    pdf_value = buffer.getvalue()
    buffer.close()

    return pdf_value, f"fee_receipt_{receipt_number}.pdf"


class FeeReceiptPDFView(APIView):
    """Generate and download fee receipt as PDF"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, payment_id):
        try:
            # Get the payment
            payment = get_object_or_404(FeePayment, id=payment_id)

            # Check permissions - students can only view their own receipts
            if request.user.role.name == 'student':
                student = getattr(request.user, 'student_profile', None)
                if student is None or payment.student != student:
                    return Response({"error": "Access denied"}, status=status.HTTP_403_FORBIDDEN)

            institution = getattr(request.user, 'institution', None)
            pdf_value, filename = generate_fee_receipt_pdf(payment, institution)

            # Create response
            response = HttpResponse(content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            response['Content-Length'] = len(pdf_value)
            response.write(pdf_value)

            return response

        except Exception as e:
            return Response({"error": f"Failed to generate PDF: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


