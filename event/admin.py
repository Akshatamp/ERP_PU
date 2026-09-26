from django.contrib import admin

from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ['title', 'institution', 'start_at', 'status', 'is_global', 'is_active', 'created_by']
    list_filter = ['status', 'is_global', 'is_active', 'institution']
    search_fields = ['title', 'description', 'venue']
    filter_horizontal = ['target_roles', 'target_departments', 'target_sections']
