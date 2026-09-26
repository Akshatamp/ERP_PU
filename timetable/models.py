from django.db import models
from django.core.exceptions import ValidationError
from django.db.models.signals import pre_delete
from django.dispatch import receiver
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

class TimetableColumn(InstitutionAwareModel):
    """A timetable grid column (day) managed from the View Timetable builder.

    `name` is the display label ("Monday", "Extra Lab"); `day_code` is the
    value stored on TimetableEntry.day so entries keep matching their column.
    Columns are institution-wide and seeded with Monday-Saturday.
    """
    name = models.CharField(max_length=50)
    day_code = models.CharField(max_length=50)
    column_number = models.IntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['column_number']
        constraints = [
            models.UniqueConstraint(fields=['institution', 'name'], name='unique_timetable_column_name_per_institution'),
            models.UniqueConstraint(fields=['institution', 'day_code'], name='unique_timetable_column_day_code_per_institution'),
        ]

    def __str__(self):
        return self.name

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
    # Free-form since the builder grid supports custom columns; seeded
    # entries still use the DAY_CHOICES codes ('monday', 'tuesday', ...)
    day = models.CharField(max_length=50)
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
        # Break slots (short break / lunch / tea) cannot hold entries
        if self.time_slot_id and self.time_slot.break_type != 'none':
            raise ValidationError(
                f"Entries are not allowed in a {self.time_slot.get_break_type_display()} slot"
            )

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

        # Parallel entries within a section cell are allowed ONLY for
        # electives (e.g. Kannada/Hindi/Sanskrit language options), each in
        # its own room: a cell may hold multiple entries only when every
        # entry in it is an elective.
        cell_entries = TimetableEntry.objects.filter(
            section=self.section,
            day=self.day,
            time_slot=self.time_slot,
            academic_year=self.academic_year
        ).exclude(pk=self.pk)
        if cell_entries.exists():
            if not is_elective:
                raise ValidationError(
                    f"Section {self.section.name} already has another entry on {self.day} at {self.time_slot}"
                )
            if cell_entries.filter(course_subject__is_elective=False).exists():
                raise ValidationError(
                    f"Section {self.section.name} already has a non-elective subject on {self.day} at {self.time_slot} - only elective subjects can run in parallel"
                )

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
        # Break slots (short break / lunch / tea) cannot hold entries
        if self.time_slot_id and self.time_slot.break_type != 'none':
            raise ValidationError(
                f"Entries are not allowed in a {self.time_slot.get_break_type_display()} slot"
            )

        # Guard the one-subject/one-faculty-per-cell rule even when
        # full_clean() is bypassed (bulk creates, imports, direct saves).
        # Mirrors clean(): a cell may hold multiple entries only when every
        # entry is an elective; a faculty can never be double-booked for the
        # same day/slot/academic year.
        if self.section_id and self.day and self.time_slot_id and self.academic_year_id:
            is_elective = getattr(self.course_subject, 'is_elective', False)

            cell_entries = TimetableEntry.objects.filter(
                section=self.section,
                day=self.day,
                time_slot=self.time_slot,
                academic_year=self.academic_year
            ).exclude(pk=self.pk)
            if cell_entries.exists():
                if not is_elective:
                    raise ValidationError(
                        f"Section {self.section.name} already has another entry on {self.day} at {self.time_slot}"
                    )
                if cell_entries.filter(course_subject__is_elective=False).exists():
                    raise ValidationError(
                        f"Section {self.section.name} already has a non-elective subject on {self.day} at {self.time_slot} - only elective subjects can run in parallel"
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


class TimetableImportBatch(InstitutionAwareModel):
    """Audit record for one committed Excel bulk import of timetable entries.

    Rows are attributed to the import through ``sections`` and ``academic_year``
    so the optional source image/PDF can be surfaced again on the section-scoped
    View Timetable page.
    """

    ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
    ALLOWED_PDF_EXTENSIONS = {'.pdf'}
    MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024

    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.CASCADE, related_name='timetable_import_batches'
    )
    sections = models.ManyToManyField(
        Section, related_name='timetable_import_batches', blank=True
    )
    source_filename = models.CharField(max_length=255, blank=True)
    image = models.FileField(upload_to='timetable/imports/%Y/%m/', blank=True, null=True)
    pdf = models.FileField(upload_to='timetable/imports/%Y/%m/', blank=True, null=True)
    total_rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='timetable_import_batches'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['institution', 'academic_year', 'created_at']),
        ]

    def __str__(self):
        label = self.source_filename or 'Timetable import'
        return f"{label} ({self.created_at:%Y-%m-%d %H:%M})"

    @property
    def has_image(self):
        return bool(self.image)

    @property
    def has_pdf(self):
        return bool(self.pdf)


@receiver(pre_delete, sender=TimetableImportBatch)
def delete_timetable_import_batch_files(sender, instance, **kwargs):
    for field in ('image', 'pdf'):
        attachment = getattr(instance, field, None)
        if not attachment:
            continue
        try:
            attachment.delete(save=False)
        except OSError:
            pass
