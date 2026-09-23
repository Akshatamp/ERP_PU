from rest_framework import generics, permissions, status, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from .models import Result, GradeCard, StudentPromotion
from .utils import calculate_grade
from .serializers import (
    ResultListSerializer, ResultDetailSerializer, GradeCardListSerializer,
    GradeCardDetailSerializer, StudentPromotionSerializer, StudentPerformanceResponseSerializer,
    StudentGradeCardSerializer
)
from accounts.permissions import IsSuperAdmin, IsAdminStaff, IsHOD, IsFaculty, IsStudent, IsPrincipal
from audit.utils import create_audit_log
from examination.models import MarksEntry, ExamSchedule
from student.models import Student, StudentAcademicRecord, StudentSubjectRegistration
from academic.models import AcademicYear, CourseSubject, CourseYear, Section
import json
import logging

logger = logging.getLogger(__name__)


def _send_whatsapp_for_notification(notification):
    """Best-effort auto-send of a notification over WhatsApp. Never raises."""
    from utils.notify import send_whatsapp_auto
    return send_whatsapp_auto(notification)


def _send_email_for_notification(notification):
    """Best-effort auto-send of a notification over email. Never raises."""
    from utils.notify import send_email_auto
    return send_email_auto(notification)


def get_current_academic_year():
    """Return the academic year marked current (latest start date wins)."""
    return AcademicYear.objects.filter(is_current=True).order_by('-start_date').first()


def get_upcoming_academic_year():
    """
    Resolve the academic year students are promoted INTO.

    Promotions are processed at the END of the current academic year (results
    stage), so a promoted student must move into the UPCOMING academic year,
    not the one they just completed. The upcoming year is the next
    non-completed academic year after the current one.
    """
    current = AcademicYear.objects.filter(is_current=True).order_by('-start_date').first()
    if current:
        upcoming = (
            AcademicYear.objects
            .filter(start_date__gt=current.start_date, is_current=False)
            .exclude(status='completed')
            .order_by('start_date')
            .first()
        )
        if upcoming:
            return upcoming
    return (
        AcademicYear.objects.filter(status='upcoming').order_by('start_date').first()
        or AcademicYear.objects.filter(is_current=False)
        .exclude(status='completed')
        .order_by('start_date')
        .first()
    )


def get_outstanding_fee_assignments(student, exclude_academic_year=None):
    """
    Return unpaid fee assignments for a student across ALL years.

    Promotion requires full payment. Fees already assigned for the promotion
    target (upcoming) academic year are excluded so next-year pre-assignments
    do not block the promotion itself.
    """
    from fees.models import FeeAssignment
    queryset = FeeAssignment.objects.filter(student=student).exclude(
        status__in=['paid', 'waived', 'refunded']
    )
    if exclude_academic_year is not None:
        queryset = queryset.exclude(fee_structure__academic_year=exclude_academic_year)
    return queryset

class ResultProcessView(APIView):
    permission_classes = [IsFaculty | IsSuperAdmin | IsHOD | IsPrincipal]

    @transaction.atomic
    def post(self, request):
        schedule_id = request.data.get('exam_schedule_id')
        course_year_id = request.data.get('course_year_id')

        if schedule_id:
            schedules = [get_object_or_404(ExamSchedule, id=schedule_id)]
        elif course_year_id:
            course_year = get_object_or_404(CourseYear, id=course_year_id)
            schedules = ExamSchedule.objects.filter(
                course_year=course_year,
                academic_year__is_current=True
            )
        else:
            return Response(
                {"detail": "Provide either exam_schedule_id or course_year_id"},
                status=status.HTTP_400_BAD_REQUEST
            )

        total_count = 0
        for schedule in schedules:
            exam_type_code = schedule.exam_type.code
            approved_marks = MarksEntry.objects.filter(exam_schedule=schedule, status='approved')

            for marks in approved_marks:
                result, created = Result.objects.get_or_create(
                    student=marks.student,
                    course_subject=schedule.course_subject,
                    exam_schedule=schedule,
                    defaults={'max_marks': schedule.exam_type.max_marks}
                )

                # Handle both hardcoded and dynamic exam types
                # Check if it's an internal exam (IA1, IA2, UT1, MIDSEM, or max_marks < 50)
                is_internal = (
                    exam_type_code in ['IA1', 'IA2', 'UT1', 'MIDSEM'] or
                    schedule.exam_type.max_marks < 50
                )

                if is_internal:
                    result.internal_marks = marks.marks_obtained
                else:
                    result.external_marks = marks.marks_obtained

                internal = result.internal_marks or 0
                external = result.external_marks or 0
                result.total_marks = internal + external

                grade, gp = calculate_grade(result.total_marks, result.max_marks)
                result.grade = grade
                result.percentage = round((result.total_marks / result.max_marks) * 100, 2) if result.max_marks else 0
                result.is_pass = gp >= 4
                result.status = 'processed'
                result.save()
                total_count += 1

        create_audit_log(
            user=request.user, action='CREATE', module='result',
            description=f"Processed {total_count} results",
            request=request
        )
        return Response({"message": f"Successfully processed {total_count} results."})

