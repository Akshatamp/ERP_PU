from django_filters import FilterSet
from .models import StudyMaterial


class StudyMaterialFilter(FilterSet):
    class Meta:
        model = StudyMaterial
        fields = {
            'course_subject': ['exact'],
            'section': ['exact'],
            'material_type': ['exact'],
            'academic_year': ['exact'],
        }
