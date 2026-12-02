from django.db import models
from django.core.exceptions import ValidationError
from accounts.models import CustomUser
from academic.models import CourseYear, CourseSubject, Section, AcademicYear
from student.models import Student
from institution.models import InstitutionAwareModel

class ExamType(InstitutionAwareModel):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=30)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['code', 'institution'],
                name='unique_exam_type_code_per_institution'
            )
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"

class ExamSchedule(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('scheduled', 'Scheduled'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ]

    exam_type = models.ForeignKey(ExamType, on_delete=models.PROTECT, related_name='schedules')
    course_year = models.ForeignKey(CourseYear, on_delete=models.PROTECT, related_name='exam_schedules')
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.PROTECT, related_name='exam_schedules')
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name='exam_schedules', null=True, blank=True)
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='exam_schedules')
    exam_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_marks = models.IntegerField(default=100)
    pass_marks = models.IntegerField(default=40)
    exam_duration_minutes = models.IntegerField(default=180)
    classroom = models.ForeignKey('timetable.Classroom', on_delete=models.SET_NULL, null=True, blank=True, related_name='exam_schedules')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled')
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='created_exam_schedules')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # Show recently added schedules first in management/list views.
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.exam_type.code} - {self.course_subject} - {self.exam_date}"

class HallTicket(InstitutionAwareModel):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='hall_tickets')
    exam_schedule = models.ForeignKey(ExamSchedule, on_delete=models.PROTECT, related_name='hall_tickets')
    hall_ticket_number = models.CharField(max_length=50, unique=True)
    seat_number = models.CharField(max_length=20, blank=True)
    classroom = models.ForeignKey('timetable.Classroom', on_delete=models.SET_NULL, null=True, blank=True)
    is_generated = models.BooleanField(default=True)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'exam_schedule')

    def __str__(self):
        return self.hall_ticket_number

class SeatingArrangement(InstitutionAwareModel):
    exam_schedule = models.ForeignKey(ExamSchedule, on_delete=models.CASCADE, related_name='seating_arrangements')
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='seating_arrangements')
    classroom = models.ForeignKey('timetable.Classroom', on_delete=models.PROTECT, related_name='seating_arrangements')
    seat_number = models.CharField(max_length=20)
    hall_ticket = models.OneToOneField('HallTicket', on_delete=models.CASCADE, null=True, blank=True, related_name='seating_arrangement')

    class Meta:
        unique_together = [
            ('exam_schedule', 'student'),
            ('exam_schedule', 'classroom', 'seat_number')
        ]

    def __str__(self):
        return f"{self.student.student_id} - Seat {self.seat_number}"

class InvigilatorAssignment(InstitutionAwareModel):
    exam_schedule = models.ForeignKey(ExamSchedule, on_delete=models.CASCADE, related_name='invigilators')
    faculty = models.ForeignKey(CustomUser, on_delete=models.PROTECT, related_name='invigilation_duties')
    classroom = models.ForeignKey('timetable.Classroom', on_delete=models.PROTECT, related_name='invigilation_duties')

    class Meta:
        unique_together = ('exam_schedule', 'faculty')

    def __str__(self):
        return f"{self.faculty.get_full_name()} - {self.exam_schedule} - {self.classroom.room_number}"

class MarksEntry(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('entered', 'Entered'),
        ('verified', 'Verified'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ]

    exam_schedule = models.ForeignKey(ExamSchedule, on_delete=models.PROTECT, related_name='marks_entries')
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='marks_entries')
    marks_obtained = models.DecimalField(max_digits=6, decimal_places=2)
    is_absent = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='entered')
    entered_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='entered_marks')
    verified_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_marks')
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_marks')
    entered_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)

    class Meta:
        unique_together = ('exam_schedule', 'student')

    def clean(self):
        max_marks = self.exam_schedule.max_marks
        if self.marks_obtained > max_marks:
            raise ValidationError(f"Marks obtained ({self.marks_obtained}) cannot exceed maximum marks ({max_marks})")
        if self.is_absent and self.marks_obtained != 0:
            raise ValidationError("Marks obtained must be 0 if student is absent")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.student_id} - {self.exam_schedule} - {self.marks_obtained}"
