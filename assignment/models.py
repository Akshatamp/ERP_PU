from django.db import models
from accounts.models import CustomUser
from academic.models import CourseSubject, Section, AcademicYear
from student.models import Student
from institution.models import InstitutionAwareModel

class Assignment(InstitutionAwareModel):
    ASSIGNMENT_TYPE_CHOICES = [
        ('homework', 'Homework'),
        ('lab', 'Lab Assignment'),
        ('project', 'Project'),
        ('presentation', 'Presentation'),
        ('quiz', 'Quiz Assignment'),
        ('other', 'Other')
    ]
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('closed', 'Closed'),
        ('evaluated', 'Evaluated')
    ]

    title = models.CharField(max_length=300)
    description = models.TextField()
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.PROTECT, related_name='assignments')
    section = models.ForeignKey(Section, on_delete=models.PROTECT, related_name='assignments', null=True, blank=True)
    faculty = models.ForeignKey(CustomUser, on_delete=models.PROTECT, related_name='assignments')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='assignments')
    assignment_type = models.CharField(max_length=20, choices=ASSIGNMENT_TYPE_CHOICES, default='homework')
    max_marks = models.IntegerField(default=100)
    due_date = models.DateTimeField()
    submission_date = models.DateTimeField(null=True, blank=True)
    attachment = models.FileField(upload_to='assignments/%Y/%m/', blank=True, null=True)
    is_published = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # Show recently added assignments first in management/list views.
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.title} - {self.course_subject}"

class AssignmentSubmission(InstitutionAwareModel):
    SUBMISSION_STATUS_CHOICES = [
        ('not_submitted', 'Not Submitted'),
        ('submitted', 'Submitted'),
        ('late', 'Late Submission'),
        ('evaluated', 'Evaluated'),
        ('reverted', 'Reverted')
    ]

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name='submissions')
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='assignment_submissions')
    submission_text = models.TextField(blank=True)
    attachment = models.FileField(upload_to='submissions/%Y/%m/', blank=True, null=True)
    marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=SUBMISSION_STATUS_CHOICES, default='not_submitted')
    submitted_at = models.DateTimeField(null=True, blank=True)
    evaluated_at = models.DateTimeField(null=True, blank=True)
    evaluated_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='evaluated_submissions')
    # HOD Approval fields
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_submissions')
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)

    class Meta:
        unique_together = ('assignment', 'student')
        ordering = ['student__student_id']

    def __str__(self):
        return f"{self.student.student_id} - {self.assignment.title}"
