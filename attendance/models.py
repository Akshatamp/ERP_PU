from django.db import models
from accounts.models import CustomUser
from academic.models import CourseSubject, Section, AcademicYear
from student.models import Student
from timetable.models import TimeSlot
from institution.models import InstitutionAwareModel

class Attendance(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved')
    ]

    faculty = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='attendance_sessions')
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.SET_NULL, null=True, blank=True, related_name='attendance_sessions')
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name='attendance_sessions')
    date = models.DateField()
    time_slot = models.ForeignKey(TimeSlot, on_delete=models.SET_NULL, null=True, blank=True, related_name='attendance_sessions')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='attendance_sessions')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    remarks = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    notified_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_attendances')
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['section', 'date', 'course_subject'],
                name='unique_section_date_course_subject'
            )
        ]
        ordering = ['-date']
        verbose_name_plural = 'Attendance Sessions'

    def __str__(self):
        return f"{self.date} - {self.section.name} - Daily Attendance"

class AttendanceRecord(InstitutionAwareModel):
    ATTENDANCE_STATUS_CHOICES = [
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('leave', 'Leave'),
        ('medical_leave', 'Medical Leave'),
        ('late', 'Late')
    ]

    attendance = models.ForeignKey(Attendance, on_delete=models.CASCADE, related_name='records')
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='attendance_records')
    status = models.CharField(max_length=20, choices=ATTENDANCE_STATUS_CHOICES, default='present')
    remarks = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('attendance', 'student')
        ordering = ['student__student_id']

    def __str__(self):
        return f"{self.student.student_id} - {self.status}"


class FacultyDailyAttendance(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('half_day', 'Half Day'),
        ('on_leave', 'On Leave'),
    ]

    faculty = models.ForeignKey(CustomUser, on_delete=models.PROTECT, related_name='daily_attendance')
    date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='present')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='faculty_attendance')
    marked_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='marked_faculty_attendance')
    time_in = models.TimeField(null=True, blank=True)
    time_out = models.TimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('faculty', 'date')
        ordering = ['-date']
        verbose_name = 'Faculty Daily Attendance'
        verbose_name_plural = 'Faculty Daily Attendances'

    def __str__(self):
        return f"{self.faculty.get_full_name()} - {self.date} - {self.status}"
