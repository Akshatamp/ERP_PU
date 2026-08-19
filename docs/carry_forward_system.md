# Student Subject Carry-Forward System

## Overview
This feature automatically carries forward failed subjects from one academic year to the next, allowing students to retake subjects they failed in their previous year.

## How It Works

1. **Automatic Detection**: When a student fails a subject (status='failed' or 'withdrew'), the system tracks this
2. **Carry-Forward Process**: Failed subjects are automatically registered for the student in the next academic year
3. **Tracking**: Each carry-forward registration is marked with `is_carry_forward=True` and linked to the original failed registration

## Database Changes

### StudentSubjectRegistration Model Updates
- **Added Fields**:
  - `academic_year`: Links registration to specific academic year (nullable for backward compatibility)
  - `is_carry_forward`: Boolean flag for carry-forward subjects
  - `original_registration`: FK to original failed registration
  - `carry_forward_reason`: Reason (failed/withdrew)

- **Updated Constraints**:
  - Changed unique constraint from `(student, course_subject)` to `(student, course_subject, academic_year)`
  - This allows students to retake subjects in different academic years

## Usage

### 1. Management Command (CLI)

```bash
# Dry run to see what would be carried forward
python manage.py carry_forward_failed_subjects --dry-run

# Process all students with failed subjects
python manage.py carry_forward_failed_subjects

# Process specific academic year
python manage.py carry_forward_failed_subjects --academic-year "2025-26"
```

### 2. API Endpoint

```bash
# Get carry-forward status for all students
GET /api/student/student-subject-registrations/carry-forward/

# Get carry-forward status for specific student
GET /api/student/student-subject-registrations/carry-forward/?student_id=STU001

# Process carry-forward for specific student
POST /api/student/student-subject-registrations/carry-forward/
{
  "student_id": "STU001",
  "academic_year_id": 1,
  "dry_run": false
}

# Process carry-forward for all students
POST /api/student/student-subject-registrations/carry-forward/
{
  "dry_run": false
}
```

### 3. Service Integration

```python
from student.services import CarryForwardService

# Process individual student
results = CarryForwardService.carry_forward_all_failed_subjects(student, academic_year, dry_run=False)

# Process all students
results = CarryForwardService.process_all_students(academic_year, dry_run=False)
```

## Integration Points

### When to Trigger Carry-Forward

1. **Student Promotion**: When students are promoted from 1st year to 2nd year
2. **Academic Year Start**: At the beginning of a new academic year
3. **Manual Trigger**: Admin can trigger via API or management command

### Example Integration in Student Promotion Logic

```python
def promote_students_to_next_year():
    """Example function showing integration"""
    from student.services import CarryForwardService
    from academic.models import AcademicYear

    # Get current academic year
    current_year = AcademicYear.objects.filter(is_current=True).first()

    # Process carry-forward for all students
    results = CarryForwardService.process_all_students(current_year, dry_run=False)

    print(f"Carried forward {results['total_carried_forward']} subjects "
          f"for {results['total_students']} students")
```

## API Response Examples

### GET Carry-Forward Status (All Students)
```json
{
  "total_students_with_failures": 5,
  "students": [
    {
      "student_id": "STU001",
      "student_name": "John Doe",
      "current_year": "2nd Year",
      "academic_year": "2026-2027",
      "failed_count": 2
    }
  ]
}
```

### POST Carry-Forward (Specific Student)
```json
{
  "student": "STU001",
  "academic_year": "2026-2027",
  "dry_run": false,
  "results": {
    "carried_forward": 2,
    "skipped": 0,
    "failed": 0,
    "details": [
      {
        "subject": "Mathematics",
        "status": "carried_forward",
        "failed_in_year": "2025-26"
      },
      {
        "subject": "Physics",
        "status": "carried_forward",
        "failed_in_year": "2025-26"
      }
    ]
  }
}
```

## Features

### ✅ Automatic Carry-Forward
- Identifies all failed/withdrawn subjects
- Automatically registers students for failed subjects in new academic year
- Prevents duplicate registrations

### ✅ Tracking & Auditing
- Links carry-forward subjects to original failed registration
- Tracks reason for carry-forward (failed/withdrew)
- Maintains history of subject attempts

### ✅ Flexible Processing
- Process individual students or all students at once
- Dry-run mode to preview changes
- Academic year specification

### ✅ API Access
- RESTful API for integration with other systems
- Permission-based access (Super Admin, HOD, Admin Staff)
- Comprehensive error handling

## Benefits

1. **Student Success**: Ensures students can retake failed subjects without manual intervention
2. **Administrative Efficiency**: Automates what would otherwise be manual subject registration
3. **Data Integrity**: Maintains proper tracking of subject attempts across academic years
4. **Audit Trail**: Complete history of subject registrations and carry-forwards

## Permissions

- **Super Admin**: Full access to carry-forward operations
- **HOD**: Can view and process carry-forward for their department
- **Admin Staff**: Full access to carry-forward operations
- **Students**: Read-only access to their own carry-forward status

## Error Handling

The system handles various error scenarios:
- Subject no longer available (skipped)
- Already registered in current year (skipped)
- Invalid academic year (error returned)
- Database errors (logged and reported)

## Migration Notes

If you're upgrading from an older version, the migration `0007_add_carry_forward_fields.py` will:
- Add new fields to StudentSubjectRegistration
- Update unique constraints
- Create indexes for better query performance
- Set all existing registrations' academic_year to NULL (can be backfilled if needed)