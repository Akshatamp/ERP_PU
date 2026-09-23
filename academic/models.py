from django.db import models
import re
from accounts.models import CustomUser
from institution.models import InstitutionAwareModel


def _date_year(value):
    if hasattr(value, 'year'):
        return value.year
    match = re.match(r'\s*(\d{4})', str(value or ''))
    return int(match.group(1)) if match else None


def normalize_year_label(value, start_date=None, end_date=None):
    """Normalize an academic year label to YYYY-YYYY form.
    '2026-27', '2026-2027', '26-27', '2026/2027' -> '2026-2027'.
    Falls back to deriving the label from start/end dates when the
    label is blank or not a year range.
    """
    raw = (value or '').strip()
    match = re.fullmatch(r'(\d{2,4})\s*[-/]\s*(\d{2,4})', raw)
    if match:
        y1, y2 = int(match.group(1)), int(match.group(2))
        if y1 < 100:
            y1 += 2000
        if y2 < 100:
            y2 += 2000
        return f'{y1:04d}-{y2:04d}'
    y1 = _date_year(start_date)
    y2 = _date_year(end_date)
    if y1 is not None and y2 is not None:
        return f'{y1:04d}-{y2:04d}'
    return raw or None

class AcademicYear(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('upcoming', 'Upcoming'),
        ('active', 'Active'),
        ('completed', 'Completed'),
    ]

    year = models.CharField(max_length=20)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='upcoming')
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='academic_years_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('institution', 'year')
        ordering = ['-is_current', '-start_date']
        verbose_name = 'Academic Year'
        verbose_name_plural = 'Academic Years'

    def __str__(self):
        return self.year

    def save(self, *args, **kwargs):
        self.year = normalize_year_label(self.year, self.start_date, self.end_date)
        if self.is_current:
            AcademicYear.objects.filter(is_current=True).update(is_current=False)
        super().save(*args, **kwargs)


class Department(InstitutionAwareModel):
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    short_name = models.CharField(max_length=50)
    description = models.TextField(blank=True)
    hod = models.OneToOneField(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='headed_department')
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='departments_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('institution', 'code')
        ordering = ['code']
        verbose_name = 'Stream'
        verbose_name_plural = 'Streams'

    def __str__(self):
        return f"{self.code} - {self.name}"


class Program(InstitutionAwareModel):
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='programs')
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=200)
    short_name = models.CharField(max_length=50)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='programs_created')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('department', 'code')
        ordering = ['code']
        verbose_name = 'Subject Combination'
        verbose_name_plural = 'Subject Combinations'

    def __str__(self):
        return f"{self.code} - {self.name}"


class CourseYear(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('upcoming', 'Upcoming'),
        ('active', 'Active'),
        ('completed', 'Completed'),
    ]
    YEAR_CHOICES = [
        (1, 'Year I'),
        (2, 'Year II'),
    ]

    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name='course_years')
    year_number = models.IntegerField(choices=YEAR_CHOICES)
    name = models.CharField(max_length=100)
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='course_years')
    is_current = models.BooleanField(default=False)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='upcoming')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('program', 'year_number', 'academic_year')
        ordering = ['year_number']
        verbose_name = 'Course Year'
        verbose_name_plural = 'Course Years'

    def __str__(self):
        return f"{self.program.code} - {self.name}"


class Section(InstitutionAwareModel):
    course_year = models.ForeignKey(CourseYear, on_delete=models.CASCADE, related_name='sections')
    name = models.CharField(max_length=10)
    capacity = models.IntegerField(default=60)
    class_teacher = models.ForeignKey('hr.Employee', on_delete=models.SET_NULL, null=True, blank=True, related_name='mentored_sections')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('course_year', 'name')
        ordering = ['name']
        verbose_name = 'Section'
        verbose_name_plural = 'Sections'

    def __str__(self):
        return f"{self.course_year} - Section {self.name}"


class SubjectMaster(InstitutionAwareModel):
    SUBJECT_TYPE_CHOICES = [
        ('theory', 'Theory'),
        ('practical', 'Practical'),
    ]

    code = models.CharField(max_length=30)
    name = models.CharField(max_length=200)
    short_name = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    credit = models.IntegerField(default=1, help_text='Number of credits for this subject')
    subject_type = models.CharField(max_length=20, choices=SUBJECT_TYPE_CHOICES, default='theory')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('institution', 'code')
        ordering = ['code']
        verbose_name = 'Subject Master'
        verbose_name_plural = 'Subject Masters'

    def __str__(self):
        return f"{self.code} - {self.name}"


class CourseSubject(InstitutionAwareModel):
    course_year = models.ForeignKey(CourseYear, on_delete=models.CASCADE, related_name='subjects')
    subject = models.ForeignKey(SubjectMaster, on_delete=models.PROTECT, related_name='course_subjects')
    is_elective = models.BooleanField(default=False)
    is_practical = models.BooleanField(default=False)
    lecture_hours_per_week = models.IntegerField(default=3)
    practical_hours_per_week = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('course_year', 'subject')
        ordering = ['subject__code']
        verbose_name = 'Course Subject'
        verbose_name_plural = 'Course Subjects'

    def __str__(self):
        return f"{self.course_year} - {self.subject.code}"


class FacultySubjectAllocation(InstitutionAwareModel):
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.CASCADE, related_name='faculty_allocations')
    faculty = models.ForeignKey(CustomUser, on_delete=models.PROTECT, related_name='subject_allocations')
    section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True, related_name='faculty_allocations')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='faculty_allocations')
    is_active = models.BooleanField(default=True)
    allocated_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='allocations_made')
    allocated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('course_subject', 'faculty', 'section', 'academic_year')
        ordering = ['-allocated_at']
        verbose_name = 'Faculty Subject Allocation'
        verbose_name_plural = 'Faculty Subject Allocations'

    def __str__(self):
        return f"{self.faculty} - {self.course_subject}"

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.faculty and self.faculty.role.name != 'faculty':
            raise ValidationError({'faculty': 'Faculty must have role=faculty'})


class StudyMaterial(InstitutionAwareModel):
    MATERIAL_TYPE_CHOICES = [
        ('lecture_notes', 'Lecture Notes'),
        ('reference', 'Reference Material'),
        ('assignment', 'Assignment'),
        ('question_paper', 'Question Paper'),
        ('other', 'Other'),
    ]

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    material_type = models.CharField(max_length=20, choices=MATERIAL_TYPE_CHOICES, default='lecture_notes')
    file = models.FileField(upload_to='study_materials/%Y/%m/')
    file_name = models.CharField(max_length=255, blank=True)
    file_size = models.FloatField(blank=True, null=True)
    faculty = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='study_materials')
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.CASCADE, related_name='study_materials')
    section = models.ForeignKey(Section, on_delete=models.SET_NULL, null=True, blank=True, related_name='study_materials')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='study_materials')
    is_active = models.BooleanField(default=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'Study Material'
        verbose_name_plural = 'Study Materials'

    def __str__(self):
        return f"{self.title} - {self.course_subject.subject.name}"
