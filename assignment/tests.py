from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role
from academic.models import (
    AcademicYear, Department, Program, CourseYear,
    SubjectMaster, CourseSubject, Section
)
from student.models import Student, StudentAcademicRecord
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


class AssignmentSubmissionDownloadTests(TestCase):
    """GET /api/assignment/assignment-submissions/<pk>/download/ must serve
    the attachment to the assignment's faculty (and admins) only."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Download Test College', short_name='DLT')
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
            username='sup', email='sup@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Super', last_name='Admin'
        )
        self.faculty = CustomUser.objects.create(
            username='facdl', email='facdl@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro', last_name='DL'
        )
        self.other_faculty = CustomUser.objects.create(
            username='otherfac', email='other@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Other', last_name='Faculty'
        )
        student_user = CustomUser.objects.create(
            username='stdl', email='stdl@test.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='DL'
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
            user=student_user, student_id='BCA270002',
            department=self.department, program=self.program,
            current_year=self.course_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='male',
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
        self.submission.attachment.save(
            'answers.pdf',
            SimpleUploadedFile('answers.pdf', b'%PDF-1.4 fake pdf body'),
            save=True,
        )

    def _url(self):
        return f'/api/assignment/assignment-submissions/{self.submission.id}/download/'

    def test_assignment_faculty_can_download_attachment(self):
        client = auth_client(self.faculty)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 200)
        body = b''.join(response.streaming_content)
        self.assertEqual(body, b'%PDF-1.4 fake pdf body')
        self.assertIn(
            'attachment; filename="answers',
            response.headers['Content-Disposition'],
        )

    def test_super_admin_can_download_attachment(self):
        client = auth_client(self.super_admin)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 200, b''.join(response.streaming_content)[:200])

    def test_other_faculty_cannot_download_attachment(self):
        client = auth_client(self.other_faculty)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 403, response.content[:200])

    def test_student_cannot_download_attachment(self):
        client = auth_client(self.student.user)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 403, response.content[:200])

    def test_download_404_when_no_attachment(self):
        self.submission.attachment.delete(save=True)
        client = auth_client(self.faculty)
        response = client.get(self._url())

        self.assertEqual(response.status_code, 404, response.content[:200])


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

        # A second course year tagged to a DIFFERENT (non-current) session:
        # each academic year now hosts its own Year-1/Year-2 rows, so an
        # assignment must follow the course year's own session.
        self.other_academic_year = AcademicYear.objects.create(
            year='2025-26', start_date='2025-06-01', end_date='2026-03-31', is_current=False
        )
        self.course_year_orphan = CourseYear.objects.create(
            program=self.program, year_number=2, name='Year II',
            academic_year=self.other_academic_year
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

    def test_academic_year_derived_from_course_year_session(self):
        client = auth_client(self.admin)
        response = client.post(
            '/api/assignment/assignments/',
            self._payload(self.course_subject_orphan.id),
            format='json'
        )

        self.assertEqual(response.status_code, 201, response.data)
        assignment = Assignment.objects.get(id=response.data['id'])
        self.assertEqual(assignment.academic_year, self.other_academic_year)

from student.models import StudentSubjectRegistration


class ElectiveAssignmentTargetingTests(TestCase):
    """Elective assignments must only be visible/submittable to the students
    who registered for that elective. Core assignments stay visible to all."""

    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Elective College', short_name='EC')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.faculty = CustomUser.objects.create(
            username='ecfac', email='fac@ec.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro', last_name='F'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )
        self.section = Section.objects.create(
            course_year=self.course_year, name='A', institution=self.institution
        )

        english_master = SubjectMaster.objects.create(code='ENG', name='English')
        kannada_master = SubjectMaster.objects.create(code='KAN', name='Kannada')
        hindi_master = SubjectMaster.objects.create(code='HIN', name='Hindi')
        self.english = CourseSubject.objects.create(
            course_year=self.course_year, subject=english_master, is_elective=False
        )
        self.kannada = CourseSubject.objects.create(
            course_year=self.course_year, subject=kannada_master, is_elective=True
        )
        self.hindi = CourseSubject.objects.create(
            course_year=self.course_year, subject=hindi_master, is_elective=True
        )

        def make_student(username, email, sid):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Stu', last_name='Dent'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program, current_year=self.course_year,
                current_section=self.section, academic_year=self.academic_year,
                admission_type='regular', date_of_birth='2008-01-01',
                gender='female', institution=self.institution
            )

        self.kannada_student = make_student('ec_kan', 'kan@ec.com', 'EC9001')
        StudentSubjectRegistration.objects.create(
            student=self.kannada_student, course_subject=self.kannada,
            academic_year=self.academic_year, institution=self.institution
        )

        def make_assignment(course_subject, title):
            return Assignment.objects.create(
                title=title,
                description='Do the exercises',
                course_subject=course_subject,
                section=self.section,
                faculty=self.faculty,
                academic_year=self.academic_year,
                assignment_type='homework',
                max_marks=25,
                due_date='2026-08-20T23:59:00Z',
                is_published=True,
                status='published',
                institution=self.institution
            )

        self.english_assignment = make_assignment(self.english, 'English Homework')
        self.kannada_assignment = make_assignment(self.kannada, 'Kannada Homework')
        self.hindi_assignment = make_assignment(self.hindi, 'Hindi Homework')

    def test_my_assignments_excludes_other_electives(self):
        client = auth_client(self.kannada_student.user)
        response = client.get('/api/assignment/my-assignments/')
        self.assertEqual(response.status_code, 200, response.data)

        ids = {item['id'] for item in response.data}
        self.assertIn(self.english_assignment.id, ids)
        self.assertIn(self.kannada_assignment.id, ids)
        self.assertNotIn(self.hindi_assignment.id, ids)

    def test_submission_blocked_for_unregistered_elective(self):
        client = auth_client(self.kannada_student.user)
        response = client.post(
            '/api/assignment/assignment-submissions/',
            {
                'assignment': self.hindi_assignment.id,
                'submission_text': 'Attempted answers',
            },
            format='json'
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn('elective', str(response.data))

    def test_submission_allowed_for_registered_elective(self):
        client = auth_client(self.kannada_student.user)
        response = client.post(
            '/api/assignment/assignment-submissions/',
            {
                'assignment': self.kannada_assignment.id,
                'submission_text': 'My Kannada answers',
            },
            format='json'
        )
        self.assertEqual(response.status_code, 201, response.data)

    def test_submission_allowed_for_core_subject(self):
        client = auth_client(self.kannada_student.user)
        response = client.post(
            '/api/assignment/assignment-submissions/',
            {
                'assignment': self.english_assignment.id,
                'submission_text': 'My English answers',
            },
            format='json'
        )
        self.assertEqual(response.status_code, 201, response.data)


class StudentAssignmentScopingTests(TestCase):
    """Assignments must reach students whose current_section is NULL.

    The section filter (section IN (current_section, NULL)) hides every
    section-scoped assignment when current_section is NULL; the scope falls
    back to the in-progress academic record and to the course year so those
    students still see published assignments for their year."""
    
    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Scope College', short_name='SC')
        set_current_institution(self.institution)

        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=4)
        self.student_role = Role.objects.create(name='student', hierarchy_level=8)

        self.faculty = CustomUser.objects.create(
            username='scfac', email='fac@sc.com', role=self.faculty_role,
            institution=self.institution, first_name='Pro', last_name='F'
        )

        self.academic_year = AcademicYear.objects.create(
            year='2026-27', start_date='2026-06-01', end_date='2027-03-31', is_current=True
        )
        self.department = Department.objects.create(code='SCI', name='Science', short_name='SCI')
        self.program = Program.objects.create(
            department=self.department, code='PCMB', name='PCMB', short_name='PCMB'
        )
        self.course_year = CourseYear.objects.create(
            program=self.program, year_number=1, name='Year I',
            academic_year=self.academic_year, is_current=True
        )
        self.section_a = Section.objects.create(
            course_year=self.course_year, name='A', institution=self.institution
        )
        self.section_b = Section.objects.create(
            course_year=self.course_year, name='B', institution=self.institution
        )

        subject_master = SubjectMaster.objects.create(code='MATH', name='Mathematics')
        self.course_subject = CourseSubject.objects.create(
            course_year=self.course_year, subject=subject_master, is_elective=False
        )

        def make_assignment(section, title):
            return Assignment.objects.create(
                title=title,
                description='Do the exercises',
                course_subject=self.course_subject,
                section=section,
                faculty=self.faculty,
                academic_year=self.academic_year,
                assignment_type='homework',
                max_marks=25,
                due_date='2026-08-20T23:59:00Z',
                is_published=True,
                status='published',
                institution=self.institution
            )

        self.assignment_a = make_assignment(self.section_a, 'Section A homework')
        self.assignment_b = make_assignment(self.section_b, 'Section B homework')
        self.assignment_year_wide = make_assignment(None, 'Year wide homework')

        def make_student(username, email, sid, section, current_year=True):
            user = CustomUser.objects.create(
                username=username, email=email, role=self.student_role,
                institution=self.institution, first_name='Stu', last_name='Dent'
            )
            return Student.objects.create(
                user=user, student_id=sid, department=self.department,
                program=self.program,
                current_year=self.course_year if current_year else None,
                current_section=section, academic_year=self.academic_year,
                admission_type='regular', date_of_birth='2008-01-01',
                gender='female', institution=self.institution
            )

        self.student_a = make_student('sc_a', 'a@sc.com', 'SC1001', self.section_a)

        # Section-less student: no current_section, no record -> falls back
        # to course-year scope.
        self.student_loose = make_student('sc_loose', 'loose@sc.com', 'SC1002', None)

        # Section-less + year-less student with an in_progress record that
        # carries the missing scope.
        rec_user = CustomUser.objects.create(
            username='sc_rec', email='rec@sc.com', role=self.student_role,
            institution=self.institution, first_name='Stu', last_name='Dent'
        )
        self.student_rec = Student.objects.create(
            user=rec_user, student_id='SC1003', department=self.department,
            program=self.program, current_year=None, current_section=None,
            academic_year=self.academic_year, admission_type='regular',
            date_of_birth='2008-01-01', gender='female', institution=self.institution
        )
        StudentAcademicRecord.objects.create(
            student=self.student_rec, course_year=self.course_year,
            section=self.section_b, academic_year=self.academic_year,
            result_status='in_progress', institution=self.institution
        )

    def _ids(self, data):
        return {item['id'] for item in data}

    def test_my_assignments_sectionless_student_sees_course_year(self):
        client = auth_client(self.student_loose.user)
        response = client.get('/api/assignment/my-assignments/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = self._ids(response.data)
        self.assertIn(self.assignment_a.id, ids)
        self.assertIn(self.assignment_b.id, ids)
        self.assertIn(self.assignment_year_wide.id, ids)

    def test_my_assignments_sectioned_student_isolated_to_own_section(self):
        client = auth_client(self.student_a.user)
        response = client.get('/api/assignment/my-assignments/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = self._ids(response.data)
        self.assertIn(self.assignment_a.id, ids)
        self.assertIn(self.assignment_year_wide.id, ids)
        self.assertNotIn(self.assignment_b.id, ids)

    def test_my_assignments_sectionless_student_uses_in_progress_record(self):
        client = auth_client(self.student_rec.user)
        response = client.get('/api/assignment/my-assignments/')
        self.assertEqual(response.status_code, 200, response.data)
        ids = self._ids(response.data)
        self.assertIn(self.assignment_b.id, ids)
        self.assertIn(self.assignment_year_wide.id, ids)
        self.assertNotIn(self.assignment_a.id, ids)

    def test_assignment_list_student_branch_matches_my_assignments(self):
        client = auth_client(self.student_loose.user)
        response = client.get('/api/assignment/assignments/')
        self.assertEqual(response.status_code, 200, response.data)
        results = response.data['results'] if isinstance(response.data, dict) else response.data
        ids = {r['id'] for r in results}
        self.assertIn(self.assignment_a.id, ids)
        self.assertIn(self.assignment_b.id, ids)
        self.assertIn(self.assignment_year_wide.id, ids)

    def test_assignment_list_student_branch_isolates_sectioned_student(self):
        client = auth_client(self.student_a.user)
        response = client.get('/api/assignment/assignments/')
        self.assertEqual(response.status_code, 200, response.data)
        results = response.data['results'] if isinstance(response.data, dict) else response.data
        ids = {r['id'] for r in results}
        self.assertIn(self.assignment_a.id, ids)
        self.assertNotIn(self.assignment_b.id, ids)
