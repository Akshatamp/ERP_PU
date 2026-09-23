from django.core.management.base import BaseCommand
from django.utils import timezone
from examination.models import ExamSchedule, MarksEntry
from result.models import Result, GradeCard
from result.utils import calculate_grade, calculate_overall_grade
from academic.models import CourseYear, AcademicYear
from student.models import Student, StudentAcademicRecord

class Command(BaseCommand):
    help = 'Process IA1 marks into results and generate grade cards for PUC Science Year 1'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding result data...")

        # 1. Process Results from IA1 Exam Schedules
        schedules = ExamSchedule.objects.filter(exam_type__code='IA1', status='completed')
        if not schedules.exists():
            self.stdout.write(self.style.ERROR("No completed IA1 schedules found. Run seed_examinations first."))
            return

        result_count = 0
        for schedule in schedules:
            approved_marks = MarksEntry.objects.filter(exam_schedule=schedule, status='approved')
            for marks in approved_marks:
                result, created = Result.objects.get_or_create(
                    student=marks.student,
                    course_subject=schedule.course_subject,
                    exam_schedule=schedule,
                    defaults={
                        'max_marks': schedule.exam_type.max_marks,
                        'internal_marks': marks.marks_obtained,
                        'total_marks': marks.marks_obtained,
                        'status': 'published'
                    }
                )
                
                # Re-calculate grade if already exists
                grade, percentage = calculate_grade(result.total_marks, result.max_marks)
                result.grade = grade
                result.percentage = percentage
                result.is_pass = percentage >= 40
                result.save()
                result_count += 1
        
        self.stdout.write(self.style.SUCCESS(f"Processed {result_count} results."))

        # 2. Generate Grade Cards
        academic_year = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
        year1 = CourseYear.objects.get(program__code='PCMB', year_number=1, academic_year=academic_year)
        students = Student.objects.filter(current_section__course_year=year1)
        
        gc_count = 0
        for student in students:
            results = Result.objects.filter(student=student, exam_schedule__course_year=year1, status='published')
            if not results.exists():
                continue
                
            total_marks = sum(float(r.total_marks or 0) for r in results)
            max_marks = sum(float(r.max_marks or 100) for r in results)
            percentage = round(total_marks / max_marks * 100, 2) if max_marks > 0 else 0
            overall_grade = calculate_overall_grade(results)
            
            GradeCard.objects.update_or_create(
                student=student,
                course_year=year1,
                academic_year=academic_year,
                defaults={
                    'total_marks': total_marks,
                    'max_marks': max_marks,
                    'percentage': percentage,
                    'overall_grade': overall_grade,
                    'result_status': 'pass' if all(r.is_pass for r in results) else 'fail',
                    'is_published': True,
                    'published_at': timezone.now()
                }
            )
            
            # Update Academic Record
            academic_record = StudentAcademicRecord.objects.filter(student=student, course_year=year1).first()
            if academic_record:
                academic_record.total_marks = total_marks
                academic_record.percentage = percentage
                academic_record.save()
                
            gc_count += 1
            
        self.stdout.write(self.style.SUCCESS(f"Generated {gc_count} published grade cards."))
        self.stdout.write(self.style.SUCCESS("All result data seeded successfully."))
