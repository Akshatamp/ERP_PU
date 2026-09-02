from django.db import models
from django.core.exceptions import ValidationError
from accounts.models import CustomUser
from academic.models import CourseYear, Section, CourseSubject, AcademicYear, FacultySubjectAllocation
from institution.models import InstitutionAwareModel

class Classroom(InstitutionAwareModel):
    ROOM_TYPE_CHOICES = [
        ('lecture', 'Lecture Hall'),
        ('seminar', 'Seminar Hall'),
        ('smart', 'Smart Classroom'),
        ('other', 'Other')
    ]

    room_number = models.CharField(max_length=30)
    building = models.CharField(max_length=100, blank=True)
    floor = models.IntegerField(default=1)
    capacity = models.IntegerField(default=60)
    room_type = models.CharField(max_length=20, choices=ROOM_TYPE_CHOICES, default='lecture')
    has_projector = models.BooleanField(default=False)
    has_ac = models.BooleanField(default=False)
    has_whiteboard = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['building', 'room_number']
        constraints = [
            models.UniqueConstraint(fields=['institution', 'room_number'], name='unique_classroom_room_number_per_institution')
        ]

    def __str__(self):
        return f"{self.building} - {self.room_number}" if self.building else self.room_number

class Laboratory(InstitutionAwareModel):
    lab_code = models.CharField(max_length=30)
    name = models.CharField(max_length=200)
    building = models.CharField(max_length=100, blank=True)
    capacity = models.IntegerField(default=30)
    lab_type = models.CharField(max_length=100, blank=True)
    has_systems = models.BooleanField(default=False)
    system_count = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = 'Laboratories'
        ordering = ['lab_code']
        constraints = [
            models.UniqueConstraint(fields=['institution', 'lab_code'], name='unique_laboratory_lab_code_per_institution')
        ]

    def __str__(self):
        return f"{self.lab_code} - {self.name}"

class TimeSlot(InstitutionAwareModel):
    BREAK_TYPE_CHOICES = [
        ('none', 'None'),
        ('short_break', 'Short Break'),
        ('lunch', 'Lunch Break'),
        ('tea', 'Tea Break')
    ]

    slot_number = models.IntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    break_type = models.CharField(max_length=20, choices=BREAK_TYPE_CHOICES, default='none')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['start_time', 'end_time']

    def __str__(self):
        return f"Slot {self.slot_number}: {self.start_time.strftime('%H:%M')} - {self.end_time.strftime('%H:%M')}"

class TimetableEntry(InstitutionAwareModel):
    DAY_CHOICES = [
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday')
    ]

    course_year = models.ForeignKey(CourseYear, on_delete=models.CASCADE, related_name='timetable_entries')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='timetable_entries')
    faculty = models.ForeignKey(CustomUser, on_delete=models.PROTECT, related_name='timetable_entries')
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.PROTECT, related_name='timetable_entries')
    classroom = models.ForeignKey(Classroom, on_delete=models.SET_NULL, null=True, blank=True, related_name='timetable_entries')
    laboratory = models.ForeignKey(Laboratory, on_delete=models.SET_NULL, null=True, blank=True, related_name='timetable_entries')
    day = models.CharField(max_length=10, choices=DAY_CHOICES)
    time_slot = models.ForeignKey(TimeSlot, on_delete=models.PROTECT, related_name='timetable_entries')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='timetable_entries')
    is_published = models.BooleanField(default=False)
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_timetable_entries')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Timetable Entries'
        ordering = ['day', 'time_slot__slot_number']

    def __str__(self):
        return f"{self.day} - {self.time_slot} - {self.course_subject} - {self.section}"

    def clean(self):
        is_elective = getattr(self.course_subject, 'is_elective', False)

        faculty_conflict = TimetableEntry.objects.filter(
            faculty=self.faculty,
            day=self.day,
            time_slot=self.time_slot,
            academic_year=self.academic_year
        ).exclude(pk=self.pk)
        if faculty_conflict.exists():
            raise ValidationError(f"Faculty {self.faculty.get_full_name()} already has another entry on {self.day} at {self.time_slot}")

        if self.classroom:
            classroom_conflict = TimetableEntry.objects.filter(
                classroom=self.classroom,
                day=self.day,
                time_slot=self.time_slot,
                academic_year=self.academic_year
            ).exclude(pk=self.pk)
            if classroom_conflict.exists():
                raise ValidationError(f"Classroom {self.classroom.room_number} is already occupied on {self.day} at {self.time_slot}")

        if self.laboratory:
            lab_conflict = TimetableEntry.objects.filter(
                laboratory=self.laboratory,
                day=self.day,
                time_slot=self.time_slot,
                academic_year=self.academic_year
            ).exclude(pk=self.pk)
            if lab_conflict.exists():
                raise ValidationError(f"Laboratory {self.laboratory.lab_code} is already occupied on {self.day} at {self.time_slot}")

        # Optional language / elective entries run in parallel within a section
        # (e.g. Kannada, Hindi, Sanskrit in the same slot), each in its own room.
        # Skip the section-conflict check only for electives; non-elective subjects
        # still cannot have two entries for the same section at the same time.
        if not is_elective:
            section_conflict = TimetableEntry.objects.filter(
                section=self.section,
                day=self.day,
                time_slot=self.time_slot,
                academic_year=self.academic_year
            ).exclude(pk=self.pk)
            if section_conflict.exists():
                raise ValidationError(f"Section {self.section.name} already has another entry on {self.day} at {self.time_slot}")

        if not self.classroom and not self.laboratory:
            raise ValidationError("At least one of Classroom or Laboratory must be set")
        if self.classroom and self.laboratory:
            raise ValidationError("An entry cannot have both a Classroom and a Laboratory")

        allocation = FacultySubjectAllocation.objects.filter(
            faculty=self.faculty,
            course_subject=self.course_subject,
            section=self.section,
            academic_year=self.academic_year,
            is_active=True
        )
        if not allocation.exists():
            raise ValidationError(f"Faculty {self.faculty.get_full_name()} is not allocated to {self.course_subject} for section {self.section.name}")

        if self.faculty.role.name != 'faculty':
            raise ValidationError("The selected user must have the 'faculty' role")

    def save(self, *args, **kwargs):
        # Guard the one-subject/one-faculty-per-cell rule even when
        # full_clean() is bypassed (bulk creates, imports, direct saves).
        # Mirrors the checks in clean(): electives may run in parallel
        # within a section cell, non-electives may not; a faculty can never
        # be double-booked for the same day/slot/academic year.
        if self.section_id and self.day and self.time_slot_id and self.academic_year_id:
            is_elective = getattr(self.course_subject, 'is_elective', False)

            if not is_elective:
                section_conflict = TimetableEntry.objects.filter(
                    section=self.section,
                    day=self.day,
                    time_slot=self.time_slot,
                    academic_year=self.academic_year
                ).exclude(pk=self.pk)
                if section_conflict.exists():
                    raise ValidationError(
                        f"Section {self.section.name} already has another entry on {self.day} at {self.time_slot}"
                    )

            if self.faculty_id:
                faculty_conflict = TimetableEntry.objects.filter(
                    faculty=self.faculty,
                    day=self.day,
                    time_slot=self.time_slot,
                    academic_year=self.academic_year
                ).exclude(pk=self.pk)
                if faculty_conflict.exists():
                    raise ValidationError(
                        f"Faculty {self.faculty.get_full_name()} already has another entry on {self.day} at {self.time_slot}"
                    )

        super().save(*args, **kwargs)
