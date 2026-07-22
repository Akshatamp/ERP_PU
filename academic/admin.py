from django.contrib import admin
from .models import StudyMaterial

@admin.register(StudyMaterial)
class StudyMaterialAdmin(admin.ModelAdmin):
    list_display = ['title', 'faculty', 'course_subject', 'material_type', 'uploaded_at', 'is_active']
    list_filter = ['material_type', 'is_active', 'uploaded_at']
    search_fields = ['title', 'description', 'faculty__first_name', 'faculty__last_name']
    readonly_fields = ['uploaded_at', 'updated_at', 'file_size']
    ordering = ['-uploaded_at']