class ResultListAPIView(generics.ListAPIView):
    serializer_class = ResultListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'course_subject', 'grade', 'is_pass', 'status']

    def get_queryset(self):
        user = self.request.user
        queryset = Result.objects.all().select_related('student__user', 'course_subject__subject')
        if user.role.name == 'student':
            return queryset.filter(student__user=user, status='published')
        if user.role.name == 'faculty':
             return queryset.filter(course_subject__faculty_allocations__faculty=user).distinct()
        if user.role.name == 'hod':
            dept = None
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if dept:
                return queryset.filter(course_subject__course_year__program__department=dept)
            return queryset.none()
        return queryset

class ResultVerifyView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsAdminStaff | IsPrincipal]

    def post(self, request):
        result_ids = request.data.get('result_ids', [])
        schedule_id = request.data.get('exam_schedule_id')
        
        if schedule_id:
            results = Result.objects.filter(exam_schedule_id=schedule_id, status='processed')
        else:
            results = Result.objects.filter(id__in=result_ids, status='processed')
            
        count = results.update(status='verified', verified_by=request.user, verified_at=timezone.now())
        return Response({"message": f"Verified {count} results."})

class ResultApproveView(APIView):
    permission_classes = [IsSuperAdmin | IsPrincipal | IsAdminStaff]

    def post(self, request):
        result_ids = request.data.get('result_ids', [])
        schedule_id = request.data.get('exam_schedule_id')
        
        if schedule_id:
            results = Result.objects.filter(exam_schedule_id=schedule_id, status='verified')
        else:
            results = Result.objects.filter(id__in=result_ids, status='verified')
            
        count = results.update(status='published', approved_by=request.user, approved_at=timezone.now(), published_at=timezone.now())
        return Response({"message": f"Approved and published {count} results."})

class GradeCardGenerateView(APIView):
    permission_classes = [IsHOD | IsSuperAdmin | IsAdminStaff | IsPrincipal]

    @transaction.atomic
    def post(self, request):
        course_year_id = request.data.get('course_year_id')
        academic_year_id = request.data.get('academic_year_id')
        
        course_year = get_object_or_404(CourseYear, id=course_year_id)
        students = Student.objects.filter(current_section__course_year=course_year)

        count = 0
        skipped = 0
        for student in students:
            # Accept both published and processed results for flexibility
            results = Result.objects.filter(
                student=student,
                exam_schedule__course_year=course_year,
                status__in=['published', 'processed']
            )

            # FIXED: Create grade cards even with no results (mark as pending)
            if not results.exists():
                # Create a placeholder grade card for students with no results yet
                # This allows tracking which students need marks entered
                gc, created = GradeCard.objects.update_or_create(
                    student=student,
                    course_year=course_year,
                    academic_year_id=academic_year_id,
                    defaults={
                        'total_marks': 0,
                        'max_marks': 0,
                        'percentage': None,
                        'overall_grade': 'Pending',
                        'result_status': 'pending',
                        'is_published': False
                    }
                )
                skipped += 1
                continue

            total_marks = sum(float(r.total_marks or 0) for r in results)
            total_max_marks = sum(float(r.max_marks or 0) for r in results)
            percentage = round((total_marks / total_max_marks) * 100, 2) if total_max_marks else 0

            _, gp = calculate_grade(total_marks, total_max_marks)
            overall_grade, _ = calculate_grade(percentage, 100)

            result_status = 'pass'
            if any(not r.is_pass for r in results):
                failed_count = results.filter(is_pass=False).count()
                if failed_count >= len(results):
                    result_status = 'fail'
                else:
                    result_status = 'compartment'

            gc, created = GradeCard.objects.update_or_create(
                student=student,
                course_year=course_year,
                academic_year_id=academic_year_id,
                defaults={
                    'total_marks': total_marks,
                    'max_marks': total_max_marks,
                    'percentage': percentage,
                    'overall_grade': overall_grade,
                    'result_status': result_status,
                    'is_published': False
                }
            )

            academic_record = StudentAcademicRecord.objects.filter(student=student, course_year=course_year).first()
            if academic_record:
                academic_record.percentage = percentage
                academic_record.save()

            count += 1

        message = f"Generated {count} grade cards."
        if skipped > 0:
            message += f" {skipped} students marked as pending (no results yet)."
        return Response({"message": message, "generated": count, "pending": skipped})

