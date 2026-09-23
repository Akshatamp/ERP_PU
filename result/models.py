from django.db import models
from accounts.models import CustomUser
from academic.models import CourseSubject, Section, AcademicYear, CourseYear
from student.models import Student
from institution.models import InstitutionAwareModel

class Result(InstitutionAwareModel):
    STATUS_CHOICES = [
        ('processed', 'Processed'),
        ('verified', 'Verified'),
        ('published', 'Published'),
        ('rejected', 'Rejected')
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='results')
    course_subject = models.ForeignKey(CourseSubject, on_delete=models.PROTECT, related_name='results')
    exam_schedule = models.ForeignKey('examination.ExamSchedule', on_delete=models.PROTECT, related_name='results')
    internal_marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    external_marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    total_marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    max_marks = models.IntegerField(default=100)
    grade = models.CharField(max_length=5, blank=True)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    is_pass = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='processed')
    processed_at = models.DateTimeField(auto_now_add=True)
    verified_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_results')
    verified_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_results')
    approved_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)

    class Meta:
        unique_together = ('student', 'course_subject', 'exam_schedule')
        ordering = ['student__student_id', 'course_subject']

    def __str__(self):
        return f"{self.student.student_id} - {self.course_subject} - {self.grade}"

class GradeCard(InstitutionAwareModel):
    RESULT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('pass', 'Pass'),
        ('fail', 'Fail'),
        ('compartment', 'Compartment'),
        ('detained', 'Detained')
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='grade_cards')
    course_year = models.ForeignKey(CourseYear, on_delete=models.PROTECT, related_name='grade_cards')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='grade_cards')
    total_marks = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    max_marks = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    overall_grade = models.CharField(max_length=20, blank=True)
    result_status = models.CharField(max_length=20, choices=RESULT_STATUS_CHOICES, default='pass')
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'course_year', 'academic_year')
        ordering = ['-academic_year', 'course_year']

    def __str__(self):
        return f"{self.student.student_id} - {self.course_year} - {self.overall_grade}"

class StudentPromotion(InstitutionAwareModel):
    PROMOTION_STATUS_CHOICES = [
        ('promoted', 'Promoted'),
        ('detained', 'Detained'),
        ('passed', 'Passed'),
        ('withdrawn', 'Withdrawn')
    ]
    APPROVAL_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ]

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name='promotions')
    from_year = models.ForeignKey(CourseYear, on_delete=models.PROTECT, related_name='promotions_from')
    to_year = models.ForeignKey(CourseYear, on_delete=models.PROTECT, related_name='promotions_to')
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name='promotions')
    promotion_status = models.CharField(max_length=20, choices=PROMOTION_STATUS_CHOICES, default='promoted')
    failed_subjects = models.TextField(blank=True)
    remarks = models.TextField(blank=True)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_promotions')
    approved_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=APPROVAL_STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.student_id} - {self.from_year} -> {self.to_year}"
