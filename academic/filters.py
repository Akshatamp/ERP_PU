from django_filters import FilterSet, NumberFilter
from .models import StudyMaterial


class StudyMaterialFilter(FilterSet):
    course_subject = NumberFilter(field_name='course_subject_id', lookup_expr='exact')
    course_subject_id = NumberFilter(field_name='course_subject_id', lookup_expr='exact')
    section_id = NumberFilter(field_name='section_id', lookup_expr='exact')
    academic_year_id = NumberFilter(field_name='academic_year_id', lookup_expr='exact')

    class Meta:
        model = StudyMaterial
        fields = {
            'material_type': ['exact'],
        }
