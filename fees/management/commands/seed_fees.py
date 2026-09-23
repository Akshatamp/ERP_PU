import random
import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import CustomUser
from academic.models import AcademicYear, Program, CourseYear
from student.models import Student
from fees.models import FeeComponent, FeeStructure, FeeAssignment, FeePayment

class Command(BaseCommand):
    help = 'Seed fee components, structures, assignments, and sample payments'

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding fee data...")

        # 1. Create Fee Components
        components_data = [
            ('Tuition Fee', 'TUITION', 'mandatory', 50000),
            ('Exam Fee', 'EXAM', 'mandatory', 5000),
            ('Library Fee', 'LIBRARY', 'mandatory', 2000),
            ('Lab Fee', 'LAB', 'mandatory', 3000),
            ('Development Fee', 'DEV', 'mandatory', 5000),
        ]
        
        components = {}
        for name, code, ftype, _ in components_data:
            comp, _ = FeeComponent.objects.get_or_create(
                code=code,
                defaults={'name': name, 'fee_type': ftype}
            )
            components[code] = comp

        # 2. Get Academic Data
        try:
            ay = AcademicYear.objects.filter(is_current=True).first() or AcademicYear.objects.first()
            program = Program.objects.get(code='PCMB')
            year1 = CourseYear.objects.get(program=program, year_number=1, academic_year=ay)
            students = list(Student.objects.filter(current_section__course_year=year1))
            accountant = CustomUser.objects.filter(role__name='accountant').first() or CustomUser.objects.filter(role__name='super_admin').first()
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Prerequisite data missing: {e}"))
            return

        # 3. Create Fee Structures
        structures = []
        due_date = timezone.now().date() + datetime.timedelta(days=30)
        for name, code, ftype, amount in components_data:
            struct, _ = FeeStructure.objects.get_or_create(
                academic_year=ay,
                program=program,
                year_number=1,
                fee_component=components[code],
                defaults={
                    'amount': Decimal(amount),
                    'due_date': due_date,
                    'created_by': accountant
                }
            )
            structures.append(struct)

        # 4. Fee Assignments
        assignments = []
        for student in students:
            for struct in structures:
                assign, _ = FeeAssignment.objects.get_or_create(
                    student=student,
                    fee_structure=struct,
                    defaults={
                        'amount': struct.amount,
                        'original_amount': struct.amount,
                        'due_date': struct.due_date,
                        'assigned_by': accountant
                    }
                )
                assignments.append(assign)
        
        self.stdout.write(self.style.SUCCESS(f"Assigned {len(assignments)} fee records to students."))

        # 5. Create Sample Payments (randomly pick 5 students to pay something)
        sampled_students = random.sample(students, 5)
        for i, student in enumerate(sampled_students):
            # Pay Tuition Fee
            assign = FeeAssignment.objects.get(student=student, fee_structure__fee_component__code='TUITION')
            
            # 3 full payments, 2 partial
            paid_amount = assign.amount if i < 3 else assign.amount / 2
            
            receipt = f"REC-{timezone.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"
            payment = FeePayment.objects.create(
                receipt_number=receipt,
                student=student,
                fee_assignment=assign,
                amount_paid=paid_amount,
                payment_mode='online',
                status='successful',
                collected_by=accountant
            )
            
            # Update assignment status
            if paid_amount >= assign.amount:
                assign.status = 'paid'
            else:
                assign.status = 'partially_paid'
            assign.save()
            
            self.stdout.write(self.style.SUCCESS(f"Recorded payment {receipt} for {student.student_id}"))

        self.stdout.write(self.style.SUCCESS("All fee data seeded successfully."))
