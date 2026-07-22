from django.contrib import admin
from .models import AdmissionCycle, AdmissionApplication, AdmissionDocument, MeritList


@admin.register(AdmissionCycle)
class AdmissionCycleAdmin(admin.ModelAdmin):
    """Minimal admin registration for AdmissionCycle."""
    list_display = ['name', 'academic_year', 'program', 'start_date', 'end_date', 'status', 'available_seats']
    list_filter = ['status', 'academic_year', 'program']
    search_fields = ['name']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(AdmissionApplication)
class AdmissionApplicationAdmin(admin.ModelAdmin):
    """Minimal admin registration for AdmissionApplication."""
    list_display = ['application_number', 'get_full_name', 'email', 'admission_cycle', 'status', 'category', 'created_at']
    list_filter = ['status', 'category', 'gender', 'admission_cycle']
    search_fields = ['application_number', 'first_name', 'last_name', 'email']
    readonly_fields = ['application_number', 'created_at', 'updated_at']


@admin.register(AdmissionDocument)
class AdmissionDocumentAdmin(admin.ModelAdmin):
    """Minimal admin registration for AdmissionDocument."""
    list_display = ['application', 'document_type', 'file_name', 'is_verified', 'uploaded_at']
    list_filter = ['document_type', 'is_verified']
    search_fields = ['file_name', 'application__application_number']


@admin.register(MeritList)
class MeritListAdmin(admin.ModelAdmin):
    """Minimal admin registration for MeritList."""
    list_display = ['rank', 'application', 'admission_cycle', 'category_rank']
    list_filter = ['admission_cycle']
    search_fields = ['application__application_number']
