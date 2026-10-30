import threading

from django.db import transaction
from django.test import SimpleTestCase, TestCase

from utils.messages import (
    inr, fee_pending_message, timetable_text, exam_schedule_message,
    attendance_month_message, exam_marks_message,
)


class RunParallelTests(SimpleTestCase):
    """``run_parallel`` must be a safe, ordered, best-effort fan-out."""

    def test_runs_jobs_in_order(self):
        from utils.notify import run_parallel

        results = run_parallel(None, [lambda i=i: i * 2 for i in range(4)], max_workers=4)
        self.assertEqual(results, [0, 2, 4, 6])

    def test_failing_job_yields_none_without_stopping_others(self):
        from utils.notify import run_parallel

        def boom():
            raise RuntimeError('boom')

        results = run_parallel(None, [lambda: 1, boom, lambda: 3], max_workers=3)
        self.assertEqual(results, [1, None, 3])

    def test_single_job_runs_inline(self):
        from utils.notify import run_parallel

        seen = []
        run_parallel(None, [lambda: seen.append(threading.get_ident())])
        self.assertEqual(seen, [threading.get_ident()])

    def test_empty_jobs(self):
        from utils.notify import run_parallel

        self.assertEqual(run_parallel(None, []), [])


class RunParallelAtomicTests(TestCase):
    def test_runs_inline_inside_atomic_block(self):
        """Inside a transaction the jobs must share the caller's thread (a
        worker connection could not see uncommitted rows)."""
        from utils.notify import run_parallel

        caller = threading.get_ident()
        with transaction.atomic():
            results = run_parallel(None, [lambda: threading.get_ident() for _ in range(3)])
        self.assertEqual(results, [caller, caller, caller])


class InrFormattingTests(SimpleTestCase):
    def test_small_amounts(self):
        self.assertEqual(inr(0), '₹0')
        self.assertEqual(inr(500), '₹500')
        self.assertEqual(inr(999), '₹999')

    def test_thousands_grouping(self):
        self.assertEqual(inr(25000), '₹25,000')
        self.assertEqual(inr(100000), '₹1,00,000')
        self.assertEqual(inr(12345678), '₹1,23,45,678')

    def test_decimals_are_rounded(self):
        self.assertEqual(inr(1500.6), '₹1,501')

    def test_negative_amounts_are_grouped(self):
        self.assertEqual(inr(-25000), '₹25,000')

    def test_non_numeric_falls_back(self):
        self.assertEqual(inr('N/A'), '₹N/A')


class FeePendingMessageTests(SimpleTestCase):
    def test_lists_items_and_total(self):
        message = fee_pending_message(
            'Asha',
            [('Tuition', 20000), ('Transport', 5000)],
            25000,
        )
        self.assertIn('Asha, you have pending fees:', message)
        self.assertIn('- Tuition: ₹20,000', message)
        self.assertIn('- Transport: ₹5,000', message)
        self.assertIn('Total outstanding: ₹25,000', message)

    def test_truncated_flag_adds_more(self):
        message = fee_pending_message('Asha', [('Tuition', 1000)], 1000, truncated=True)
        self.assertIn('(and more)', message)

    def test_missing_name_falls_back(self):
        message = fee_pending_message(None, [], 0)
        self.assertIn('Student, you have pending fees:', message)


