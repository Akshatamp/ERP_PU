from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear,
    SubjectMaster, CourseSubject, Section
)
from student.models import Student
from .models import Assignment, AssignmentSubmission


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class SuperAdminEvaluateSubmissionTests(TestCase):
    """Super admin must be able to evaluate and enter assignment marks."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(
            name='super_admin', display_name='Super Admin', hierarchy_level=1
        )
        self.faculty_role = Role.objects.create(
            name='faculty', display_name='Faculty', hierarchy_level=4
        )
        self.student_role = Role.objects.create(
            name='student', display_name='Student', hierarchy_level=8
        )

        self.super_admin = CustomUser.objects.create(
            username='super', email='super@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.faculty = CustomUser.objects.create(
            username='fac', email='fac@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro', last_name='F'
        )
        student_user = CustomUser.objects.create(
            username='stud', email='stud@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Dent'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='BCA', name='Computer Applications', short_name='BCA')
        self.program = Program.objects.create(
            department=self.department, code='BCA', name='BCA', short_name='BCA'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )
        self.section = Section.objects.create(
            course_year=self.course_year, name='A', institution=self.institution
        )
        subject_master = SubjectMaster.objects.create(code='MATH', name='Mathematics')
        self.course_subject = CourseSubject.objects.create(
            course_year=self.course_year, subject=subject_master, is_elective=False
        )

        self.assignment = Assignment.objects.create(
            title='Unit 1 Homework',
            description='Solve all problems',
            course_subject=self.course_subject,
            section=self.section,
            faculty=self.faculty,
            academic_year=self.academic_year,
            assignment_type='homework',
            max_marks=50,
            due_date='2026-08-10T23:59:00Z',
            is_published=True,
            status='published',
            institution=self.institution
        )

        self.student = Student.objects.create(
            user=student_user, student_id='BCA270001',
            department=self.department, program=self.program,
            current_year=self.course_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female',
            academic_year=self.academic_year, institution=self.institution
        )

        self.submission = AssignmentSubmission.objects.create(
            assignment=self.assignment,
            student=self.student,
            submission_text='My answers',
            status='submitted',
            submitted_at='2026-08-09T10:00:00Z',
            institution=self.institution
        )

    def test_super_admin_can_evaluate_submission(self):
        client = auth_client(self.super_admin)
        response = client.post(
            f'/api/assignment/assignment-submissions/{self.submission.id}/evaluate/',
            {'marks': 42, 'feedback': 'Good work'},
            format='json'
        )

        self.assertEqual(response.status_code, 200, response.data)

        self.submission.refresh_from_db()
        self.assertEqual(str(self.submission.status), 'evaluated')
        self.assertEqual(float(self.submission.marks), 42)
        self.assertEqual(self.submission.feedback, 'Good work')
        self.assertEqual(self.submission.evaluated_by, self.super_admin)
        self.assertIsNotNone(self.submission.evaluated_at)

    def test_super_admin_can_edit_existing_evaluation(self):
        self.submission.marks = 30
        self.submission.status = 'evaluated'
        self.submission.save()

        client = auth_client(self.super_admin)
        response = client.post(
            f'/api/assignment/assignment-submissions/{self.submission.id}/evaluate/',
            {'marks': 45, 'feedback': 'Revised after recheck'},
            format='json'
        )

        self.assertEqual(response.status_code, 200, response.data)

        self.submission.refresh_from_db()
        self.assertEqual(float(self.submission.marks), 45)
        self.assertEqual(self.submission.feedback, 'Revised after recheck')

    def test_super_admin_can_bulk_evaluate(self):
        client = auth_client(self.super_admin)
        response = client.post(
            '/api/assignment/assignment-submissions/bulk-evaluate/',
            {'evaluations': [
                {'submission_id': self.submission.id, 'marks': 40, 'feedback': 'Bulk ok'}
            ]},
            format='json'
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['evaluated'], 1)
        self.assertEqual(response.data['skipped'], 0)

        self.submission.refresh_from_db()
        self.assertEqual(str(self.submission.status), 'evaluated')
        self.assertEqual(float(self.submission.marks), 40)

    def test_super_admin_can_view_submissions_for_any_assignment(self):
        client = auth_client(self.super_admin)
        response = client.get(
            f'/api/assignment/assignment-submissions/?assignment={self.assignment.id}'
        )

        self.assertEqual(response.status_code, 200, response.data)
        results = response.data['results'] if isinstance(response.data, dict) else response.data
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['id'], self.submission.id)

    def test_evaluation_rejects_marks_above_max(self):
        client = auth_client(self.super_admin)
        response = client.post(
            f'/api/assignment/assignment-submissions/{self.submission.id}/evaluate/',
            {'marks': 60, 'feedback': 'Too high'},
            format='json'
        )

        self.assertEqual(response.status_code, 400, response.data)


class AssignmentCreateAcademicYearFallbackTests(TestCase):
    """POST /api/assignment/assignments/ must derive academic_year when omitted."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College 2', short_name='TC2')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(
            name='super_admin', display_name='Super Admin', hierarchy_level=1
        )
        self.admin = CustomUser.objects.create(
            username='admin', email='admin@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Ad', last_name='Min'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='PUC', name='Pre University', short_name='PUC')
        self.program = Program.objects.create(
            department=self.department, code='SCIENCE', name='Science', short_name='SCI'
        )
        subject_master = SubjectMaster.objects.create(code='PHY', name='Physics')

        # Course year WITH an academic year linked
        self.course_year_linked = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year
        )
        self.course_subject_linked = CourseSubject.objects.create(
            course_year=self.course_year_linked, subject=subject_master, is_elective=False
        )

        # Course year WITHOUT an academic year linked (nullable column)
        self.course_year_orphan = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
            academic_year=None
        )
        self.course_subject_orphan = CourseSubject.objects.create(
            course_year=self.course_year_orphan, subject=subject_master, is_elective=False
        )

    def _payload(self, course_subject_id):
        return {
            'title': 'Chapter 1 Exercises',
            'description': 'Solve all exercises from chapter one.',
            'course_subject': course_subject_id,
            'assignment_type': 'homework',
            'max_marks': 20,
            'due_date': '2027-01-15T23:59:00Z',
        }

    def test_academic_year_derived_from_course_subject(self):
        client = auth_client(self.admin)
        response = client.post(
            '/api/assignment/assignments/',
            self._payload(self.course_subject_linked.id),
            format='json'
        )

        self.assertEqual(response.status_code, 201, response.data)
        assignment = Assignment.objects.get(id=response.data['id'])
        self.assertEqual(assignment.academic_year, self.academic_year)

    def test_academic_year_falls_back_to_current_when_course_year_unlinked(self):
        client = auth_client(self.admin)
        response = client.post(
            '/api/assignment/assignments/',
            self._payload(self.course_subject_orphan.id),
            format='json'
        )

        self.assertEqual(response.status_code, 201, response.data)
        assignment = Assignment.objects.get(id=response.data['id'])
        self.assertEqual(assignment.academic_year, self.academic_year)
