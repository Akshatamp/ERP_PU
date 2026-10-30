from django.urls import path
from .views import (
    ClassroomListCreateView, ClassroomDetailView,
    LaboratoryListCreateView, LaboratoryDetailView,
    TimeSlotListCreateView, TimeSlotDetailView,
    TimetableColumnListCreateView, TimetableColumnDetailView,
    TimetableEntryListCreateView, TimetableEntryDetailView,
    TimetablePublishView, TimetableViewBySection, TimetableViewByFaculty,
    TimetableSectionNotifyView,
    TimetableImportBatchListView, TimetableImportBatchDestroyView,
    TimetableImportBatchFileView
)
from .imports import TimetableEntryImportView

urlpatterns = [
    path('classrooms/', ClassroomListCreateView.as_view(), name='classroom-list-create'),
    path('classrooms/<int:pk>/', ClassroomDetailView.as_view(), name='classroom-detail'),
    path('laboratories/', LaboratoryListCreateView.as_view(), name='laboratory-list-create'),
    path('laboratories/<int:pk>/', LaboratoryDetailView.as_view(), name='laboratory-detail'),
    path('time-slots/', TimeSlotListCreateView.as_view(), name='time-slot-list-create'),
    path('time-slots/<int:pk>/', TimeSlotDetailView.as_view(), name='time-slot-detail'),
    path('columns/', TimetableColumnListCreateView.as_view(), name='timetable-column-list-create'),
    path('columns/<int:pk>/', TimetableColumnDetailView.as_view(), name='timetable-column-detail'),
    path('timetable-entries/import/template/', TimetableEntryImportView.as_view(), name='timetable-entry-import-template'),
    path('timetable-entries/import/', TimetableEntryImportView.as_view(), name='timetable-entry-import'),
    path('timetable-entries/import/batches/', TimetableImportBatchListView.as_view(), name='timetable-import-batches'),
    path('timetable-entries/import/batches/<int:pk>/', TimetableImportBatchDestroyView.as_view(), name='timetable-import-batch-detail'),
    path(f'timetable-entries/import/batches/<int:pk>/<str:kind>/', TimetableImportBatchFileView.as_view(), name='timetable-import-batch-file'),
    path('timetable-entries/', TimetableEntryListCreateView.as_view(), name='timetable-entry-list-create'),
    path('timetable-entries/<int:pk>/', TimetableEntryDetailView.as_view(), name='timetable-entry-detail'),
    path('timetable-entries/publish/', TimetablePublishView.as_view(), name='timetable-publish'),
    path('timetable/notify-section/', TimetableSectionNotifyView.as_view(), name='timetable-notify-section'),
    path('timetable/by-section/', TimetableViewBySection.as_view(), name='timetable-by-section'),
    path('timetable/by-faculty/', TimetableViewByFaculty.as_view(), name='timetable-by-faculty'),
]