class TimetableTextTests(SimpleTestCase):
    def test_empty_entries(self):
        self.assertIn('has not been published yet', timetable_text('PCMB-Section A', []))

    def test_groups_and_sorts_slots(self):
        entries = [
            {'day': 'Monday', 'start_time': '11:00', 'end_time': '12:00',
             'subject': 'Maths', 'faculty': 'Mr X', 'room': 'R1'},
            {'day': 'Monday', 'start_time': '09:00', 'end_time': '10:00',
             'subject': 'Physics', 'faculty': 'Ms Y', 'room': 'R2'},
        ]
        message = timetable_text('PCMB-Section A', entries)
        self.assertIn('Timetable: PCMB-Section A', message)
        self.assertNotIn('Timetable for PCMB-Section A', message)
        self.assertIn('Monday', message)
        # Physics (09:00) must appear before Maths (11:00)
        self.assertLess(message.index('Physics'), message.index('Maths'))
        self.assertIn('09:00 - 10:00  Physics — Ms Y, R2', message)

    def test_days_follow_monday_to_friday_order(self):
        entries = [
            {'day': 'Thursday', 'start_time': '09:00', 'end_time': '10:00', 'subject': 'Biology'},
            {'day': 'Monday', 'start_time': '09:00', 'end_time': '10:00', 'subject': 'Physics'},
            {'day': 'Wednesday', 'start_time': '09:00', 'end_time': '10:00', 'subject': 'Maths'},
            {'day': 'Friday', 'start_time': '09:00', 'end_time': '10:00', 'subject': 'Chemistry'},
            {'day': 'Tuesday', 'start_time': '09:00', 'end_time': '10:00', 'subject': 'English'},
        ]
        message = timetable_text('PCMB-Section A', entries)
        positions = [message.index(day) for day in
                     ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday')]
        self.assertEqual(positions, sorted(positions))

    def test_optional_link_line(self):
        entries = [{'day': 'Monday', 'start_time': '09:00', 'end_time': '10:00',
                    'subject': 'Physics'}]
        without = timetable_text('PCMB-Section A', entries)
        self.assertNotIn('View full timetable', without)
        with_link = timetable_text(
            'PCMB-Section A', entries, url='https://erp.example.com/timetable/view/')
        self.assertIn('View full timetable: https://erp.example.com/timetable/view/', with_link)


class ExamScheduleMessageTests(SimpleTestCase):
    def test_full_message(self):
        message = exam_schedule_message(
            'Physics', 'Midterm', '2026-10-01', '09:00', end_time='12:00',
            venue='R101, Main', section_label='PCMB-Year 1-Section A',
        )
        self.assertIn('Exam Schedule: Physics', message)
        self.assertIn('Exam type: Midterm', message)
        self.assertIn('Date: 2026-10-01', message)
        self.assertIn('Time: 09:00 - 12:00', message)
        self.assertIn('Venue: R101, Main', message)
        self.assertIn('Section: PCMB-Year 1-Section A', message)

    def test_optional_fields_are_omitted(self):
        message = exam_schedule_message('Physics', None, '2026-10-01', '09:00')
        self.assertNotIn('Exam type:', message)
        self.assertNotIn('Venue:', message)
        self.assertIn('Time: 09:00', message)


class AttendanceMonthMessageTests(SimpleTestCase):
    def test_includes_percentage_and_counts(self):
        message = attendance_month_message(
            'Asha', 'September', 2025,
            {'percentage': 87.5, 'total_classes': 40, 'present': 35, 'absent': 5, 'leave': 0},
        )
        self.assertIn('Asha, your attendance for September 2025:', message)
        self.assertIn('Attendance: 87.5%', message)
        self.assertIn('Classes held: 40, Attended: 35', message)
        self.assertIn('Absent: 5', message)

    def test_handles_bad_percentage(self):
        message = attendance_month_message('Asha', 'September', 2025, {'percentage': None})
        self.assertIn('Attendance: 0.0%', message)


class ExamMarksMessageTests(SimpleTestCase):
    def test_marks_with_percentage(self):
        message = exam_marks_message('Asha', 'Physics', 'Midterm', 80, max_marks=100, status='Pass')
        self.assertIn('your marks for Physics (Midterm) have been published.', message)
        self.assertIn('Marks: 80/100 (80.0%)', message)
        self.assertIn('Status: Pass', message)

    def test_absent_student(self):
        message = exam_marks_message('Asha', 'Physics', 'Midterm', None, is_absent=True)
        self.assertIn('Result: Absent', message)

    def test_missing_marks(self):
        message = exam_marks_message('Asha', 'Physics', 'Midterm', None)
        self.assertIn('Marks: Not scored', message)
