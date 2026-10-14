import 'package:campusos/features/attendance/data/attendance_repository.dart';
import 'package:campusos/features/attendance/presentation/student_attendance_screen.dart';
import 'package:campusos/features/auth/presentation/auth_controller.dart';
import 'package:campusos/shared/models/user.dart';
import 'package:campusos/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

class _FakeAttendanceRepository extends AttendanceRepository {
  _FakeAttendanceRepository() : super(Dio(BaseOptions()));

  @override
  Future<StudentAttendanceSummary> studentSummary({
    int? studentId,
    DateTime? from,
    DateTime? to,
  }) async => const StudentAttendanceSummary(
    studentId: 'STU100',
    studentName: 'Test Student',
    subjects: [],
    overallPercentage: 80,
  );

  @override
  Future<List<DailySummaryRow>> dailySummary({
    required DateTime date,
    int? sectionId,
    int? programId,
    int? academicYearId,
  }) async => [
    const DailySummaryRow(
      studentId: 'STU100',
      rollNumber: '100',
      name: 'Test Student',
      sectionName: 'Year 1',
      programName: 'Science',
      dailyStatus: 'present',
      overallPercentage: 80,
    ),
  ];

  @override
  Future<Map<DateTime, String>> monthWise({
    required int studentIdPk,
    required int month,
    required int year,
  }) async => {
    DateTime(year, month, 1): 'present',
    DateTime(year, month, 2): 'absent',
    DateTime(year, month, 3): 'medical_leave',
  };
}

void main() {
  testWidgets(
    'student attendance shows subject-wise card and daily/monthly summary',
    (tester) async {
      final user = AppUser(
        id: 1,
        roleSlug: 'student',
        studentProfile: const StudentProfile(id: 7),
      );

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            authUserProvider.overrideWith((ref) => user),
            attendanceRepositoryProvider.overrideWithValue(
              _FakeAttendanceRepository(),
            ),
          ],
          child: MaterialApp(
            theme: AppTheme.light(AppColorTheme.blue),
            home: const StudentAttendanceScreen(),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(tester.takeException(), isNull);
      expect(find.text('Month-wise calendar'), findsNothing);
      expect(find.text('Attendance (subject-wise)'), findsOneWidget);
      expect(find.text('Daily attendance summary'), findsOneWidget);
      expect(find.text('Overall attendance'), findsNothing);

      // Daily tab is selected by default.
      expect(find.text('Daily'), findsOneWidget);
      expect(find.text('Your status'), findsNothing);
      expect(find.text('Test Student'), findsWidgets);

      // Switch to Monthly.
      await tester.tap(find.text('Monthly'));
      await tester.pumpAndSettle();

      expect(find.text('My attendance'), findsWidgets);
      expect(find.text('Medical'), findsOneWidget);
      expect(find.text('Not marked'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}