class GradeCardPublishView(APIView):
    permission_classes = [IsSuperAdmin | IsPrincipal]

    def post(self, request):
        course_year_id = request.data.get('course_year_id')
        if course_year_id:
            cards = GradeCard.objects.filter(course_year_id=course_year_id, is_published=False)
        else:
            cards = GradeCard.objects.filter(id__in=request.data.get('grade_card_ids', []), is_published=False)

        count = cards.update(is_published=True, published_at=timezone.now())

        # Notify the affected students and the review admins that the results
        # have been published.
        try:
            from notification.models import Notification
            from accounts.models import CustomUser

            affected = list(
                GradeCard.objects.exclude(student__user_id=None)
                .select_related('student__user')
                .filter(id__in=list(cards.values_list('id', flat=True)))
            ) if count else []

            label = "results"
            if course_year_id:
                course_year = CourseYear.objects.filter(id=course_year_id).first()
                if course_year:
                    program = course_year.program
                    label = f"{program.name} - Year {course_year.year_number}"

            student_ids = list({
                card.student.user_id for card in affected if card.student and card.student.user_id
            })
            if student_ids:
                student_notification = Notification.objects.create(
                    title=f"Result Published: {label}",
                    message=(
                        f"Your results for {label} have been published. "
                        "Check your results / grade card for details."
                    ),
                    notification_type='result',
                    priority='high',
                    sent_by=request.user,
                    target_users=student_ids,
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(student_notification)
                _send_email_for_notification(student_notification)

            admin_ids = list(
                CustomUser.objects.filter(
                    role__name__in=['super_admin', 'admin_staff'],
                    is_active=True,
                ).exclude(id=request.user.id).values_list('id', flat=True)
            )
            if admin_ids:
                admin_notification = Notification.objects.create(
                    title=f"Results Published: {label}",
                    message=f"{count} grade card(s) published for {label}.",
                    notification_type='result',
                    priority='medium',
                    sent_by=request.user,
                    target_users=admin_ids,
                    sent_at=timezone.now(),
                )
                _send_whatsapp_for_notification(admin_notification)
                _send_email_for_notification(admin_notification)
        except Exception:
            logger.exception("Result publish notification failed")

        return Response({"message": f"Published {count} grade cards."})

class GradeCardListAPIView(generics.ListAPIView):
    serializer_class = GradeCardListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'course_year', 'academic_year', 'is_published', 'result_status']

    def get_queryset(self):
        user = self.request.user
        if user.role.name == 'student':
            return GradeCard.objects.filter(student__user=user, is_published=True)
        return GradeCard.objects.all()

class GradeCardDetailView(generics.RetrieveAPIView):
    queryset = GradeCard.objects.all()
    serializer_class = GradeCardDetailSerializer

    def get_object(self):
        obj = super().get_object()
        if self.request.user.role.name == 'student' and obj.student.user != self.request.user:
             self.permission_denied(self.request)
        return obj

