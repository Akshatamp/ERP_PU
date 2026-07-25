import os
from django.core.management.base import BaseCommand

class Command(BaseCommand):
    help = 'Generate User Manual and Testing Guide'

    def handle(self, *args, **kwargs):
        docs_dir = 'docs'
        if not os.path.exists(docs_dir):
            os.makedirs(docs_dir)

        manual_path = os.path.join(docs_dir, 'USER_MANUAL.md')
        guide_path = os.path.join(docs_dir, 'TESTING_GUIDE.md')

        self.stdout.write("Generating USER_MANUAL.md...")
        with open(manual_path, 'w') as f:
            f.write(self.get_user_manual())

        self.stdout.write("Generating TESTING_GUIDE.md...")
        with open(guide_path, 'w') as f:
            f.write(self.get_testing_guide())

        self.stdout.write(self.style.SUCCESS(f"Documentation generated successfully in {docs_dir}/"))

    def get_user_manual(self):
        return """# Haegl CampusOS Management System — User Manual

## 1. System Overview
The Haegl CampusOS is a comprehensive, modular management system designed to automate academic, administrative, financial, and personnel workflows.

- **Access**: The system is accessible via REST API. 
- **API Documentation**: Detailed interactive documentation is available via Swagger UI at `/api/docs/`.
- **Authentication**: Access is secured using JWT (JSON Web Token). Every request must include the `Authorization: Bearer <token>` header.

## 2. Getting Started
- **Login**: Send a `POST` request to `/api/auth/login/` with your `email` and `password`. The response will contain an `access` and `refresh` token.
- **Using Swagger**: 
    1. Open Swagger UI at `http://127.0.0.1:8000/api/docs/`.
    2. Click the green "Authorize" button.
    3. Enter `Bearer <your_access_token>` and click Authorize.
- **Password Management**: Update your credentials via `/api/auth/change-password/`.
- **Logout**: Invalidate your current session via `/api/auth/logout/`.

## 3. Role-Based Access Guide

### 3.1 Super Admin Manual
The Super Admin has absolute control over the system configuration and data.
- **Dashboard**: `GET /api/dashboard/super-admin/`. Overview of students, faculty, revenue, and admissions.
- **Academic Setup**: Manage `Academic Years`, `Degree Levels`, `Departments`, `Programs`, `Course Semesters`, and `Sections`.
- **Subject Lifecycle**: Configure the global `Subject Master` and map them to semesters via `Course Subjects`.
- **User Management**: Bulk create or manage users across all roles.
- **RBAC**: Configure granular module-level permissions for any role.
- **Audit Logs**: Monitor entire system activity via `/api/audit-logs/`.

### 3.2 Principal Manual
Focuses on oversight and high-level approvals.
- **Dashboard**: `GET /api/dashboard/principal/`. Performance trends and attendance analytics.
- **Approvals**: Final authority for `Results`, `Student Promotions`, and `HOD Leave Applications`.
- **Reporting**: Full access to all strategic reports and audit logs.

### 3.3 Head of Department (HOD) Manual
Manages department-specific academic and administrative tasks.
- **Academic Planning**: Allocate faculty to subjects and manage the departmental timetable.
- **Verification**: Verify attendance sessions, marks entries, and result drafts before principal approval.
- **HR Management**: Primary approver for Departmental Faculty leaves.

### 3.4 Faculty Manual
Handles the core teaching and evaluation workflow.
- **Daily Tasks**: View the assigned timetable and mark attendance for sessions.
- **Evaluation**: Create and publish assignments, grade student submissions, and enter examination marks.
- **Leave**: Apply for leaves and track balance.

### 3.5 Student Manual
The primary end-user of academic services.
- **Academics**: View personal timetable, track attendance percentage, and download study materials.
- **Assessment**: View scheduled exams, download hall tickets, and view published grade cards.
- **Finance**: Check fee status and pending balances.

### 3.6 Admin (Admin Staff) Manual
Handles the student lifecycle from admission to documentation.
- **Admissions**: Register new students and manage enrollment records.
- **Documents**: Upload and verify required student documentation (Photos, Marksheets, etc.).
- **Promotions**: Execute student promotion logic once results are approved.

### 3.7 Accountant Manual
Manages the institutional finances.
- **Fee Setup**: Configure fee components and batch-assign structures to student groups.
- **Collection**: Record student payments (Online/Cash/UPI) and issue receipts.
- **Scholarships**: Manage and apply concessions to student records.
- **Reporting**: Access daily collection reports and revenue trends.

### 3.8 HR Manager Manual
Manages staff, recruitment, and payroll.
- **Personnel**: Manage employee profiles and professional records.
- **Recruitment**: Post job openings and manage candidate statuses.
- **Payroll**: Perform monthly payroll generation, process salary disbursements, and generate payslips with automated LOP (Loss of Pay) deductions.

## 4. Common Workflows

### 4.1 Complete Academic Setup Workflow
1. Create `Academic Year`.
2. Configure `Degree Levels` (UG, PG).
3. Create `Departments` (CSE, ECE).
4. Define `Programs` (B.Tech, M.Tech).
5. Create `Course Semesters` for each program.
6. Map `Sections` to semesters.
7. Define `Subject Master` (Physics, Data Structures).
8. Use `Course Subject Mapping` to assign subjects to semesters.
9. Perform `Faculty Subject Allocation`.
10. Generate the `Timetable`.

### 4.2 Admission Workflow
1. Create `CustomUser` with role 'student'.
2. Create `Student` profile linked to the user.
3. Add `Parent Info`.
4. Create `Student Academic Record`.
5. Perform `Student Subject Registration`.
6. Upload and verify `Documents`.
7. Assign `Fees` using the Fee Assignment module.

### 4.3 Examination & Result Workflow
1. Define `Exam Types`.
2. Create `Exam Schedules`.
3. Students download `Hall Tickets`.
4. Enter marks (Faculty) -> Verify (HOD) -> Approve (Principal).
5. Process `Results` and publish `Grade Cards`.

## 5. API Error Handling
- **400 Bad Request**: Validation errors.
- **401 Unauthorized**: Missing or invalid JWT.
- **403 Forbidden**: Role does not have permission for this resource.
- **404 Not Found**: Resource ID does not exist.

## 6. Default Login Credentials
- **Super Admin**: `admin@collegeerp.com` / `Admin@12345`
"""

    def get_testing_guide(self):
        return """# Haegl CampusOS — Testing Guide

## 1. Prerequisites
- Python 3.10+
- Django 5.x + DRF
- Run `python manage.py seed_...` for all modules to populate test data.

## 2. Test Cases (Swagger UI)

### 2.1 Authentication
| # | Test Case | Method | Endpoint | Expected Result |
|---|---|---|---|---|
| 1 | Valid Login | POST | `/api/auth/login/` | 200, JWT returned |
| 2 | Invalid Email | POST | `/api/auth/login/` | 401 |
| 3 | Access w/o Token | GET | `/api/auth/me/` | 401 |
| 4 | Change Pwd | POST | `/api/auth/change-password/` | 200 |

### 2.2 Academic & Student Management
- **Department**: Verify HOD can only be assigned to their own department (400 if wrong dept).
- **Timetable**: Attempt to create overlapping entries for the same faculty or classroom (Should fail with 400).
- **Student Registration**: Verify auto-registration of subjects upon enrolling in a semester.

### 2.3 Attendance & Assignments
- **Attendance**: Faculty marks attendance -> Status 'Draft' -> HOD approves -> Balance updated.
- **Assignments**: Student submits file -> Faculty evaluates -> Grade recorded.

### 2.4 Examination & Results
- **Marks Entry**: Faculty enters marks > 100 on a 100-mark paper (Should fail).
- **Grade Calculation**: Verify 95 marks maps to 'O' and 35 marks maps to 'F'.
- **Grade Card**: Verify percentage and overall grade are calculated correctly.

### 2.5 Finance & HR
- **Payment**: Attempt to pay more than the outstanding amount (Should fail).
- **Payroll**: Generate payroll for a month -> Verify LOP deduction if employee has 2 days approved unpaid leave.
- **Leave**: Faculty applies for 15 days CL when balance is 12 (Should fail).

## 3. Curl Command Examples

### Login & Token Retrieval
```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/auth/login/ \\
  -H "Content-Type: application/json" \\
  -d '{"email":"admin@collegeerp.com","password":"Admin@12345"}' | python -c "import sys,json; print(json.load(sys.stdin)['access'])")
```

### Create Department
```bash
curl -X POST http://127.0.0.1:8000/api/academic/departments/ \\
  -H "Authorization: Bearer $TOKEN" \\
  -H "Content-Type: application/json" \\
  -d '{"code":"CS","name":"Computer Science","short_name":"CS"}'
```

## 4. Edge Cases to Test
1. **Duplicate Records**: Double-assigning the same student to the same section.
2. **Permission Leaks**: Student attempting to POST to `/api/fees/fee-structures/` (Should return 403).
3. **Hierarchy**: Faculty attempting to approve their own leave application.

## 5. Performance Test Scenarios
- **Pagination**: Verify `/api/student/students/` loads efficiently with 5000+ records.
- **Bulk Processing**: Measure generation time for 1000+ payroll records in a single batch.

## 6. Data Integrity
- **Cascade**: Deleting a `Section` should protect allocated student records (using `on_delete=PROTECT`).
- **Audit**: Every `POST/PUT/DELETE` must create a corresponding record in `audit_logs`.
"""
