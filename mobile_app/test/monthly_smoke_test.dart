import 'package:campusos/features/academic/data/academic_repository.dart';
import 'package:campusos/features/attendance/data/attendance_repository.dart';
import 'package:campusos/features/attendance/presentation/daily_summary_screen.dart';
import 'package:campusos/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

MonthlyReport _report() {
  final byDate = <String, String>{};
  for (var d = 1; d <= 31; d++) {
    byDate['2026-01-${d.toString().padLeft(2, '0')}'] = 'not_marked';
  }
  byDate['2026-01-05'] = 'present';
  byDate['2026-01-12'] = 'absent';
  byDate['2026-01-19'] = 'leave';
  byDate['2026-01-26'] = 'medical_leave';
  byDate['2026-01-27'] = 'late';
  return MonthlyReport(
    year: 2026,
    month: 1,
    monthName: 'January',
    days: List.generate(31, (i) => i + 1),
    rows: List.generate(7, (i) {
      return MonthlyReportRow(
        id: i + 1,
        studentId: 'DB1000$i',
        rollNumber: 'DB1000$i',
        name: 'Student $i Name Here',
        sectionName: 'DB-Year 2-Section B',
        programName: 'DBMS',
        byDate: Map.of(byDate),
        totalClasses: 5,
        present: 1,
        absent: 1,
        leave: 1,
        percentage: 20.0,
      );
    }),
  );
}

class _FakeRepo extends AttendanceRepository {
  _FakeRepo() : super(Dio(BaseOptions()));

  @override
  Future<List<DailySummaryRow>> dailySummary({
    required DateTime date,
    int? sectionId,
    int? programId,
    int? academicYearId,
  }) async => [];

  @override
  Future<MonthlyReport> monthlyReport({
    required int month,
    required int year,
    int? sectionId,
    int? programId,
    int? academicYearId,
  }) async => _report();
}

void main() {
  testWidgets('monthly view renders a full 31-day grid without exceptions', (
    tester,
  ) async {
    final sections = [
      const AllocatedSection(
        id: 82,
        name: 'B',
        courseYearName: 'Year 2',
        programName: 'DBMS',
        programId: 32,
        academicYearId: 20,
      ),
    ];
    final years = [
      const AcademicYear(id: 20, year: '2026-2027', isCurrent: true),
    ];

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          allocatedSectionsProvider.overrideWith((ref) async => sections),
          academicYearsProvider.overrideWith((ref) async => years),
          attendanceRepositoryProvider.overrideWithValue(_FakeRepo()),
        ],
        child: MaterialApp(
          theme: AppTheme.light(AppColorTheme.blue),
          home: const DailySummaryScreen(),
        ),
      ),
    );
    await tester.pumpAndSettle(const Duration(milliseconds: 50));
    expect(tester.takeException(), isNull);

    // Switch to Monthly.
    await tester.tap(find.text('Monthly'));
    await tester.pumpAndSettle(const Duration(milliseconds: 50));
    expect(tester.takeException(), isNull);

    // Scroll the horizontal grid to the last day column.
    final grid = find.byType(SingleChildScrollView);
    expect(grid, findsWidgets);
  });
}