class StudentPerformanceView(APIView):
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
             
        grade_cards = GradeCard.objects.filter(student=student, is_published=True)
        total_marks = sum(float(gc.total_marks or 0) for gc in grade_cards)
        total_max_marks = sum(float(gc.max_marks or 0) for gc in grade_cards)
        overall_percentage = round((total_marks / total_max_marks) * 100, 2) if total_max_marks else 0
        
        return Response({
            "student_id": student.student_id,
            "student_name": f"{student.user.first_name or ''} {student.user.last_name or ''}".strip() or student.user.username,
            "current_percentage": overall_percentage,
            "total_marks_obtained": total_marks,
            "total_max_marks": total_max_marks,
            "years_completed": grade_cards.count()
        })

class StudentPromotionProcessView(APIView):
    permission_classes = [IsSuperAdmin | IsAdminStaff | IsHOD | IsPrincipal]

    @transaction.atomic
    def post(self, request):
        from_year_id = request.data.get('from_course_year_id')
        to_year_id = request.data.get('to_course_year_id')

        from_year = get_object_or_404(CourseYear, id=from_year_id)

        # Graduation: when the FROM year is the program's final year there is
        # no next year to promote into - the students graduate instead. The
        # to-year must equal the from-year (the record keeps pointing at the
        # final year they completed).
        max_year_number = from_year.program.course_years.order_by(
            '-year_number'
        ).values_list('year_number', flat=True).first()
        is_graduation = (
            max_year_number is not None
            and from_year.year_number >= max_year_number
        )

        if is_graduation:
            if to_year_id is None:
                to_year_id = from_year_id
            if str(to_year_id) != str(from_year_id):
                return Response(
                    {"detail": (
                        f"{from_year.name} is the final year of this program - students "
                        "can only graduate from it, not be promoted to a different year."
                    )},
                    status=status.HTTP_400_BAD_REQUEST
                )
        else:
            if to_year_id is None or str(to_year_id) == str(from_year_id):
                return Response(
                    {"detail": "to_course_year_id is required and must differ from from_course_year_id."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        to_year = get_object_or_404(CourseYear, id=to_year_id)

        # Promotions can only be processed AFTER the current academic year
        # has ended (today >= its end date). Until then the students are
        # still inside the running year and must not be moved forward.
        current_academic_year = get_current_academic_year()
        if not current_academic_year:
            return Response(
                {"detail": "No current academic year found. Set the current academic year before processing promotions."},
                status=status.HTTP_400_BAD_REQUEST
            )
        today = timezone.now().date()
        if today < current_academic_year.end_date:
            return Response(
                {"detail": (
                    f"Academic year {current_academic_year.year} is still in progress "
                    f"(ends {current_academic_year.end_date.strftime('%d-%m-%Y')}). "
                    "Promotions can only be processed after the current academic year ends."
                )},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Students finish the current academic year when they reach results,
        # so promotions must target the UPCOMING academic year. The target
        # year is resolved server-side and cannot be overridden by the client.
        # Graduation is the exception: completing the final year does not
        # need a next academic year to exist - the record is simply tagged
        # with the current (completed) year.
        academic_year = get_upcoming_academic_year()
        if not academic_year:
            if is_graduation:
                academic_year = current_academic_year
            else:
                return Response(
                    {"detail": "No upcoming academic year found. Create the next academic year before processing promotions."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Fee-exclusion only exists so fees PRE-ASSIGNED for the promotion
        # target year don't block promotion. Graduation has no target year -
        # all outstanding dues must be cleared (hard block).
        fee_exclude_academic_year = None if is_graduation else academic_year

        # The target year must belong to the target session. Each session now
        # has its own Year-1/Year-2 rows, so a student moving from session A
        # must land on a row of the target (upcoming) session, never on a
        # legacy Year-2 row from the session being left behind.
        if (
            not is_graduation
            and to_year.academic_year_id != academic_year.id
        ):
            return Response(
                {"detail": (
                    f"'To Year' {to_year} belongs to {to_year.academic_year}, but "
                    f"promotions target {academic_year.year}. Select a Year-II row "
                    "in the target academic year."
                )},
                status=status.HTTP_400_BAD_REQUEST
            )

        students_data = request.data.get('students', [])

        # Validation - students can ONLY be promoted when fully paid.
        # Results/percentage are NOT required - students can be promoted without results
        students_with_pending_fees = []

        if students_data:
            # Validation: Check for duplicate promotions and pending fees
            already_promoted_students = []
            students_with_pending_fees = []

            for sdata in students_data:
                student = get_object_or_404(Student, pk=sdata['student_id'])

                # Check 1: Student already has a pending or approved promotion for this from_year
                existing_promotion = StudentPromotion.objects.filter(
                    student=student,
                    from_year=from_year
                ).exclude(status='rejected').first()

                if existing_promotion:
                    status_display = existing_promotion.get_promotion_status_display()
                    already_promoted_students.append(
                        f"{student.user.first_name} {student.user.last_name} ({student.student_id}) - Already {status_display} to {existing_promotion.to_year.name}"
                    )
                    continue  # Skip fee check if already promoted

                # Check 2: Student must be fully paid across ALL years.
                # Fees already pre-assigned for the upcoming academic year
                # do not block promotion (graduation: no exclusion at all).
                outstanding_fees = get_outstanding_fee_assignments(
                    student, exclude_academic_year=fee_exclude_academic_year
                )

                if outstanding_fees.exists():
                    total_pending = sum(f.remaining_balance for f in outstanding_fees)
                    students_with_pending_fees.append(
                        f"{student.user.first_name} {student.user.last_name} ({student.student_id}) - ₹{total_pending:.2f} pending"
                    )

            # Block promotion if any student is already promoted
            if already_promoted_students:
                error_msg = "Cannot promote students who already have a promotion record:\n• " + "\n• ".join(already_promoted_students[:10])
                if len(already_promoted_students) > 10:
                    error_msg += f"\n... and {len(already_promoted_students) - 10} more students"
                return Response(
                    {"detail": error_msg, "already_promoted_students": already_promoted_students},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Block promotion if any student has pending fees
        if students_with_pending_fees:
            error_msg = "Cannot promote students with pending fee balance:\n• " + "\n• ".join(students_with_pending_fees[:10])
            if len(students_with_pending_fees) > 10:
                error_msg += f"\n... and {len(students_with_pending_fees) - 10} more students"
            return Response(
                {"detail": error_msg, "students_with_pending_fees": students_with_pending_fees},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Filter out students who are already promoted when creating promotions
        valid_students_data = []
        for sdata in students_data:
            student = Student.objects.get(pk=sdata['student_id'])
            # Check again if student has existing promotion (should be caught above, but double-check)
            if not StudentPromotion.objects.filter(
                student=student,
                from_year=from_year
            ).exclude(status='rejected').exists():
                valid_students_data.append(sdata)

        if not valid_students_data:
            return Response(
                {"detail": "No valid students to promote. All selected students already have promotion records."},
                status=status.HTTP_400_BAD_REQUEST
            )

        valid_statuses = {choice[0] for choice in StudentPromotion.PROMOTION_STATUS_CHOICES}
        for sdata in valid_students_data:
            student = get_object_or_404(Student, pk=sdata['student_id'])
            promotion_status = sdata.get('promotion_status', 'promoted')
            # Normalize legacy/UI 'atkt' value to backend 'passed' (ATKT = promoted with backlogs)
            if promotion_status == 'atkt':
                promotion_status = 'passed'
            # Graduation records always read as 'passed' (the student has
            # completed the course); 'detained' is allowed for students
            # who did not graduate.
            if is_graduation and promotion_status == 'promoted':
                promotion_status = 'passed'
            if promotion_status not in valid_statuses:
                return Response(
                    {"detail": f"Invalid promotion status '{sdata.get('promotion_status')}' for student {student.student_id}."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            StudentPromotion.objects.create(
                student=student,
                from_year=from_year,
                to_year=to_year,
                academic_year=academic_year,
                promotion_status=promotion_status,
                failed_subjects=json.dumps(sdata.get('failed_subjects', [])),
                remarks=sdata.get('remarks', '')
            )

        return Response({
            "message": f"{len(valid_students_data)} promotion record(s) created for academic year {academic_year.year}. Await approval.",
            "academic_year": academic_year.year,
            "academic_year_id": academic_year.id
        })

        # Auto-promotion: process all eligible students from grade cards (when no students_data provided)
        grade_cards = GradeCard.objects.filter(
            course_year=from_year,
            is_published=True
        ).exclude(percentage__isnull=True).exclude(result_status='pending')

        # Filter out students with pending fee balance AND existing promotions
        valid_grade_cards = []
        for gc in grade_cards:
            # Check for outstanding fees (full payment required across all years)
            outstanding_fees = get_outstanding_fee_assignments(
                gc.student, exclude_academic_year=academic_year
            )

            # Check for existing promotions
            existing_promotion = StudentPromotion.objects.filter(
                student=gc.student,
                from_year=from_year
            ).exclude(status='rejected').first()

            if not outstanding_fees.exists() and not existing_promotion:
                valid_grade_cards.append(gc)

        for gc in valid_grade_cards:
            promotion_status = 'promoted'
            if gc.result_status == 'fail':
                 promotion_status = 'detained'
            elif gc.result_status == 'compartment':
                 promotion_status = 'passed'

            StudentPromotion.objects.create(
                student=gc.student,
                from_year=from_year,
                to_year=to_year,
                academic_year=academic_year,
                promotion_status=promotion_status
            )

        return Response({
            "message": f"Promotion records created for academic year {academic_year.year}. Await approval.",
            "academic_year": academic_year.year,
            "academic_year_id": academic_year.id
        })

class StudentPromotionListAPIView(generics.ListAPIView):
    queryset = StudentPromotion.objects.all()
    serializer_class = StudentPromotionSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student', 'from_year', 'to_year', 'promotion_status', 'status']

    def get_queryset(self):
        queryset = super().get_queryset()
        # Apply language (elective) filter by subject code, e.g. HIN/KAN/SAN
        language = self.request.query_params.get('language')
        if language:
            queryset = queryset.filter(
                student__subject_registrations__course_subject__is_elective=True,
                student__subject_registrations__course_subject__subject__code=language,
            ).distinct()
        return queryset

class StudentPromotionApproveView(APIView):
    permission_classes = [IsSuperAdmin | IsAdminStaff | IsHOD | IsPrincipal]

    @transaction.atomic
    def post(self, request):
        from fees.models import FeeAssignment, FeeStructure, FeePayment
        from notification.models import Notification
        from accounts.models import CustomUser
        from student.services import CarryForwardService
        promotion_ids = request.data.get('promotion_ids', [])
        promotions = StudentPromotion.objects.filter(id__in=promotion_ids, status='pending')

        count = 0
        graduating_with_pending_fees = 0
        fees_carried_forward = 0
        subjects_carried_forward = 0
        skipped_with_fees = []

        for promo in promotions:
            if promo.promotion_status in ['promoted', 'passed']:
                student = promo.student

                from_year = promo.from_year
                to_year = promo.to_year

                # Graduation = the FROM year is the program's final year:
                # there is no next year, the student completes the course.
                # (Previously this was to_year-based, which wrongly treated
                # Year 1 -> Year 2 promotions as graduating.)
                max_year_number = from_year.program.course_years.order_by('-year_number').values_list('year_number', flat=True).first()
                is_graduating = max_year_number is not None and from_year.year_number >= max_year_number

                # Full-payment re-check at approval time: a student who
                # acquired outstanding dues after processing is skipped and
                # remains pending instead of being moved into the new year.
                # The academic-year exclusion only waives fees pre-assigned
                # for the promotion TARGET year - graduation has no target
                # year, so all outstanding dues block approval.
                outstanding_fees = get_outstanding_fee_assignments(
                    student,
                    exclude_academic_year=None if is_graduating else promo.academic_year
                )
                if outstanding_fees.exists():
                    total_pending = sum(a.remaining_balance for a in outstanding_fees)
                    skipped_with_fees.append(
                        f"{student.user.first_name} {student.user.last_name} ({student.student_id}) - ₹{total_pending:.2f} pending"
                    )
                    continue

                from student.services import (
                    assign_section_for_year, carry_subjects_to_year,
                )

                if is_graduating:
                    # Graduation: mark the student as having passed the
                    # course and complete their final-year academic record.
                    # No year/section move and no subject/fee carry-forward -
                    # the student is done with the program.
                    student.status = 'passed'
                    student.is_active = True
                    student.save(update_fields=['status', 'is_active'])

                    StudentAcademicRecord.objects.filter(
                        student=student,
                        course_year=from_year
                    ).update(result_status='completed')
                else:
                    # Capture the student's current section NAME before clearing:
                    # promotion maps Section A -> Section A in the new year
                    previous_section_name = (
                        student.current_section.name if student.current_section else None
                    )

                    # Update student's current year + academic year. The old
                    # section belongs to the previous course year, so clear it and
                    # reassign below; otherwise promoted students keep polluting
                    # the Year-1 section lists and never appear in Year-2 sections.
                    student.current_year = to_year
                    student.academic_year = promo.academic_year
                    student.current_section = None
                    student.save()

                    # Create academic record for new year (academic_year goes
                    # in defaults: the DB unique constraint is (student,
                    # course_year), so an existing record is adopted rather
                    # than crashing on a duplicate create)
                    StudentAcademicRecord.objects.get_or_create(
                        student=student,
                        course_year=to_year,
                        defaults={'academic_year': promo.academic_year}
                    )

                    # Assign the same-named section in the new year (mirroring the
                    # previous year's sections when the new year has none);
                    # capacity-based only when the student had no section name
                    assign_section_for_year(student, to_year, preferred_name=previous_section_name)

                    # Year 2 keeps Year 1's subject mapping: register the SAME
                    # CourseSubject rows under the new academic year (core + the
                    # approved language elective). Failed-subject carry-forward
                    # runs below and skips anything already registered.
                    carry_subjects_to_year(student, from_year, promo.academic_year)

                    # ✅ NEW: Carry forward failed subjects
                    # Automatically register student for failed subjects from previous year
                    carry_forward_results = CarryForwardService.carry_forward_all_failed_subjects(
                        student=student,
                        new_academic_year=promo.academic_year,
                        dry_run=False
                    )
                    carried_forward_count = carry_forward_results.get('carried_forward', 0)
                    subjects_carried_forward += carried_forward_count

                # Fee carry-forward logic for non-graduating students
                if not is_graduating:
                    # Get pending fee assignments from current year
                    # Match by year_number and program
                    pending_assignments = FeeAssignment.objects.filter(
                        student=student,
                        fee_structure__year_number=from_year.year_number,
                        fee_structure__program=from_year.program
                    ).exclude(status__in=['paid', 'waived', 'refunded'])

                    for pending_assignment in pending_assignments:
                        remaining_balance = pending_assignment.remaining_balance
                        if remaining_balance > 0:
                            # Find equivalent fee structure in next year
                            fee_component = pending_assignment.fee_structure.fee_component
                            next_year_structure = FeeStructure.objects.filter(
                                year_number=to_year.year_number,
                                program=to_year.program,
                                fee_component=fee_component,
                                academic_year=promo.academic_year,
                                is_active=True
                            ).first()

                            if next_year_structure:
                                # Check if assignment already exists for next year
                                existing = FeeAssignment.objects.filter(
                                    student=student,
                                    fee_structure=next_year_structure
                                ).first()

                                if existing:
                                    # Add carried forward amount to existing assignment
                                    existing.amount += remaining_balance
                                    existing.original_amount = next_year_structure.amount
                                    existing.status = 'pending'
                                    existing.save()
                                else:
                                    # Create new assignment for carried forward fee
                                    FeeAssignment.objects.create(
                                        student=student,
                                        fee_structure=next_year_structure,
                                        amount=next_year_structure.amount + remaining_balance,
                                        original_amount=next_year_structure.amount,
                                        concession_amount=0,
                                        due_date=next_year_structure.due_date,
                                        status='pending',
                                        assigned_by=request.user
                                    )
                                fees_carried_forward += 1

                # Graduation alert for students with pending fees
                if is_graduating:
                    pending_assignments = FeeAssignment.objects.filter(
                        student=student
                    ).exclude(status__in=['paid', 'waived', 'refunded'])

                    total_pending = sum(a.remaining_balance for a in pending_assignments)

                    if total_pending > 0:
                        graduating_with_pending_fees += 1

                        # Create notification for student
                        notification = Notification.objects.create(
                            title="Pending Fee Dues - Graduation Alert",
                            message=f"You have ₹{total_pending:.2f} pending fee dues. Please clear your dues before graduation to avoid any issues with your degree certificate.",
                            notification_type='fee',
                            priority='urgent',
                            target_users=[student.user.id],
                            sent_by=request.user,
                            sent_at=timezone.now()
                        )
                        _send_whatsapp_for_notification(notification)

                        # Create notification for admins
                        super_admins = CustomUser.objects.filter(role__name='super_admin', is_active=True)
                        admin_ids = list(super_admins.values_list('id', flat=True))

                        if admin_ids:
                            admin_notification = Notification.objects.create(
                                title="Graduating Student with Pending Fees",
                                message=f"Student {student.user.get_full_name()} (ID: {student.student_id}) is graduating with ₹{total_pending:.2f} pending fee dues.",
                                notification_type='fee',
                                priority='high',
                                target_users=admin_ids,
                                sent_by=request.user,
                                sent_at=timezone.now()
                            )
                            _send_whatsapp_for_notification(admin_notification)

            promo.status = 'approved'
            promo.approved_by = request.user
            promo.approved_at = timezone.now()
            promo.save()
            count += 1

        message = f"Approved {count} promotions."
        if subjects_carried_forward > 0:
            message += f" Carried forward {subjects_carried_forward} failed subjects for students to retake."
        if fees_carried_forward > 0:
            message += f" Carried forward {fees_carried_forward} pending fee records."
        if graduating_with_pending_fees > 0:
            message += f" Sent {graduating_with_pending_fees} graduation alerts for students with pending fees."
        if skipped_with_fees:
            message += (
                f"\nSkipped {len(skipped_with_fees)} promotion(s) with outstanding fees (left pending):"
                + "\n• " + "\n• ".join(skipped_with_fees[:10])
            )
            if len(skipped_with_fees) > 10:
                message += f"\n... and {len(skipped_with_fees) - 10} more students"

        return Response({
            "message": message,
            "subjects_carried_forward": subjects_carried_forward,
            "skipped_with_pending_fees": skipped_with_fees
        })

class StudentResultsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        course_year_id = request.query_params.get('course_year')
        academic_year_id = request.query_params.get('academic_year')
        
        if not course_year_id:
            return Response({"error": "course_year parameter is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        course_year = get_object_or_404(CourseYear, id=course_year_id)
        
        students = Student.objects.filter(current_section__course_year=course_year)
        
        # Apply language (elective) filter by subject code, e.g. HIN/KAN/SAN
        language = request.query_params.get('language')
        if language:
            students = students.filter(
                subject_registrations__course_subject__is_elective=True,
                subject_registrations__course_subject__subject__code=language,
            ).distinct()
        
        results_data = []
        for student in students:
            grade_card_qs = GradeCard.objects.filter(
                student=student,
                course_year=course_year
            )
            # Scope to the selected academic year when provided
            if academic_year_id:
                grade_card_qs = grade_card_qs.filter(academic_year_id=academic_year_id)
            grade_card = grade_card_qs.first()
            
            results_data.append({
                'id': grade_card.id if grade_card else None,
                'student_id': student.id,
                'student_details': {
                    'student_id': student.student_id,
                    'roll_number': student.roll_number,
                    'first_name': student.user.first_name,
                    'last_name': student.user.last_name
                },
                'percentage': float(grade_card.percentage) if grade_card and grade_card.percentage else None,
                'overall_grade': grade_card.overall_grade if grade_card else None,
                'result_status': grade_card.result_status.upper() if grade_card and grade_card.result_status else 'PENDING',
                'has_grade_card': grade_card is not None
            })
        
        return Response(results_data)

class StudentGradeCardDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        student_result_id = request.query_params.get('student_result_id')
        grade_card_id = request.query_params.get('grade_card_id')
        
        if grade_card_id:
            grade_card = get_object_or_404(GradeCard, id=grade_card_id)
        elif student_result_id:
            grade_card = GradeCard.objects.filter(id=student_result_id).first()
            if not grade_card:
                student = get_object_or_404(Student, id=student_result_id)
                grade_card = GradeCard.objects.filter(student=student).first()
                if not grade_card:
                    return Response({"error": "Grade card not found for this student"}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({"error": "Either student_result_id or grade_card_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = StudentGradeCardSerializer(grade_card)
        return Response(serializer.data)
