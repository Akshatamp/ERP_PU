/// Live smoke test: replays every student-side data call the app makes
/// against a running backend, using the exact production code paths.
///
/// Skipped by default. Run against the local server with:
///   flutter test test/live_student_test.dart --dart-define=LIVE_TEST=true
///   --dart-define=LIVE_USER=student1 --dart-define=LIVE_PASS=THE_PASSWORD
library;

import 'package:campusos/core/files/file_service.dart';
import 'package:campusos/features/academic/data/academic_repository.dart';
import 'package:campusos/features/assignments/data/assignment_repository.dart';
import 'package:campusos/features/attendance/data/attendance_repository.dart';
import 'package:campusos/features/exams/data/exam_repository.dart';
import 'package:campusos/features/fees/data/fee_repository.dart';
import 'package:campusos/features/hr/data/hr_repository.dart';
import 'package:campusos/features/materials/data/material_repository.dart';
import 'package:campusos/features/notifications/data/notification_repository.dart';
import 'package:campusos/features/timetable/data/timetable_repository.dart';
import 'package:campusos/shared/models/user.dart';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

const _live = bool.fromEnvironment('LIVE_TEST');
const _baseUrl = String.fromEnvironment(
  'LIVE_BASE_URL',
  defaultValue: 'http://127.0.0.1:8000/api',
);
const _user = String.fromEnvironment('LIVE_USER', defaultValue: 'student1');
const _pass = String.fromEnvironment('LIVE_PASS');

void main() {
  final dio = Dio(
    BaseOptions(
      baseUrl: _baseUrl,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 30),
      headers: {'Accept': 'application/json'},
    ),
  );
  late AppUser user;

  setUpAll(() async {
    if (!_live) return;
    final res = await dio.post('/auth/login/', data: {
      'email': _user,
      'password': _pass,
    });
    dio.options.headers['Authorization'] = 'Bearer ${res.data['access']}';
    final me = await dio.get('/auth/me/');
    user = AppUser.fromJson(Map<String, dynamic>.from(me.data['user']));
  });

  group('live student pages', () {
    test('me -> AppUser with student profile', () {
      expect(user.role, AppRole.student);
      expect(user.studentProfile, isNotNull);
    }, skip: !_live);

    test('academic years', () async {
      expect(await AcademicRepository(dio).academicYears(), isNotEmpty);
    }, skip: !_live);

    test('timetable for student section', () async {
      final sp = user.studentProfile!;
      final days = await TimetableRepository(dio).forStudent(
        sectionId: sp.currentSectionId ?? 0,
        academicYearId: sp.academicYearId ?? 0,
      );
      expect(days, isA<List<TimetableDay>>());
    }, skip: !_live);

    test('attendance summary + month calendar', () async {
      final repo = AttendanceRepository(dio);
      final summary = await repo.studentSummary();
      expect(summary.overallPercentage, greaterThanOrEqualTo(0));
      final now = DateTime.now();
      final month = await repo.monthWise(
        studentIdPk: user.studentProfile!.id,
        month: now.month,
        year: now.year,
      );
      expect(month, isA<Map<DateTime, String>>());
    }, skip: !_live);

    test('my assignments + exam schedules', () async {
      final repo = AssignmentRepository(dio, FileService(dio));
      expect(await repo.myAssignments(), isA<List<AssignmentItem>>());
      expect(await repo.examSchedules(), isA<List<ExamScheduleItem>>());
    }, skip: !_live);

    test('hall tickets, marks, grade card', () async {
      final repo = ExamRepository(dio);
      expect(await repo.hallTickets(), isA<List<HallTicketItem>>());
      expect(await repo.marks(), isA<List<MarksEntryItem>>());
      expect(
        await repo.gradeCard(user.studentProfile!.id),
        anyOf(isNull, isA<GradeCard>()),
      );
    }, skip: !_live);

    test('study materials', () async {
      expect(
        await MaterialRepository(dio, FileService(dio)).listForStudent(),
        isA<List<StudyMaterialItem>>(),
      );
    }, skip: !_live);

    test('fee summary (amount_paid > 0 per payment)', () async {
      final summary = await FeeRepository(dio, FileService(dio)).summary();
      expect(summary.totalPaid, greaterThanOrEqualTo(0));
      for (final p in summary.payments) {
        expect(p.amount, greaterThan(0));
      }
    }, skip: !_live);

    test('student leaves + HR balances', () async {
      final repo = HrRepository(dio);
      expect(await repo.myStudentLeaves(), isA<List<StudentLeaveItem>>());
      expect(await repo.leaveBalance(), isA<List<LeaveBalanceRow>>());
    }, skip: !_live);

    test('my subjects + elective selection', () async {
      final repo = AcademicRepository(dio);
      expect(await repo.mySubjects(), isA<List<MySubjectRow>>());
      expect(
        await repo.electiveSelection(),
        anyOf(isNull, isA<ElectiveSelection>()),
      );
    }, skip: !_live);

    test('notifications list + unread count', () async {
      final repo = NotificationRepository(dio, FileService(dio));
      expect(await repo.unreadCount(), greaterThanOrEqualTo(0));
      expect((await repo.list(page: 1)).items, isA<List<NotificationItem>>());
    }, skip: !_live);
  });
}
