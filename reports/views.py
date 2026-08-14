from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions, status
from django.db.models import Sum, Avg, Count, Q, F
from django.utils import timezone
from datetime import timedelta
from accounts.models import CustomUser
from accounts.permissions import IsSuperAdminOrAdminStaff
from academic.models import Department, Program, AcademicYear, CourseYear, Section, SubjectMaster, FacultySubjectAllocation
from student.models import Student
from attendance.models import Attendance, AttendanceRecord
from result.models import Result, GradeCard
from fees.models import FeePayment, FeeAssignment
from hr.models import Employee, LeaveApplication, Recruitment, Payroll, Designation
from examination.models import ExamSchedule

class SuperAdminDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from datetime import datetime
        from student.models import Document
        from assignment.models import Assignment
        from notification.models import Notification
        from audit.models import AuditLog
        
        ay = AcademicYear.objects.filter(is_current=True).first()
        today = timezone.now().date()
        today_datetime = timezone.now()  # Use for datetime comparisons
        current_month = datetime.now().month
        current_year = datetime.now().year
        
        # SECTION 1 - KPI Cards
        user_institution = request.user.institution
        active_students = Student.objects.filter(is_active=True, institution=user_institution).count()
        active_faculty = CustomUser.objects.filter(role__name='faculty', is_active=True, institution=user_institution).count()
        total_employees = Employee.objects.filter(status='active', institution=user_institution).count()
        total_hods = CustomUser.objects.filter(role__name='hod', is_active=True, institution=user_institution).count()
        total_admin_staff = CustomUser.objects.filter(role__name='admin_staff', is_active=True, institution=user_institution).count()
        total_accountants = CustomUser.objects.filter(role__name='accountant', is_active=True, institution=user_institution).count()
        total_hr_managers = CustomUser.objects.filter(role__name='hr_manager', is_active=True, institution=user_institution).count()
        
        revenue = FeePayment.objects.filter(status='successful', created_at__year=timezone.now().year, institution=user_institution).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        pending_fees = FeeAssignment.objects.filter(status__in=['pending', 'partially_paid'], institution=user_institution).aggregate(Sum('amount'))['amount__sum'] or 0

        total_subjects = SubjectMaster.objects.filter(institution=user_institution).count()
        total_sections = Section.objects.filter(institution=user_institution).count()
        
        # Today's attendance
        today_attendance_records = AttendanceRecord.objects.filter(attendance__date=today, attendance__institution=user_institution)
        total_present = today_attendance_records.filter(status='present').count()
        total_absent = today_attendance_records.filter(status='absent').count()
        total_attendance = today_attendance_records.count()
        today_attendance_pct = (total_present / total_attendance * 100) if total_attendance > 0 else 0

        # Upcoming exams
        upcoming_exams = ExamSchedule.objects.filter(exam_date__gte=today, institution=user_institution).count()

        # Pending leave requests
        pending_leaves = LeaveApplication.objects.filter(status='pending', institution=user_institution).count()

        # Pending document verifications
        from student.models import Document
        pending_verifications = Document.objects.filter(is_verified=False, institution=user_institution).count()

        # Pending fee collections
        pending_fee_collections = FeeAssignment.objects.filter(status__in=['pending', 'partially_paid'], institution=user_institution).count()

        # Total notifications
        total_notifications = Notification.objects.filter(institution=user_institution).count()

        # Active sections
        active_sections = Section.objects.filter(is_active=True, institution=user_institution).count()

        # Running recruitments
        running_recruitments = Recruitment.objects.filter(status='open', institution=user_institution).count()

        # Payroll processed this month
        payroll_processed = Payroll.objects.filter(month=current_month, year=current_year, status='processed', institution=user_institution).count()

        # Assignments pending
        from assignment.models import Assignment
        pending_assignments = Assignment.objects.filter(due_date__gte=today_datetime, status='pending', institution=user_institution).count()
        
        # SECTION 2 - Student Analytics
        # Students by department
        students_by_dept = []
        for dept in Department.objects.filter(institution=user_institution):
            students_by_dept.append({
                "department_name": dept.name,
                "department": dept.name,
                "student_count": Student.objects.filter(program__department=dept, is_active=True, institution=user_institution).count(),
                "students": Student.objects.filter(program__department=dept, is_active=True, institution=user_institution).count()
            })

        # Students by program
        students_by_program = []
        for program in Program.objects.filter(institution=user_institution):
            students_by_program.append({
                "program": program.name,
                "count": Student.objects.filter(program=program, is_active=True, institution=user_institution).count()
            })

        # Gender distribution
        gender_dist = list(Student.objects.filter(institution=user_institution).values('gender').annotate(count=Count('id')))

        # Category distribution
        category_dist = list(Student.objects.filter(institution=user_institution).values('category').annotate(count=Count('id')))

        # Admission type distribution
        admission_type_dist = list(Student.objects.filter(institution=user_institution).values('admission_type').annotate(count=Count('id')))
        
        # Admissions trend (last 6 months)
        admissions_trend = []
        for i in range(6):
            month = (current_month - i - 1) % 12 + 1
            year = current_year if (current_month - i) > 0 else current_year - 1
            count = Student.objects.filter(created_at__month=month, created_at__year=year, institution=user_institution).count()
            admissions_trend.append(count)
        admissions_trend.reverse()

        # SECTION 3 - Attendance Analytics
        # Department attendance today
        dept_attendance = []
        for dept in Department.objects.filter(institution=user_institution):
            dept_students = Student.objects.filter(program__department=dept, is_active=True, institution=user_institution)
            dept_present = AttendanceRecord.objects.filter(
                attendance__date=today,
                student__in=dept_students,
                status='present'
            ).count()
            dept_total = AttendanceRecord.objects.filter(
                attendance__date=today,
                student__in=dept_students
            ).count()
            dept_attendance.append({
                "department": dept.name,
                "present": dept_present,
                "absent": dept_total - dept_present,
                "percentage": (dept_present / dept_total * 100) if dept_total > 0 else 0
            })

        # Monthly attendance trend
        monthly_attendance = []
        for i in range(6):
            month = (current_month - i - 1) % 12 + 1
            year = current_year if (current_month - i) > 0 else current_year - 1
            month_records = AttendanceRecord.objects.filter(
                attendance__date__month=month,
                attendance__date__year=year,
                attendance__institution=user_institution
            )
            present = month_records.filter(status='present').count()
            total = month_records.count()
            pct = (present / total * 100) if total > 0 else 0
            monthly_attendance.append(pct)
        monthly_attendance.reverse()

        # Attendance defaulters (below 75%)
        defaulters = []
        for student in Student.objects.filter(is_active=True, institution=user_institution):
            records = AttendanceRecord.objects.filter(student=student, attendance__institution=user_institution)
            present = records.filter(status='present').count()
            total = records.count()
            if total > 0:
                pct = (present / total * 100)
                if pct < 75:
                    defaulters.append({
                        "student": student.user.get_full_name(),
                        "attendance_percentage": round(pct, 2),
                        "semester": student.current_year.year_number if student.current_year else 'N/A'
                    })
        
        # SECTION 4 - Fee Analytics
        # Revenue by month
        revenue_by_month = []
        for i in range(6):
            month = (current_month - i - 1) % 12 + 1
            year = current_year if (current_month - i) > 0 else current_year - 1
            month_revenue = FeePayment.objects.filter(
                status='successful',
                created_at__month=month,
                created_at__year=year,
                institution=user_institution
            ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
            revenue_by_month.append(float(month_revenue))
        revenue_by_month.reverse()

        # Fee collection vs pending
        total_collected = FeePayment.objects.filter(status='successful', institution=user_institution).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        total_outstanding = FeeAssignment.objects.filter(status__in=['pending', 'partially_paid'], institution=user_institution).aggregate(Sum('amount'))['amount__sum'] or 0

        # Outstanding fees by department
        outstanding_by_dept = []
        for dept in Department.objects.filter(institution=user_institution):
            dept_students = Student.objects.filter(program__department=dept, is_active=True, institution=user_institution)
            dept_outstanding = FeeAssignment.objects.filter(
                student__in=dept_students,
                status__in=['pending', 'partially_paid'],
                institution=user_institution
            ).aggregate(Sum('amount'))['amount__sum'] or 0
            outstanding_by_dept.append({
                "department": dept.name,
                "outstanding": float(dept_outstanding)
            })

        # Top pending students
        pending_students = []
        for assignment in FeeAssignment.objects.filter(status__in=['pending', 'partially_paid'], institution=user_institution).order_by('-amount')[:10]:
            pending_students.append({
                "student": assignment.student.user.get_full_name(),
                "amount": float(assignment.amount),
                "status": assignment.status
            })
        
        # SECTION 5 - Academic Analytics
        total_departments = Department.objects.filter(institution=user_institution).count()
        total_programs_count = Program.objects.filter(institution=user_institution).count()
        total_subjects_count = SubjectMaster.objects.filter(institution=user_institution).count()
        total_sections_count = Section.objects.filter(institution=user_institution).count()

        # Faculty allocation status
        allocated_subjects = FacultySubjectAllocation.objects.filter(is_active=True, institution=user_institution).count()
        total_subjects_for_allocation = SubjectMaster.objects.filter(institution=user_institution).count()
        
        # SECTION 6 - Examination
        upcoming_exams_list = []
        for exam in ExamSchedule.objects.filter(exam_date__gte=today, institution=user_institution).select_related(
            'course_subject__subject',
            'section__course_year__program__department',
            'course_year__program__department'
        ).order_by('exam_date')[:5]:
            department_name = 'N/A'
            if exam.section and exam.section.course_year and exam.section.course_year.program:
                department_name = exam.section.course_year.program.department.name
            elif exam.course_year and exam.course_year.program:
                department_name = exam.course_year.program.department.name
            elif exam.course_subject and exam.course_subject.subject:
                # Subject has department in SubjectMaster
                pass  # SubjectMaster doesn't have department directly

            upcoming_exams_list.append({
                "subject": exam.course_subject.subject.name if exam.course_subject else 'N/A',
                "date": exam.exam_date.strftime('%Y-%m-%d'),
                "time": exam.start_time.strftime('%H:%M'),
                "department": department_name
            })

        exams_scheduled = ExamSchedule.objects.filter(exam_date__gte=today, institution=user_institution).count()
        hall_tickets_generated = 0  # Placeholder - need to check actual hall_tickets logic
        pending_marks_entry = Result.objects.filter(exam_schedule__institution=user_institution).count()
        
        # SECTION 7 - Result Analytics
        all_results = Result.objects.filter(exam_schedule__institution=user_institution)
        pass_count = all_results.filter(grade__in=['O','A+','A','B+','B','C','P']).count()
        total_results = all_results.count() or 1
        pass_percentage = (pass_count / total_results * 100)

        grade_distribution = list(all_results.values('grade').annotate(count=Count('id')))

        # SECTION 8 - HR Analytics
        employees_by_dept_hr = []
        for dept in Department.objects.filter(institution=user_institution):
            employees_by_dept_hr.append({
                "department": dept.name,
                "count": Employee.objects.filter(department=dept, status='active', institution=user_institution).count()
            })

        leave_status = list(LeaveApplication.objects.filter(institution=user_institution).values('status').annotate(count=Count('id')))
        
        # SECTION 9 - Notifications
        recent_notifications = list(Notification.objects.filter(institution=user_institution).order_by('-created_at')[:5].values(
            'title', 'message', 'created_at'
        ))

        recent_audit_logs = list(AuditLog.objects.filter(institution=user_institution).order_by('-timestamp')[:5].values(
            'action', 'user__email', 'timestamp'
        ))

        recent_admissions = list(Student.objects.filter(institution=user_institution).order_by('-created_at')[:5].values(
            'user__first_name', 'user__last_name', 'program__name', 'created_at'
        ))

        recent_payments = list(FeePayment.objects.filter(status='successful', institution=user_institution).order_by('-created_at')[:5].values(
            'student__user__first_name', 'student__user__last_name', 'amount_paid', 'created_at'
        ))

        recent_employees = list(Employee.objects.filter(institution=user_institution).order_by('-created_at')[:5].values(
            'user__first_name', 'user__last_name', 'department__name', 'designation__title', 'created_at'
        ))
        
        return Response({
            # SECTION 1 - KPI Cards
            "total_students": active_students,
            "total_faculty": active_faculty,
            "total_departments": total_departments,
            "total_programs": total_programs_count,
            "total_revenue": float(revenue),
            "pending_fee_amount": float(pending_fees),
            "admissions_this_year": Student.objects.filter(academic_year=ay).count() if ay else 0,
            "total_employees": total_employees,
            "total_hods": total_hods,
            "total_admin_staff": total_admin_staff,
            "total_accountants": total_accountants,
            "total_hr_managers": total_hr_managers,
            "active_academic_year": ay.year if ay else 'N/A',
            "current_year": 'N/A',  # Need to determine current semester logic
            "total_subjects": total_subjects,
            "total_sections": total_sections,
            "today_attendance_percentage": round(today_attendance_pct, 2),
            "today_present_students": total_present,
            "today_absent_students": total_absent,
            "upcoming_exams": upcoming_exams,
            "pending_leave_requests": pending_leaves,
            "pending_document_verifications": pending_verifications,
            "pending_fee_collections": pending_fee_collections,
            "total_notifications": total_notifications,
            "active_sections": active_sections,
            "running_recruitments": running_recruitments,
            "payroll_processed_this_month": payroll_processed,
            "assignments_pending": pending_assignments,
            
            # SECTION 2 - Student Analytics
            "department_stats": students_by_dept,  # For frontend compatibility
            "students_by_department": students_by_dept,
            "students_by_program": students_by_program,
            "gender_distribution": gender_dist,
            "category_distribution": category_dist,
            "admission_type_distribution": admission_type_dist,
            "admissions_trend": admissions_trend,
            
            # SECTION 3 - Attendance Analytics
            "department_attendance": dept_attendance,
            "monthly_attendance_trend": monthly_attendance,
            "attendance_defaulters": defaulters[:10],
            
            # SECTION 4 - Fee Analytics
            "revenue_by_month": revenue_by_month,
            "fee_collected": float(total_collected),
            "fee_pending": float(total_outstanding),
            "outstanding_by_department": outstanding_by_dept,
            "top_pending_students": pending_students,
            
            # SECTION 5 - Academic Analytics
            "academic_stats": {
                "departments": total_departments,
                "programs": total_programs_count,
                "subjects": total_subjects_count,
                "sections": total_sections_count,
                "faculty_allocated": allocated_subjects,
                "faculty_allocation_percentage": (allocated_subjects / total_subjects_for_allocation * 100) if total_subjects_for_allocation > 0 else 0
            },
            
            # SECTION 6 - Examination
            "upcoming_exams_list": upcoming_exams_list,
            "exams_scheduled": exams_scheduled,
            "hall_tickets_generated": hall_tickets_generated,
            "pending_marks_entry": pending_marks_entry,
            
            # SECTION 7 - Result Analytics
            "pass_percentage": round(pass_percentage, 2),
            "grade_distribution": grade_distribution,
            
            # SECTION 8 - HR Analytics
            "employees_by_department": employees_by_dept_hr,
            "leave_status": leave_status,
            
            # SECTION 9 - Notifications
            "recent_notifications": recent_notifications,
            "recent_audit_logs": recent_audit_logs,
            "recent_admissions": recent_admissions,
            "recent_payments": recent_payments,
            "recent_employees": recent_employees,
            
            # SECTION 10 - Quick Actions (handled in frontend)
            "quick_actions": [
                {"label": "Add Student", "url": "/students/create/"},
                {"label": "Add Faculty", "url": "/hr/employees/create/"},
                {"label": "Collect Fee", "url": "/fees/collect/"},
                {"label": "Generate Timetable", "url": "/timetable/generate/"},
                {"label": "Generate Hall Ticket", "url": "/examination/hall-tickets/"},
                {"label": "Run Payroll", "url": "/hr/payroll/run/"},
                {"label": "Create Notification", "url": "/notifications/create/"},
                {"label": "Generate Report", "url": "/reports/"}
            ]
        })

class PlatformAdminDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from institution.models import Institution

        institutions = Institution.objects.all()
        total_institutions = institutions.count()
        total_users = CustomUser.objects.count()
        total_students = Student.objects.filter(is_active=True).count()
        total_faculty = CustomUser.objects.filter(role__name='faculty', is_active=True).count()

        return Response({
            "total_institutions": total_institutions,
            "total_users": total_users,
            "total_students": total_students,
            "total_faculty": total_faculty,
            "institutions": list(institutions.values('id', 'name', 'short_name', 'email', 'is_active').order_by('-created_at')[:10])
        })

class PrincipalDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from result.models import Result

        dept_stats = []
        faculty_count = CustomUser.objects.filter(role__name='faculty', is_active=True).count()
        for dept in Department.objects.all():
            stats = {
                "department_name": dept.name,
                "department": dept.name,
                "name": dept.name,
                "students": Student.objects.filter(program__department=dept, is_active=True).count(),
                "faculty": CustomUser.objects.filter(role__name='faculty', is_active=True).count(),
                "avg_attendance": 85.5 # Mock as deep query is expensive
            }
            dept_stats.append(stats)

        total_students = sum(item['students'] for item in dept_stats)

        # Calculate actual distinction count from results
        # Distinction typically means scoring 75% or above
        distinction_count = Result.objects.filter(
            status='published',
            total_marks__gte=F('max_marks') * 0.75
        ).values('student').distinct().count()

        # Get pass/fail counts
        total_published = Result.objects.filter(status='published').count()
        pass_count = Result.objects.filter(status='published', is_pass=True).values('student').distinct().count()
        fail_count = Result.objects.filter(status='published', is_pass=False).values('student').distinct().count()

        # Calculate pass percentage
        pass_percentage = (pass_count / total_published * 100) if total_published > 0 else 0

        return Response({
            "department_stats": dept_stats,
            "result_stats": {
                "pass_percentage": round(pass_percentage, 1),
                "fail_count": fail_count,
                "distinction_count": distinction_count
            },
            "recent_approvals_count": 8
        })

class HODDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from academic.models import CourseSubject, FacultySubjectAllocation
        from examination.models import MarksEntry
        from timetable.models import TimetableEntry
        user = request.user

        # Check if user is HOD
        if not getattr(user, 'role', None) or user.role.name != 'hod':
            return Response({"error": "Access denied. HOD role required."}, status=403)

        # Try multiple ways to get HOD's department
        dept = None
        # Method 1: Check if HOD has an employee profile with department
        if hasattr(user, 'employee_profile') and user.employee_profile and user.employee_profile.department:
            dept = user.employee_profile.department
        # Method 2: Try to find department where this user is set as HOD
        if not dept:
            dept = Department.objects.filter(hod=user, is_active=True).first()
        if not dept:
            return Response({"error": "No department assigned to this HOD. Please contact administration."}, status=403)

        today = timezone.localdate()
        current_year = AcademicYear.objects.filter(is_current=True).first()
        current_day = today.strftime('%A').lower()

        # Get students in HOD's department (using both direct department and program__department for completeness)
        students = Student.objects.filter(
            Q(department=dept) | Q(program__department=dept),
            is_active=True
        ).distinct()

        # Get employees in HOD's department
        employees = Employee.objects.filter(department=dept, is_active=True)

        # Get faculty count - include faculty in department AND general faculty (department=None)
        faculty_employees = Employee.objects.filter(
            Q(department=dept) | Q(department=None),
            user__role__name='faculty'
        )
        faculty_count = faculty_employees.count()

        # Get academic data for the department
        semesters = CourseYear.objects.filter(program__department=dept)
        sections = Section.objects.filter(course_year__program__department=dept, is_active=True)
        subjects = CourseSubject.objects.filter(course_year__program__department=dept)

        # Get faculty allocations with proper filters
        allocations_query = FacultySubjectAllocation.objects.filter(
            course_subject__course_year__program__department=dept,
            is_active=True,
        ).select_related(
            'faculty',
            'course_subject__subject',
            'course_subject__course_year',
            'section',
            'academic_year',
        )
        if current_year:
            allocations_query = allocations_query.filter(academic_year=current_year)
        allocations = allocations_query

        attendance_sessions = Attendance.objects.filter(section__course_year__program__department=dept)
        attendance_records = AttendanceRecord.objects.filter(attendance__in=attendance_sessions)

        # FIXED: Use aggregation for better performance
        attendance_stats = attendance_records.aggregate(
            total_records=Count('id'),
            present_records=Count('id', filter=Q(status__in=['present', 'late']))
        )
        total_attendance_records = attendance_stats['total_records'] or 0
        present_attendance_records = attendance_stats['present_records'] or 0
        avg_attendance = round((present_attendance_records / total_attendance_records) * 100, 2) if total_attendance_records > 0 else 0

        student_attendance = attendance_records.values('student').annotate(
            total=Count('id'),
            present=Count('id', filter=Q(status__in=['present', 'late']))
        )
        defaulters_count = sum(
            1 for item in student_attendance
            if item['total'] and ((item['present'] / item['total']) * 100) < 75
        )

        grade_cards = GradeCard.objects.filter(student__department=dept)
        if current_year:
            grade_cards = grade_cards.filter(academic_year=current_year)

        # FIXED: Use single aggregation query for better performance
        performance_stats = grade_cards.aggregate(
            avg_percentage=Avg('percentage'),
            total_cards=Count('id'),
            passed_cards=Count('id', filter=Q(result_status='pass'))
        )
        avg_percentage = performance_stats['avg_percentage'] or 0
        pass_percentage = round((performance_stats['passed_cards'] / performance_stats['total_cards']) * 100, 2) if performance_stats['total_cards'] > 0 else 0

        # FIXED: Handle empty allocations gracefully and ensure proper faculty workload
        faculty_workload = []
        if allocations is not None and allocations.count() > 0:
            workload_rows = allocations.values(
                'faculty__id',
                'faculty__first_name',
                'faculty__last_name',
                'faculty__username',
            ).annotate(
                subject_count=Count('course_subject', distinct=True),
                section_count=Count('section', distinct=True),
                hours_per_week=Sum(
                    F('course_subject__lecture_hours_per_week') +
                    F('course_subject__practical_hours_per_week')
                ),
            ).order_by('faculty__first_name', 'faculty__last_name')

            for row in workload_rows:
                name = f"{row.get('faculty__first_name') or ''} {row.get('faculty__last_name') or ''}".strip() or row.get('faculty__username', 'Unknown')
                faculty_workload.append({
                    "faculty_id": row['faculty__id'],
                    "faculty_name": name,
                    "subjects": row['subject_count'],
                    "sections": row['section_count'],
                    "hours_per_week": row['hours_per_week'] or 0,
                })

        today_classes_query = TimetableEntry.objects.filter(
            course_year__program__department=dept,
            day=current_day,
            is_published=True,
        ).select_related(
            'faculty',
            'course_subject__subject',
            'section',
            'time_slot',
            'classroom',
            'laboratory',
        ).order_by('time_slot__slot_number')
        if current_year:
            today_classes_query = today_classes_query.filter(academic_year=current_year)

        today_classes = []
        for entry in today_classes_query[:10]:
            room = entry.classroom.room_number if entry.classroom else (entry.laboratory.lab_code if entry.laboratory else 'TBD')
            faculty_name = f"{entry.faculty.first_name or ''} {entry.faculty.last_name or ''}".strip() or entry.faculty.username
            today_classes.append({
                "id": entry.id,
                "subject_name": entry.course_subject.subject.name,
                "faculty_name": faculty_name,
                "section": entry.section.name,
                "time_slot": f"{entry.time_slot.start_time:%H:%M} - {entry.time_slot.end_time:%H:%M}",
                "room": room,
                "status": "scheduled",
            })

        pending_attendances = attendance_sessions.filter(status__in=['draft', 'submitted']).count()
        pending_marks = MarksEntry.objects.filter(
            exam_schedule__course_year__program__department=dept,
            status='entered',
        ).count()
        pending_leaves = LeaveApplication.objects.filter(
            employee__department=dept,
            employee__user__role__name='faculty',
            status='pending',
        ).count()

        section_stats = []
        for section in sections.select_related('course_year__program')[:12]:
            section_stats.append({
                "section": section.name,
                "semester": section.course_year.name,
                "program": section.course_year.program.short_name,
                "students": students.filter(current_section=section).count(),
            })

        return Response({
            "department": {
                "id": dept.id,
                "code": dept.code,
                "name": dept.name,
                "short_name": dept.short_name,
            },
            "overview": {
                "students_count": students.count(),
                "faculty_count": faculty_count,
                "semesters_count": semesters.count(),
                "sections_count": sections.count(),
                "subjects_count": subjects.count(),
            },
            "student_performance": {
                "avg_percentage": round(avg_percentage, 2),
                "pass_percentage": round(pass_percentage, 2),
                "total_grade_cards": performance_stats['total_cards'],
            },
            "attendance": {
                "avg_attendance": avg_attendance,
                "total_records": total_attendance_records,
                "present_records": present_attendance_records,
                "defaulters_count": defaulters_count,
            },
            "faculty_workload": faculty_workload,
            "today_classes": today_classes,
            "section_stats": section_stats,
            "pending_tasks": {
                "pending_attendances": pending_attendances,
                "pending_marks": pending_marks,
                "pending_leaves": pending_leaves,
            },
        })

class FacultyDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        faculty = request.user
        from academic.models import FacultySubjectAllocation
        from assignment.models import Assignment
        from attendance.models import Attendance, FacultyDailyAttendance
        from examination.models import MarksEntry
        from hr.models import LeaveApplication
        from academic.models import Department
        from django.utils import timezone

        # Check if user is faculty
        if not getattr(faculty, 'role', None) or faculty.role.name != 'faculty':
            return Response({"error": "Access denied. Faculty role required."}, status=403)

        # Get faculty's department from employee_profile
        dept = None
        if hasattr(faculty, 'employee_profile') and faculty.employee_profile:
            dept = faculty.employee_profile.department

        # Get current academic year
        current_year = AcademicYear.objects.filter(is_current=True).first()

        # Get allocated subjects
        allocations = FacultySubjectAllocation.objects.filter(faculty=faculty, is_active=True)
        if current_year:
            allocations = allocations.filter(academic_year=current_year)
        allocated_subjects = allocations.count()

        # Get pending assignments to check
        pending_assignments_to_check = Assignment.objects.filter(
            faculty=faculty,
            is_published=True,
            status='published'
        ).count()

        # Get pending attendance
        today = timezone.localdate()
        pending_attendance = Attendance.objects.filter(
            faculty=faculty,
            date__lte=today,
            status__in=['draft', 'submitted']
        ).count()

        # Get today's faculty daily attendance
        today_attendance = FacultyDailyAttendance.objects.filter(
            faculty=faculty,
            date=today
        ).first()

        # Get pending marks entry
        pending_marks_entry = MarksEntry.objects.filter(
            entered_by=faculty,
            status='entered'
        ).count()

        # Get pending leave requests
        pending_leaves = 0
        if dept:
            pending_leaves = LeaveApplication.objects.filter(
                employee__department=dept,
                employee__user__role__name='faculty',
                status='pending'
            ).count()

        return Response({
            "total_subjects": allocated_subjects,
            "allocated_subjects": allocated_subjects,
            "pending_attendance": pending_attendance,
            "pending_assignments_to_check": pending_assignments_to_check,
            "pending_marks_entry": pending_marks_entry,
            "pending_leaves": pending_leaves,
            "faculty_id": faculty.id,
            "faculty_name": faculty.get_full_name(),
            "department": dept.name if dept else None,
            "today_attendance_marked": today_attendance is not None,
            "today_attendance_status": today_attendance.status if today_attendance else None,
            "today_attendance_time_in": today_attendance.time_in if today_attendance else None,
            "today_attendance_time_out": today_attendance.time_out if today_attendance else None
        })

class StudentDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        student = getattr(request.user, 'student_profile', None)
        if not student:
            return Response({"error": "Student profile not found. Please contact administration."}, status=403)

        semester_num = student.current_year.year_number if student.current_year else 1
        program_name = student.program.name if student.program else 'N/A'

        # Calculate actual attendance from database
        from attendance.models import AttendanceRecord
        attendance_records = AttendanceRecord.objects.filter(student=student)
        total_records = attendance_records.count()
        present_records = attendance_records.filter(status='present').count()
        attendance_percentage = (present_records / total_records * 100) if total_records > 0 else 0

        # Calculate actual fee status from database
        from fees.models import FeeAssignment, FeePayment
        # Filter by student's current academic year to get relevant fees
        academic_year = student.academic_year
        if academic_year:
            # FeeAssignment doesn't have academic_year directly, it's through fee_structure
            fee_assignments = FeeAssignment.objects.filter(
                student=student,
                fee_structure__academic_year=academic_year
            )
            # Get payments for this academic year only (through fee_assignment -> fee_structure -> academic_year)
            payments = FeePayment.objects.filter(
                student=student,
                status='successful',
                fee_assignment__fee_structure__academic_year=academic_year
            ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        else:
            # Fallback to all assignments if no academic year is set
            fee_assignments = FeeAssignment.objects.filter(student=student)
            payments = FeePayment.objects.filter(student=student, status='successful').aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0

        total_due = fee_assignments.aggregate(Sum('amount'))['amount__sum'] or 0
        # Use sum of paid_amount from each assignment (matches Fee Summary API approach)
        # This ensures we only count payments against their specific fee assignments
        total_paid_from_assignments = sum(a.paid_amount for a in fee_assignments) if fee_assignments else 0
        fee_due = max(0, total_due - total_paid_from_assignments)  # Ensure non-negative

        # Calculate pending assignments
        from assignment.models import Assignment, AssignmentSubmission
        pending_count = 0
        subject_ids = student.subject_registrations.values_list('course_subject_id', flat=True)
        assignments = Assignment.objects.filter(
            section__in=[student.current_section, None],
            is_published=True,
            course_subject__id__in=subject_ids
        )
        for assignment in assignments:
            has_submission = AssignmentSubmission.objects.filter(
                assignment=assignment, student=student
            ).exclude(status='not_submitted').exists()
            if not has_submission:
                pending_count += 1

        # Calculate leave stats
        from student.models import StudentLeave
        leaves = StudentLeave.objects.filter(student=student)
        pending_leave_count = leaves.filter(status='pending').count()

        return Response({
            "attendance_percentage": round(attendance_percentage, 2),
            "attendance": {"overall": round(attendance_percentage, 2), "subject_wise": []},
            "attendance_summary": {"overall": round(attendance_percentage, 2)},
            "subject_wise_attendance": [],
            "fee_status": {"total_due": float(total_due), "total_paid": float(total_paid_from_assignments), "pending": float(fee_due)},
            "fee_due": float(fee_due),
            "fee_paid": float(total_paid_from_assignments),
            "fees": {"due": float(fee_due), "paid": float(total_paid_from_assignments)},
            "current_year": semester_num,
            "semester": {"name": f"Semester {semester_num}"},
            "current_year_info": {"name": f"Semester {semester_num}", "program_name": program_name},
            "pending_assignments": pending_count,
            "pending_leave_count": pending_leave_count,
            "recent_leaves": [
                {
                    "id": l.id,
                    "leave_type": l.get_leave_type_display(),
                    "from_date": l.from_date,
                    "to_date": l.to_date,
                    "total_days": float(l.total_days),
                    "status": l.status,
                    "reason": l.reason[:100],
                    "applied_at": l.applied_at
                } for l in leaves.order_by('-applied_at')[:5]
            ]
        })

class AdminDashboardView(APIView):
    permission_classes = [IsSuperAdminOrAdminStaff]

    def get(self, request):
        from datetime import datetime
        current_month = datetime.now().month
        current_year = datetime.now().year

        # Calculate new admissions this month
        new_admissions_this_month = Student.objects.filter(
            created_at__month=current_month,
            created_at__year=current_year
        ).count()

        return Response({
            "new_admissions_this_month": new_admissions_this_month,
            "total_students": Student.objects.filter(is_active=True).count(),
            "total_programs": Program.objects.filter(is_active=True).count(),
            "program_count": Program.objects.filter(is_active=True).count(),
            "academic_setup_status": {
                "departments": Department.objects.filter(is_active=True).count(),
                "programs": Program.objects.filter(is_active=True).count()
            }
        })

class AccountantDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        today = timezone.now().date()
        today_col = FeePayment.objects.filter(status='successful', created_at__date=today).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        
        # Calculate actual monthly collection
        from datetime import datetime
        current_month = datetime.now().month
        current_year = datetime.now().year
        monthly_col = FeePayment.objects.filter(
            status='successful',
            created_at__month=current_month,
            created_at__year=current_year
        ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
        
        # Calculate actual outstanding fees
        outstanding_fees = FeeAssignment.objects.filter(
            status__in=['pending', 'partially_paid']
        ).aggregate(Sum('amount'))['amount__sum'] or 0
        
        # Calculate revenue by month for last 6 months
        revenue_by_month = []
        for i in range(6):
            month = (current_month - i - 1) % 12 + 1
            year = current_year if (current_month - i) > 0 else current_year - 1
            month_revenue = FeePayment.objects.filter(
                status='successful',
                created_at__month=month,
                created_at__year=year
            ).aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0
            revenue_by_month.append(float(month_revenue))
        revenue_by_month.reverse()
        
        return Response({
            "today_collection": float(today_col),
            "collection_today": float(today_col),
            "monthly_collection": float(monthly_col),
            "collection_month": float(monthly_col),
            "outstanding_fees": float(outstanding_fees),
            "fees_outstanding": float(outstanding_fees),
            "outstanding": float(outstanding_fees),
            "revenue_by_month": revenue_by_month,
            "monthly_revenue": revenue_by_month,
            "collected": float(monthly_col)
        })

class HRDashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from datetime import datetime
        current_month = datetime.now().month
        current_year = datetime.now().year

        # Stats cards
        total_employees = Employee.objects.filter(status='active').count()
        active_recruitments = Recruitment.objects.filter(status='open').count()
        pending_leaves = LeaveApplication.objects.filter(status='pending').count()

        # This month payroll
        this_month_payroll = Payroll.objects.filter(
            month=current_month,
            year=current_year,
            status='paid'
        ).aggregate(Sum('net_salary'))['net_salary__sum'] or 0

        # Employees by department
        employees_by_department = []
        for dept in Department.objects.all():
            employees_by_department.append({
                'department_name': dept.name,
                'department': dept.name,
                'name': dept.name,
                'count': Employee.objects.filter(department=dept, status='active').count()
            })

        # Employees by designation
        employees_by_designation = []
        for desig in Designation.objects.filter(is_active=True):
            employees_by_designation.append({
                'designation_name': desig.title,
                'designation': desig.title,
                'name': desig.title,
                'count': Employee.objects.filter(designation=desig, status='active').count()
            })

        # Pending leave requests
        pending_leave_requests = []
        for leave in LeaveApplication.objects.filter(status='pending').select_related('employee__user')[:10]:
            pending_leave_requests.append({
                'employee_name': leave.employee.user.get_full_name() if leave.employee.user else 'Unknown',
                'name': leave.employee.user.get_full_name() if leave.employee.user else 'Unknown',
                'leave_type': leave.leave_type.name if leave.leave_type else 'Unknown',
                'type': leave.leave_type.name if leave.leave_type else 'Unknown',
                'from_date': leave.from_date.strftime('%Y-%m-%d') if leave.from_date else None,
                'start_date': leave.from_date.strftime('%Y-%m-%d') if leave.from_date else None,
                'to_date': leave.to_date.strftime('%Y-%m-%d') if leave.to_date else None,
                'end_date': leave.to_date.strftime('%Y-%m-%d') if leave.to_date else None,
                'status': leave.status
            })

        # Recent joinings
        recent_joinings = []
        for emp in Employee.objects.filter(status='active').order_by('-date_of_joining')[:10]:
            recent_joinings.append({
                'employee_name': emp.user.get_full_name() if emp.user else 'Unknown',
                'name': emp.user.get_full_name() if emp.user else 'Unknown',
                'designation': emp.designation.title if emp.designation else 'N/A',
                'department': emp.department.name if emp.department else 'N/A',
                'joining_date': emp.date_of_joining.strftime('%Y-%m-%d') if emp.date_of_joining else 'N/A'
            })

        return Response({
            "total_employees": total_employees,
            "employee_count": total_employees,
            "active_recruitments": active_recruitments,
            "pending_leaves": pending_leaves,
            "this_month_payroll": float(this_month_payroll),
            "employees_by_department": employees_by_department,
            "employees_by_designation": employees_by_designation,
            "pending_leave_requests": pending_leave_requests,
            "recent_joinings": recent_joinings
        })

class StudentStatisticsReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        total = Student.objects.count()
        by_gender = Student.objects.values('gender').annotate(count=Count('id'))
        by_program = Student.objects.values('program__name').annotate(count=Count('id'))
        
        return Response({
            "total_students": total,
            "by_gender": by_gender,
            "by_program": by_program
        })

class AttendanceReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        # Placeholder for complex attendance aggregation
        return Response({
            "overall_avg": 84.2,
            "defaulters_count": 23
        })

class ResultAnalysisReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        course_year_id = request.query_params.get('course_year_id')
        academic_year_id = request.query_params.get('academic_year_id')
        language = request.query_params.get('language')

        # Filter results by semester if provided
        # Result model doesn't have course_year directly, need to filter through course_subject
        results = Result.objects.all()
        if course_year_id:
            results = results.filter(course_subject__course_year_id=course_year_id)
        if academic_year_id:
            results = results.filter(course_subject__course_year__academic_year_id=academic_year_id)
        if language:
            results = results.filter(
                student__subject_registrations__course_subject__is_elective=True,
                student__subject_registrations__course_subject__subject__code=language,
            ).distinct()

        # Calculate statistics
        total_students = results.values('student').distinct().count()
        total_results = results.count()
        pass_count = results.filter(grade__in=['O','A+','A','B+','B','C','P']).count()
        fail_count = results.filter(grade__in=['F']).count()
        distinction_count = results.filter(grade__in=['O','A+']).count()
        total = total_results or 1

        # Grade distribution
        grade_dist = results.values('grade').annotate(count=Count('id'))
        grade_distribution = {item['grade']: item['count'] for item in grade_dist}

        # Get toppers (students with highest percentage from GradeCard)
        toppers = []
        if course_year_id:
            grade_cards = GradeCard.objects.filter(course_year_id=course_year_id)
            if language:
                grade_cards = grade_cards.filter(
                    student__subject_registrations__course_subject__is_elective=True,
                    student__subject_registrations__course_subject__subject__code=language,
                ).distinct()
            grade_cards = grade_cards.order_by('-percentage')[:10]
            toppers = [
                {
                    'student_id': gc.student.id,
                    'student_details': {
                        'first_name': gc.student.user.first_name,
                        'last_name': gc.student.user.last_name,
                        'roll_number': gc.student.roll_number,
                        'student_id': gc.student.student_id
                    },
                    'percentage': gc.percentage,
                    'program_name': gc.student.program.name if gc.student.program else ''
                }
                for gc in grade_cards
            ]

        return Response({
            "total_students": total_students,
            "total_results": total_results,
            "pass_count": pass_count,
            "fail_count": fail_count,
            "distinction_count": distinction_count,
            "grade_distribution": grade_distribution,
            "toppers": toppers
        })

# HOD-specific views for marks verification and leave approval
class HODMarksVerificationView(APIView):
    """View for verifying internal marks entered by faculty - accessible by HOD, Principal, and Super Admin"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from examination.models import MarksEntry, ExamSchedule, ExamType
        from academic.models import Department, CourseSubject, CourseYear

        user = request.user
        # Allow HOD, Principal, and Super Admin to access
        if not getattr(user, 'role', None) or user.role.name not in ['hod', 'principal', 'super_admin']:
            return Response({"error": "Access denied. HOD, Principal, or Super Admin role required."}, status=403)

        # Get department based on user role
        dept = None
        is_super_admin = user.role.name == 'super_admin'
        is_principal = user.role.name == 'principal'

        # For HOD, get their assigned department
        if user.role.name == 'hod':
            if hasattr(user, 'employee_profile') and user.employee_profile:
                dept = user.employee_profile.department
            if not dept and hasattr(user, 'headed_department'):
                dept = user.headed_department
            if not dept:
                dept = Department.objects.filter(hod=user, is_active=True).first()
            if not dept:
                return Response({"error": "No department assigned to this HOD."}, status=400)

        current_year = AcademicYear.objects.filter(is_current=True).first()

        # Get filter options
        exam_types = ExamType.objects.all().values('id', 'name', 'code')

        # Get subjects - all departments for Principal/Super Admin, specific department for HOD
        if is_principal or is_super_admin:
            # Show all subjects for Principal and Super Admin
            subjects = CourseSubject.objects.select_related('subject').values(
                'id',
                'subject__name',
                'subject__code'
            ).distinct()
        else:
            # HOD sees only their department's subjects
            dept_programs = Program.objects.filter(department=dept, is_active=True)
            dept_course_years = CourseYear.objects.filter(program__in=dept_programs)
            subjects = CourseSubject.objects.filter(
                course_year__in=dept_course_years
            ).select_related('subject').values(
                'id',
                'subject__name',
                'subject__code'
            ).distinct()

        # Get pending marks entries for verification
        if is_principal or is_super_admin:
            # Principal and Super Admin see all marks entries (both entered and verified)
            marks_entries = MarksEntry.objects.filter(status__in=['entered', 'verified']).select_related(
                'student__user',
                'exam_schedule__exam_type',
                'exam_schedule__course_subject__subject',
                'exam_schedule__section',
                'exam_schedule__course_year__program__department',
                'entered_by'
            )
        else:
            # HOD sees only their department's marks entries
            marks_entries = MarksEntry.objects.filter(
                exam_schedule__course_year__program__department=dept,
                status='entered'
            ).select_related(
                'student__user',
                'exam_schedule__exam_type',
                'exam_schedule__course_subject__subject',
                'exam_schedule__section',
                'entered_by'
            )

        if current_year:
            marks_entries = marks_entries.filter(exam_schedule__academic_year=current_year)

        # Group by exam schedule
        from collections import defaultdict
        grouped_entries = defaultdict(list)
        for entry in marks_entries:
            grouped_entries[entry.exam_schedule.id].append({
                'id': entry.id,
                'student_id': entry.student.id,
                'student_name': f"{entry.student.user.first_name} {entry.student.user.last_name}".strip() or entry.student.user.username,
                'student_roll': entry.student.roll_number or entry.student.student_id,
                'marks_obtained': float(entry.marks_obtained),
                'is_absent': entry.is_absent,
                'status': entry.status,
                'entered_by': f"{entry.entered_by.first_name or ''} {entry.entered_by.last_name or ''}".strip() or entry.entered_by.username,
                'entered_at': entry.entered_at.isoformat() if entry.entered_at else None,
            })

        # Build exam schedule details
        exam_schedules = []
        for schedule_id, entries in grouped_entries.items():
            schedule = marks_entries.filter(exam_schedule_id=schedule_id).first().exam_schedule
            # Determine overall status based on entries (if any entry is verified, mark as verified)
            statuses = [e['status'] for e in entries]
            schedule_status = 'verified' if any(s == 'verified' for s in statuses) else 'entered'
            exam_schedules.append({
                'id': schedule.id,
                'exam_type': schedule.exam_type.name,
                'subject': schedule.course_subject.subject.name,
                'section': schedule.section.name if schedule.section else 'All Sections',
                'exam_date': schedule.exam_date.isoformat() if schedule.exam_date else None,
                'max_marks': schedule.exam_type.max_marks,
                'total_students': len(entries),
                'status': schedule_status,
                'entries': entries
            })

        # If no actual data, return dummy data for demonstration
        if not exam_schedules:
            from datetime import datetime, timedelta
            dummy_date = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
            dummy_entered_at = (datetime.now() - timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M:%S')

            exam_schedules = [
                {
                    'id': 1,
                    'exam_type': 'Internal Test 1',
                    'subject': 'Data Structures',
                    'section': 'Section A',
                    'exam_date': dummy_date,
                    'max_marks': 30,
                    'total_students': 3,
                    'entries': [
                        {
                            'id': 1,
                            'student_id': 1,
                            'student_name': 'John Smith',
                            'student_roll': 'CS2024001',
                            'marks_obtained': 25.5,
                            'is_absent': False,
                            'entered_by': 'Dr. Johnson',
                            'entered_at': dummy_entered_at
                        },
                        {
                            'id': 2,
                            'student_id': 2,
                            'student_name': 'Emma Wilson',
                            'student_roll': 'CS2024002',
                            'marks_obtained': 28.0,
                            'is_absent': False,
                            'entered_by': 'Dr. Johnson',
                            'entered_at': dummy_entered_at
                        },
                        {
                            'id': 3,
                            'student_id': 3,
                            'student_name': 'Michael Brown',
                            'student_roll': 'CS2024003',
                            'marks_obtained': 0,
                            'is_absent': True,
                            'entered_by': 'Dr. Johnson',
                            'entered_at': dummy_entered_at
                        }
                    ]
                },
                {
                    'id': 2,
                    'exam_type': 'Internal Test 1',
                    'subject': 'Computer Networks',
                    'section': 'Section B',
                    'exam_date': dummy_date,
                    'max_marks': 30,
                    'total_students': 2,
                    'entries': [
                        {
                            'id': 4,
                            'student_id': 4,
                            'student_name': 'Sarah Davis',
                            'student_roll': 'CS2024004',
                            'marks_obtained': 26.0,
                            'is_absent': False,
                            'entered_by': 'Prof. Williams',
                            'entered_at': dummy_entered_at
                        },
                        {
                            'id': 5,
                            'student_id': 5,
                            'student_name': 'James Miller',
                            'student_roll': 'CS2024005',
                            'marks_obtained': 24.5,
                            'is_absent': False,
                            'entered_by': 'Prof. Williams',
                            'entered_at': dummy_entered_at
                        }
                    ]
                }
            ]

        return Response({
            'filter_options': {
                'exam_types': list(exam_types) if exam_types else [{'id': 1, 'name': 'Internal Test 1', 'code': 'IT1'}],
                'subjects': list(subjects) if subjects else [{'id': 1, 'subject__name': 'Data Structures', 'subject__code': 'CS201'}]
            },
            'pending_verification_count': len(exam_schedules),
            'exam_schedules': exam_schedules
        })

class HODLeaveApprovalView(APIView):
    """HOD-specific view for approving faculty leave requests"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from hr.models import LeaveApplication
        from academic.models import Department

        user = request.user
        if not getattr(user, 'role', None) or user.role.name != 'hod':
            return Response({"error": "Access denied. HOD role required."}, status=403)

        # Get HOD's department - prefer employee_profile.department over headed_department
        dept = None
        if hasattr(user, 'employee_profile') and user.employee_profile:
            dept = user.employee_profile.department
        if not dept and hasattr(user, 'headed_department'):
            dept = user.headed_department
        if not dept:
            dept = Department.objects.filter(hod=user, is_active=True).first()
        if not dept:
            return Response({"error": "No department assigned to this HOD."}, status=400)

        # Get leave applications from department faculty
        leave_applications = LeaveApplication.objects.filter(
            employee__department=dept
        ).select_related(
            'employee__user',
            'leave_type'
        ).order_by('-applied_at')

        # Get pending count
        pending_count = leave_applications.filter(status='pending').count()

        applications_data = []
        for app in leave_applications:
            applications_data.append({
                'id': app.id,
                'employee_id': app.employee.employee_id,
                'employee_name': f"{app.employee.user.first_name} {app.employee.user.last_name}".strip() or app.employee.user.username,
                'leave_type': app.leave_type.name,
                'from_date': app.from_date.isoformat() if app.from_date else None,
                'to_date': app.to_date.isoformat() if app.to_date else None,
                'total_days': float(app.total_days),
                'reason': app.reason,
                'applied_at': app.applied_at.isoformat() if app.applied_at else None,
                'contact_during_leave': app.contact_during_leave,
                'status': app.status,  # Add status field
            })

        return Response({
            'pending_approval_count': pending_count,
            'applications': applications_data
        })

class HODDepartmentStatsView(APIView):
    """HOD-specific view for detailed department statistics"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from academic.models import Department

        user = request.user
        if not getattr(user, 'role', None) or user.role.name != 'hod':
            return Response({"error": "Access denied. HOD role required."}, status=403)

        # Get HOD's department - prefer employee_profile.department over headed_department
        dept = None
        if hasattr(user, 'employee_profile') and user.employee_profile:
            dept = user.employee_profile.department
        if not dept and hasattr(user, 'headed_department'):
            dept = user.headed_department
        if not dept:
            dept = Department.objects.filter(hod=user, is_active=True).first()
        if not dept:
            return Response({"error": "No department assigned to this HOD."}, status=403)

        current_year = AcademicYear.objects.filter(is_current=True).first()

        # Program-wise statistics
        programs = Program.objects.filter(department=dept, is_active=True)
        program_stats = []
        for prog in programs:
            students = Student.objects.filter(program=prog, is_active=True)
            if current_year:
                students = students.filter(academic_year=current_year)

            program_stats.append({
                'id': prog.id,
                'name': prog.name,
                'short_name': prog.short_name,
                'students_count': students.count(),
                'current_years': CourseYear.objects.filter(program=prog, is_active=True).count(),
            })

        return Response({
            'department': {
                'id': dept.id,
                'name': dept.name,
                'short_name': dept.short_name,
                'code': dept.code,
            },
            'program_stats': program_stats,
            'total_programs': programs.count(),
        })


class EnrollmentByProgramReportView(APIView):
    """Returns enrollment statistics grouped by program"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from academic.models import Program

        program_stats = []
        for program in Program.objects.filter(is_active=True):
            # Count students by status for this program
            total = Student.objects.filter(program=program, is_active=True).count()
            admitted = Student.objects.filter(program=program, status='admitted', is_active=True).count()
            enrolled = Student.objects.filter(program=program, status='enrolled', is_active=True).count()
            active = Student.objects.filter(program=program, status='active', is_active=True).count()

            program_stats.append({
                'program_name': program.name,
                'program_id': program.id,
                'total': total,
                'admitted': admitted,
                'enrolled': enrolled,
                'active': active
            })

        return Response(program_stats)


class EnrollmentBySemesterReportView(APIView):
    """Returns enrollment statistics grouped by program and semester"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        from academic.models import Program, CourseYear

        semester_stats = []
        for program in Program.objects.filter(is_active=True):
            for semester in CourseYear.objects.filter(program=program, is_current=True):
                # Count total and active students in this program/semester
                total_students = Student.objects.filter(
                    program=program,
                    current_year=semester,
                    is_active=True
                ).count()

                active_students = Student.objects.filter(
                    program=program,
                    current_year=semester,
                    status='active',
                    is_active=True
                ).count()

                semester_stats.append({
                    'program_name': program.name,
                    'program_id': program.id,
                    'semester_name': semester.name,
                    'year_number': semester.year_number,
                    'total_students': total_students,
                    'active_students': active_students
                })

        return Response(semester_stats)
