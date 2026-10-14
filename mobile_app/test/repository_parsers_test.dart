import 'dart:convert';
import 'dart:typed_data';

import 'package:campusos/core/network/api_exception.dart';
import 'package:campusos/core/network/paginated.dart';
import 'package:campusos/features/academic/data/academic_repository.dart';
import 'package:campusos/features/attendance/data/attendance_repository.dart';
import 'package:campusos/features/exams/data/exam_repository.dart';
import 'package:campusos/features/fees/data/fee_repository.dart';
import 'package:campusos/features/hr/data/hr_repository.dart';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('DailySummaryRow.fromJson', () {
    test('reads daily status and overall attendance totals', () {
      final row = DailySummaryRow.fromJson({
        'student_id': 'STU100',
        'roll_number': '100',
        'first_name': 'Test',
        'last_name': 'Student',
        'section_name': 'Year 1-A',
        'program_name': 'Science',
        'daily_status': 'present',
        'overall_total_classes': 10,
        'overall_present': 8,
        'overall_percentage': 80,
      });

      expect(row.name, 'Test Student');
      expect(row.dailyStatus, 'present');
      expect(row.overallTotalClasses, 10);
      expect(row.overallPresent, 8);
      expect(row.overallPercentage, 80);
    });
  });

  group('HallTicketItem.fromJson', () {
    test('reads start_time/end_time as emitted by HallTicketSerializer', () {
      final t = HallTicketItem.fromJson({
        'id': 7,
        'hall_ticket_number': 'HT-001',
        'exam_type_name': 'Internal',
        'subject_name': 'Physics',
        'subject_code': 'PHY',
        'exam_date': '2026-10-01',
        'start_time': '09:30:00',
        'end_time': '11:30:00',
        'classroom_number': 'R-201',
        'seat_number': 'S12',
        'student_name': 'A B',
        'student_id': 'PUC2024001',
      });
      expect(t.start, '09:30:00');
      expect(t.end, '11:30:00');
      expect(t.room, 'R-201');
    });

    test('falls back to legacy exam_start_time', () {
      final t = HallTicketItem.fromJson({
        'id': 8,
        'exam_start_time': '10:00:00',
      });
      expect(t.start, '10:00:00');
      expect(t.end, isNull);
    });
  });

  group('FeePaymentItem.fromJson', () {
    test('reads amount_paid (FeePaymentSerializer has no amount field)', () {
      final p = FeePaymentItem.fromJson({
        'id': 12,
        'amount_paid': '5000.00',
        'payment_date': '2026-08-01',
        'payment_mode': 'cash',
        'component_name': 'Tuition Fee',
        'receipt_number': 'RC-9',
      });
      expect(p.amount, 5000);
      expect(p.receiptUrl, '/fees/fee-payments/12/receipt-pdf/');
    });

    test('keeps legacy amount fallback', () {
      final p = FeePaymentItem.fromJson({'id': 1, 'amount': '250.50'});
      expect(p.amount, 250.5);
    });
  });

  group('GradeCard.fromJson (StudentGradeCardSerializer shape)', () {
    test('reads subject rows from results with total_marks scores', () {
      final g = GradeCard.fromJson({
        'id': 3,
        'student': 42,
        'student_details': {
          'student_id': 'PUC2024001',
          'roll_number': 'R-1',
          'first_name': 'Ashu',
          'last_name': 'Kumar',
        },
        'year_name': 'First Year',
        'program_name': 'PCMB',
        'percentage': '88.50',
        'overall_grade': 'A',
        'result_status': 'pass',
        'results': [
          {
            'subject_code': 'ENG',
            'subject_name': 'English',
            'internal_marks': '40',
            'external_marks': '55',
            'total_marks': '95',
            'max_marks': '100',
            'grade': 'A',
            'is_pass': true,
          },
        ],
      });
      expect(g.classTitle, 'First Year');
      expect(g.subjects, hasLength(1));
      expect(g.subjects.single.marksObtained, 95);
      expect(g.subjects.single.maxMarks, 100);
      expect(g.subjects.single.isPass, isTrue);
    });

    test('keeps legacy subjects key working', () {
      final g = GradeCard.fromJson({
        'subjects': [
          {'subject_name': 'Math', 'marks_obtained': 80},
        ],
      });
      expect(g.subjects.single.marksObtained, 80);
    });
  });

  group('sortPayslipsNewestFirst', () {
    test('orders by generated_at descending', () {
      PayslipItem p(String at) =>
          PayslipItem.fromJson({'id': 1, 'generated_at': at});
      final sorted = sortPayslipsNewestFirst([
        p('2026-07-01T10:00:00Z'),
        p('2026-09-15T08:00:00Z'),
        p('2026-08-20T18:30:00Z'),
      ]);
      expect(sorted.map((s) => s.generatedAt).toList(), [
        '2026-09-15T08:00:00Z',
        '2026-08-20T18:30:00Z',
        '2026-07-01T10:00:00Z',
      ]);
    });
  });

  group('ExamRepository.saveMarks validation', () {
    test('blocks save when a non-absent student has empty marks', () async {
      final repo = ExamRepository(Dio());
      final rows = [
        MarksGridRow(
          studentPk: 1,
          studentId: 'PUC2024001',
          rollNumber: '1',
          name: 'A',
        ),
      ];
      expect(
        () => repo.saveMarks(examScheduleId: 5, rows: rows, update: false),
        throwsA(
          isA<ApiException>().having(
            (e) => e.message,
            'message',
            contains('Enter marks'),
          ),
        ),
      );
    });
  });

  group('fetchAllPages', () {
    test('walks every page and preserves query parameters', () async {
      final dio = Dio();
      final requestedPages = <dynamic>[];
      dio.httpClientAdapter = _PagedAdapter((options) {
        requestedPages.add(options.queryParameters['page']);
        // Page 1 is full (2 rows) so the walk must continue; page 2 is
        // short — the last one.
        final body = options.queryParameters['page'] == 1
            ? {
                'count': 3,
                'next': 'http://x/api/things/?page=2',
                'previous': null,
                'page': 1,
                'total_pages': 2,
                'results': [
                  {'id': 1, 'name': 'a'},
                  {'id': 2, 'name': 'b'},
                ],
              }
            : {
                'count': 3,
                'next': null,
                'previous': 'http://x/',
                'page': 2,
                'total_pages': 2,
                'results': [
                  {'id': 3, 'name': 'c'},
                ],
              };
        return body;
      });
      final items = await fetchAllPages<Map<String, dynamic>>(
        dio,
        '/things/',
        queryParameters: {'section': 9},
        pageSize: 2,
        fromJson: (m) => m,
      );
      expect(items, hasLength(3));
      expect(requestedPages, [1, 2]);
    });

    test('stops after a bare-array response', () async {
      final dio = Dio();
      var calls = 0;
      dio.httpClientAdapter = _PagedAdapter((_) {
        calls++;
        return [
          {'id': 1},
        ];
      });
      final items = await fetchAllPages<Map<String, dynamic>>(
        dio,
        '/things/',
        fromJson: (m) => m,
      );
      expect(items, hasLength(1));
      expect(calls, 1);
    });
  });

  group('MonthlyReport.fromJson', () {
    test('parses days, month stats and per-day status map', () {
      final r = MonthlyReport.fromJson({
        'year': 2026,
        'month': 9,
        'month_name': 'September',
        'days_in_month': [1, 2, 3],
        'results': [
          {
            'id': 7,
            'student_id': 'STU01',
            'roll_number': '1',
            'first_name': 'Ada',
            'last_name': 'Lovelace',
            'section_name': 'CSE-Year 1-Section A',
            'program_name': 'CSE',
            'daily_attendance': {
              '2026-09-01': 'present',
              '2026-09-02': 'absent',
              '2026-09-03': 'leave',
            },
            'month_stats': {
              'total_classes': 3,
              'present': 1,
              'absent': 1,
              'leave': 1,
              'percentage': 33.33,
            },
          },
        ],
      });
      expect(r.year, 2026);
      expect(r.monthName, 'September');
      expect(r.days, [1, 2, 3]);
      expect(r.rows, hasLength(1));
      final row = r.rows.single;
      expect(row.name, 'Ada Lovelace');
      expect(row.studentId, 'STU01');
      expect(row.byDate['2026-09-02'], 'absent');
      expect(row.present, 1);
      expect(row.totalClasses, 3);
      expect(row.percentage, closeTo(33.33, 0.001));
    });

    test('tolerates missing statuses and empty stats', () {
      final r = MonthlyReport.fromJson({
        'year': 2026,
        'month': 2,
        'days_in_month': [1],
        'results': [
          {
            'id': 8,
            'student_id': 'S2',
            'daily_attendance': {'2026-02-01': 'present'},
          },
        ],
      });
      expect(r.days, [1]);
      expect(r.rows.single.byDate['2026-02-01'], 'present');
      expect(r.rows.single.byDate['2026-02-02'], isNull);
      expect(r.rows.single.totalClasses, 0);
      expect(r.rows.single.percentage, 0.0);
    });
  });

  group('AttendanceRepository.monthWise', () {
    test(
      'uses the website month-wise endpoint for the requested student/month',
      () async {
        final dio = Dio(BaseOptions(baseUrl: 'https://example.test/api'));
        late RequestOptions requested;
        dio.httpClientAdapter = _PagedAdapter((options) {
          requested = options;
          return {
            '2026-10-01': 'present',
            '2026-10-02': 'absent',
            '2026-09-30': 'leave',
          };
        });

        final attendance = await AttendanceRepository(
          dio,
        ).monthWise(studentIdPk: 7, month: 10, year: 2026);

        expect(requested.path, '/attendance/month-wise/');
        expect(requested.queryParameters, {
          'student_id': 7,
          'month': 10,
          'year': 2026,
        });
        expect(attendance, {
          DateTime(2026, 10, 1): 'present',
          DateTime(2026, 10, 2): 'absent',
        });
        expect(
          attendance.keys.every((d) => d.year == 2026 && d.month == 10),
          isTrue,
        );
        dio.close();
      },
    );
  });

  group('AllocatedSection.fromJson', () {
    test('reads program_id alongside program_name', () {
      final s = AllocatedSection.fromJson({
        'id': 3,
        'name': 'A',
        'course_year_name': 'Year 1',
        'program_name': 'Computer Science',
        'program_id': 5,
        'current_count': 40,
        'academic_year': 2,
      });
      expect(s.id, 3);
      expect(s.programName, 'Computer Science');
      expect(s.programId, 5);
      expect(s.academicYearId, 2);
      expect(s.fullName, 'Computer Science · Year 1 · A');
    });

    test('program_id/academic_year are optional', () {
      final s = AllocatedSection.fromJson({'id': 1, 'name': 'B'});
      expect(s.programId, isNull);
      expect(s.academicYearId, isNull);
    });
  });

  group('RosterStudent.fromJson', () {
    test('reads names from flat fields as /student/students/ emits', () {
      final s = RosterStudent.fromJson({
        'id': 60,
        'student_id': 'DB10001B-5',
        'roll_number': 'DB10001B-5',
        'first_name': 'vaishanavi',
        'last_name': 'J',
        'full_name': 'vaishanavi J',
      });
      expect(s.name, 'vaishanavi J');
      expect(s.studentId, 'DB10001B-5');
      expect(s.rollNumber, 'DB10001B-5');
    });

    test('falls back to nested user object for legacy shapes', () {
      final s = RosterStudent.fromJson({
        'id': 1,
        'student_id': 'S1',
        'user': {'first_name': 'Ada', 'last_name': 'Lovelace'},
      });
      expect(s.name, 'Ada Lovelace');
    });

    test('falls back to full_name/username/email when no name parts exist', () {
      expect(
        RosterStudent.fromJson({
          'id': 1,
          'student_id': 'S1',
          'full_name': 'A B',
        }).name,
        'A B',
      );
      expect(
        RosterStudent.fromJson({
          'id': 1,
          'student_id': 'S1',
          'username': 'user1',
        }).name,
        'user1',
      );
    });
  });
}

/// Serves canned JSON bodies per request.
class _PagedAdapter implements HttpClientAdapter {
  _PagedAdapter(this.body);

  final dynamic Function(RequestOptions options) body;
  int _calls = 0;

  int get calls => _calls;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<dynamic>? cancelFuture,
  ) async {
    _calls++;
    return ResponseBody.fromString(
      jsonEncode(body(options)),
      200,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}
