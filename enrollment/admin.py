from django.contrib import admin
from .models import EnrollmentSession, CourseEnrollment, ElectiveSelection, EnrollmentFeePayment, EnrollmentDocument


@admin.register(EnrollmentSession)
class EnrollmentSessionAdmin(admin.ModelAdmin):
    list_display = ['program', 'course_year', 'academic_year', 'status', 'start_date', 'end_date', 'enrolled_count']
    list_filter = ['status', 'academic_year']
    search_fields = ['program__name', 'program__short_name', 'course_year__name']


@admin.register(CourseEnrollment)
class CourseEnrollmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'enrollment_session', 'status', 'enrolled_at']
    list_filter = ['status', 'enrollment_session__program']
    search_fields = ['student__student_id', 'student__user__first_name', 'student__user__last_name']


@admin.register(ElectiveSelection)
class ElectiveSelectionAdmin(admin.ModelAdmin):
    list_display = ['student', 'course_year', 'chosen_elective_subject', 'is_approved']
    list_filter = ['is_approved', 'course_year']


@admin.register(EnrollmentFeePayment)
class EnrollmentFeePaymentAdmin(admin.ModelAdmin):
    list_display = ['enrollment', 'total_amount', 'paid_amount', 'payment_status', 'receipt_number']
    list_filter = ['payment_status']


@admin.register(EnrollmentDocument)
class EnrollmentDocumentAdmin(admin.ModelAdmin):
    list_display = ['enrollment', 'document_type', 'is_verified', 'uploaded_at']
    list_filter = ['document_type', 'is_verified']
