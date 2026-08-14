from django.urls import path
from .views import (
    AcademicYearListCreateView, AcademicYearDetailView,
    DepartmentListCreateView, DepartmentDetailView,
    ProgramListCreateView, ProgramDetailView,
    CourseYearListCreateView, CourseYearDetailView,
    SectionListCreateView, SectionDetailView,
    SubjectMasterListCreateView, SubjectMasterDetailView,
    CourseSubjectListCreateView, CourseSubjectDetailView,
    FacultySubjectAllocationListCreateView, FacultySubjectAllocationDetailView,
    FacultyAllocatedSectionsView,
    StudyMaterialListCreateView, StudyMaterialDetailView, StudyMaterialViewOnlyView
)
from .imports import SubjectMasterImportView, CourseSubjectImportView

urlpatterns = [
    path('academic-years/', AcademicYearListCreateView.as_view(), name='academic-year-list-create'),
    path('academic-years/<int:pk>/', AcademicYearDetailView.as_view(), name='academic-year-detail'),
    path('departments/', DepartmentListCreateView.as_view(), name='department-list-create'),
    path('departments/<int:pk>/', DepartmentDetailView.as_view(), name='department-detail'),
    path('programs/', ProgramListCreateView.as_view(), name='program-list-create'),
    path('programs/<int:pk>/', ProgramDetailView.as_view(), name='program-detail'),
    path('course-years/', CourseYearListCreateView.as_view(), name='course-year-list-create'),
    path('course-years/<int:pk>/', CourseYearDetailView.as_view(), name='course-year-detail'),
    # Backward compatibility alias for course-semesters
    path('course-semesters/', CourseYearListCreateView.as_view(), name='course-semester-list-create'),
    path('course-semesters/<int:pk>/', CourseYearDetailView.as_view(), name='course-semester-detail'),
    path('sections/', SectionListCreateView.as_view(), name='section-list-create'),
    path('sections/<int:pk>/', SectionDetailView.as_view(), name='section-detail'),
    path('subject-masters/import/template/', SubjectMasterImportView.as_view(), name='subject-master-import-template'),
    path('subject-masters/import/', SubjectMasterImportView.as_view(), name='subject-master-import'),
    path('subject-masters/', SubjectMasterListCreateView.as_view(), name='subject-master-list-create'),
    path('subject-masters/<int:pk>/', SubjectMasterDetailView.as_view(), name='subject-master-detail'),
    path('course-subjects/import/template/', CourseSubjectImportView.as_view(), name='course-subject-import-template'),
    path('course-subjects/import/', CourseSubjectImportView.as_view(), name='course-subject-import'),
    path('course-subjects/', CourseSubjectListCreateView.as_view(), name='course-subject-list-create'),
    path('course-subjects/<int:pk>/', CourseSubjectDetailView.as_view(), name='course-subject-detail'),
    path('faculty-subject-allocations/', FacultySubjectAllocationListCreateView.as_view(), name='faculty-allocation-list-create'),
    path('faculty-subject-allocations/<int:pk>/', FacultySubjectAllocationDetailView.as_view(), name='faculty-allocation-detail'),
    path('faculty-allocated-sections/', FacultyAllocatedSectionsView.as_view(), name='faculty-allocated-sections'),
    path('study-materials/', StudyMaterialListCreateView.as_view(), name='study-materials'),
    path('study-materials/<int:pk>/', StudyMaterialDetailView.as_view(), name='study-material-detail'),
    path('study-materials/view/', StudyMaterialViewOnlyView.as_view(), name='study-materials-view'),
]
