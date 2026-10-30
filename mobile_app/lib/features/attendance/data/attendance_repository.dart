import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/network/paginated.dart';
import '../../../core/utils/formatters.dart';

/// One subject row in the student attendance summary.
class SubjectAttendance {
  const SubjectAttendance({
    required this.subjectId,
    required this.code,
    required this.name,
    required this.totalClasses,
    required this.presentCount,
    required this.absentCount,
    required this.leaveCount,
    required this.percentage,
  });

  final int subjectId;
  final String code;
  final String name;
  final int totalClasses;
  final int presentCount;
  final int absentCount;
  final int leaveCount;

  /// 0–100 or null when the subject has no classes yet.
  final double? percentage;

  factory SubjectAttendance.fromJson(Map<String, dynamic> json) =>
      SubjectAttendance(
        subjectId: _int(json['subject_id']),
        code: json['subject_code']?.toString() ?? '',
        name: json['subject_name']?.toString() ?? '',
        totalClasses: _int(json['total_classes']),
        presentCount: _int(json['present_count']),
        absentCount: _int(json['absent_count']),
        leaveCount: _int(json['leave_count']),
        percentage: _dbl(json['percentage']),
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double? _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v');
}

/// Full student summary — `GET /attendance/student-summary/`.
class StudentAttendanceSummary {
  const StudentAttendanceSummary({
    required this.studentId,
    required this.studentName,
    required this.subjects,
    required this.overallPercentage,
  });

  final String studentId;
  final String studentName;
  final List<SubjectAttendance> subjects;
  final double overallPercentage;

  factory StudentAttendanceSummary.fromJson(Map<String, dynamic> json) {
    double asDouble(dynamic v) =>
        v is num ? v.toDouble() : double.tryParse('$v') ?? 0.0;
    return StudentAttendanceSummary(
      studentId: json['student_id']?.toString() ?? '',
      studentName: json['student_name']?.toString() ?? '',
      subjects: ((json['subjects'] as List?) ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(SubjectAttendance.fromJson)
          .toList(growable: false),
      overallPercentage: asDouble(json['overall_percentage']),
    );
  }
}

/// A roster student (`GET /student/students/?...&page_size=100`).
class RosterStudent {
  const RosterStudent({
    required this.id,
    required this.studentId,
    required this.name,
    this.rollNumber,
  });

  final int id;

  /// Registration code ("STU2024001").
  final String studentId;
  final String name;
  final String? rollNumber;

  factory RosterStudent.fromJson(Map<String, dynamic> json) {
    // `/student/students/` serializes names flat (first_name/last_name/
    // full_name at the top level); older shapes nested them under a `user`
    // object. Read both so the graph never falls back to the student id.
    final user = json['user'];
    String? part(String nested, String flat) {
      if (user is Map && user[nested] != null) {
        return user[nested]?.toString();
      }
      final v = json[flat];
      return v?.toString();
    }

    final names = [
      part('first_name', 'first_name'),
      part('last_name', 'last_name'),
    ].whereType<String>().where((s) => s.isNotEmpty).join(' ');

    var fallback = json['full_name']?.toString();
    if (fallback == null || fallback.isEmpty) {
      if (user is Map) fallback = user['full_name']?.toString();
    }
    if (fallback == null || fallback.isEmpty) {
      fallback = json['username']?.toString();
    }
    if (fallback == null || fallback.isEmpty) {
      fallback = json['user_email']?.toString();
    }

    return RosterStudent(
      id: _int(json['id']),
      studentId: json['student_id']?.toString() ?? '',
      name: names.isNotEmpty ? names : (fallback ?? ''),
      rollNumber: json['roll_number']?.toString(),
    );
  }

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// A saved attendance session (`/attendance/` list item).
class AttendanceSession {
  const AttendanceSession({
    required this.id,
    required this.date,
    required this.status,
    this.courseSubjectId,
    required this.sectionId,
    required this.records,
    this.remarks = '',
  });

  final int id;
  final String date;

  /// `draft` | `submitted` | `approved`.
  final String status;
  final int? courseSubjectId;
  final int sectionId;

  /// Session-level remark.
  final String remarks;

  /// Records keyed by student id.
  final Map<int, AttendanceRecordRow> records;

  factory AttendanceSession.fromJson(Map<String, dynamic> json) =>
      AttendanceSession(
        id: _iid(json['id']),
        date: json['date']?.toString() ?? '',
        status: json['status']?.toString() ?? 'draft',
        courseSubjectId: json['course_subject'] == null
            ? null
            : _iid(json['course_subject']),
        sectionId: _iid(json['section']),
        remarks: json['remarks']?.toString() ?? '',
        records: {
          for (final r in ((json['records'] as List?) ?? const []))
            if (r is Map<String, dynamic>)
              _iid(r['student']): AttendanceRecordRow.fromJson(r),
        },
      );

  static int _iid(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// One student's row in a session.
class AttendanceRecordRow {
  const AttendanceRecordRow({
    required this.studentId,
    required this.status,
    this.remarks,
  });

  final int studentId;
  final String status;
  final String? remarks;

  factory AttendanceRecordRow.fromJson(Map<String, dynamic> json) =>
      AttendanceRecordRow(
        studentId: _v(json['student']),
        status: json['status']?.toString() ?? 'present',
        remarks: json['remarks']?.toString(),
      );

  static int _v(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// One cell in the month-wise calendar (`/attendance/month-wise/`).
class MonthCell {
  const MonthCell({required this.status});
  final String status;
}

/// One day in the faculty's own check-in history
/// (`/attendance/faculty/daily-attendance/`).
class FacultyDailyRecord {
  const FacultyDailyRecord({required this.date, required this.status});

  final String date;
  final String status;

  factory FacultyDailyRecord.fromJson(Map<String, dynamic> json) =>
      FacultyDailyRecord(
        date: json['date']?.toString() ?? '',
        status:
            json['status']?.toString() ??
            json['daily_status']?.toString() ??
            'not_marked',
      );
}

/// One student row of `/attendance/daily-summary/` (a whole date at once).
class DailySummaryRow {
  const DailySummaryRow({
    required this.studentId,
    required this.rollNumber,
    required this.name,
    required this.sectionName,
    required this.programName,
    required this.dailyStatus,
    required this.overallPercentage,
    this.overallTotalClasses = 0,
    this.overallPresent = 0,
  });

  final String studentId;
  final String rollNumber;
  final String name;
  final String sectionName;
  final String programName;

  /// `present` | `absent` | `leave` | `not_marked`.
  final String dailyStatus;
  final double overallPercentage;
  final int overallTotalClasses;
  final int overallPresent;

  factory DailySummaryRow.fromJson(Map<String, dynamic> json) =>
      DailySummaryRow(
        studentId: json['student_id']?.toString() ?? '',
        rollNumber: json['roll_number']?.toString() ?? '',
        name: [
          json['first_name'],
          json['last_name'],
        ].whereType<String>().where((s) => s.isNotEmpty).join(' '),
        sectionName: json['section_name']?.toString() ?? '',
        programName: json['program_name']?.toString() ?? '',
        dailyStatus: json['daily_status']?.toString() ?? 'not_marked',
        overallPercentage: _dbl(json['overall_percentage']),
        overallTotalClasses: _int(json['overall_total_classes']),
        overallPresent: _int(json['overall_present']),
      );

  static int _int(dynamic value) =>
      value is int ? value : int.tryParse('$value') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// One row of `/attendance/all-students-summary/` (period roster).
class StudentSummaryRow {
  const StudentSummaryRow({
    required this.studentPk,
    required this.studentId,
    required this.name,
    required this.sectionName,
    required this.programName,
    required this.yearName,
  });

  final int studentPk;
  final String studentId;
  final String name;
  final String sectionName;
  final String programName;
  final String yearName;

  factory StudentSummaryRow.fromJson(Map<String, dynamic> json) =>
      StudentSummaryRow(
        studentPk: _int(json['id']),
        studentId: json['student_id']?.toString() ?? '',
        name: [
          json['first_name'],
          json['last_name'],
        ].whereType<String>().where((s) => s.isNotEmpty).join(' '),
        sectionName:
            json['current_section_name']?.toString() ??
            json['section_name']?.toString() ??
            '',
        programName: json['program_name']?.toString() ?? '',
        yearName:
            json['current_year_name']?.toString() ??
            json['current_semester_name']?.toString() ??
            '',
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// One month grid of `/attendance/monthly-report/` — the student list plus
/// each student's per-day status for the calendar month.
class MonthlyReport {
  const MonthlyReport({
    required this.year,
    required this.month,
    required this.monthName,
    required this.days,
    required this.rows,
  });

  final int year;
  final int month;
  final String monthName;

  /// `[1, 2, ..., 31]` — only existing days.
  final List<int> days;

  final List<MonthlyReportRow> rows;

  /// A copy with only the rows passing [keep] (used for student search).
  MonthlyReport copyFiltered(bool Function(MonthlyReportRow row) keep) =>
      MonthlyReport(
        year: year,
        month: month,
        monthName: monthName,
        days: days,
        rows: rows.where(keep).toList(growable: false),
      );

  factory MonthlyReport.fromJson(Map<String, dynamic> json) => MonthlyReport(
    year: _int(json['year']),
    month: _int(json['month']),
    monthName: json['month_name']?.toString() ?? '',
    days:
        (json['days_in_month'] as List?)
            ?.whereType<num>()
            .map((e) => e.toInt())
            .toList(growable: false) ??
        const [],
    rows: ((json['results'] as List?) ?? const [])
        .whereType<Map>()
        .map((r) => MonthlyReportRow.fromJson(Map<String, dynamic>.from(r)))
        .toList(growable: false),
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// One student row of `/attendance/monthly-report/`.
class MonthlyReportRow {
  const MonthlyReportRow({
    required this.id,
    required this.studentId,
    required this.rollNumber,
    required this.name,
    required this.sectionName,
    required this.programName,
    required this.byDate,
    required this.totalClasses,
    required this.present,
    required this.absent,
    required this.leave,
    required this.percentage,
  });

  final int id;
  final String studentId;
  final String rollNumber;
  final String name;
  final String sectionName;
  final String programName;

  /// `'2026-09-01'` → `present` / `absent` / `leave` / `medical_leave` /
  /// `late` / `not_marked`.
  final Map<String, String> byDate;
  final int totalClasses;
  final int present;
  final int absent;
  final int leave;
  final double percentage;

  factory MonthlyReportRow.fromJson(
    Map<String, dynamic> json,
  ) => MonthlyReportRow(
    id: json['id'] is int
        ? json['id'] as int
        : int.tryParse('${json['id']}') ?? 0,
    studentId: json['student_id']?.toString() ?? '',
    rollNumber: json['roll_number']?.toString() ?? '',
    name: [
      json['first_name'],
      json['last_name'],
    ].whereType<String>().where((s) => s.isNotEmpty).join(' '),
    sectionName: json['section_name']?.toString() ?? '',
    programName: json['program_name']?.toString() ?? '',
    byDate: {
      if (json['daily_attendance'] is Map)
        for (final e in (json['daily_attendance'] as Map).entries)
          if (e.value != null) '${e.key}': '${e.value}',
    },
    totalClasses: MonthlyReport._int(
      (json['month_stats'] is Map)
          ? json['month_stats']['total_classes']
          : null,
    ),
    present: MonthlyReport._int(
      (json['month_stats'] is Map) ? json['month_stats']['present'] : null,
    ),
    absent: MonthlyReport._int(
      (json['month_stats'] is Map) ? json['month_stats']['absent'] : null,
    ),
    leave: MonthlyReport._int(
      (json['month_stats'] is Map) ? json['month_stats']['leave'] : null,
    ),
    percentage:
        (json['month_stats'] is Map ? json['month_stats']['percentage'] : null)
            is num
        ? ((json['month_stats']['percentage'] as num)).toDouble()
        : double.tryParse(
                '${(json['month_stats'] is Map) ? json['month_stats']['percentage'] : null}',
              ) ??
              0.0,
  );
}

/// One faculty row of `/attendance/faculty-monthly-report/` — the month
/// grid of daily check-in statuses.
class FacultyMonthlyRow {
  const FacultyMonthlyRow({required this.name, required this.byDate});

  final String name;

  /// `'2026-09-01'` → `present` / `absent` / `leave` / ...
  final Map<String, String> byDate;

  factory FacultyMonthlyRow.fromJson(Map<String, dynamic> json) =>
      FacultyMonthlyRow(
        name:
            json['faculty_name']?.toString() ??
            json['facultyName']?.toString() ??
            '',
        byDate: {
          if (json['daily_attendance'] is Map)
            for (final e in (json['daily_attendance'] as Map).entries)
              if (e.value != null) '${e.key}': '${e.value}',
        },
      );

  int countStatus(List<String> statuses) => byDate.values
      .where((s) => statuses.any((st) => st == s.toLowerCase()))
      .length;
}

/// Attendance data access.
class AttendanceRepository {
  AttendanceRepository(this._dio);

  final Dio _dio;

  /// Runs [run], converting any raw [DioException] into an [ApiException] so
  /// callers surface the server's real error message instead of a generic one.
  Future<T> _guard<T>(Future<T> Function() run) async {
    try {
      return await run();
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// Student summary (auto-scoped for students; staff pass [studentId]).
  Future<StudentAttendanceSummary> studentSummary({
    int? studentId,
    DateTime? from,
    DateTime? to,
  }) async {
    final res = await _dio.get(
      '/attendance/student-summary/',
      queryParameters: {
        'student_id': ?studentId,
        'date_from': ?(from == null ? null : Fmt.isoDate(from)),
        'date_to': ?(to == null ? null : Fmt.isoDate(to)),
      },
    );
    return StudentAttendanceSummary.fromJson(
      Map<String, dynamic>.from(res.data as Map),
    );
  }

  /// The signed-in student's dates for one month, using the same endpoint as
  /// the website's month-wise attendance calendar.
  Future<Map<DateTime, String>> monthWise({
    required int studentIdPk,
    required int month,
    required int year,
  }) async {
    final res = await _dio.get(
      '/attendance/month-wise/',
      queryParameters: {
        'student_id': studentIdPk,
        'month': month,
        'year': year,
      },
    );

    final out = <DateTime, String>{};
    final data = Map<String, dynamic>.from(res.data as Map);
    for (final entry in data.entries) {
      final date = DateTime.tryParse(entry.key);
      final status = entry.value?.toString();
      if (date == null ||
          date.year != year ||
          date.month != month ||
          status == null) {
        continue;
      }
      out.putIfAbsent(DateTime(date.year, date.month, date.day), () => status);
    }
    return out;
  }

  /// Active students in [sectionId] (roster — every page, so sections
  /// with more than 100 students are not truncated).
  ///
  /// For an elective class (e.g. a language), pass [electiveSubjectId] (the
  /// selected `course_subject`) so the server narrows the roster to students
  /// registered for that elective — mirroring `mark_attendance.js`. Core
  /// classes take the whole section and pass nothing.
  Future<List<RosterStudent>> roster(
    int sectionId, {
    int? electiveSubjectId,
  }) => _guard(() async {
    final list = await fetchAllPages(
      _dio,
      '/student/students/',
      queryParameters: {
        'current_section': sectionId,
        'is_active': 'true',
        'elective_subject': ?electiveSubjectId,
      },
      fromJson: RosterStudent.fromJson,
    );
    list.sort((a, b) {
      final an =
          int.tryParse(a.studentId.replaceAll(RegExp(r'[^0-9]'), '')) ?? -1;
      final bn =
          int.tryParse(b.studentId.replaceAll(RegExp(r'[^0-9]'), '')) ?? -1;
      if (an >= 0 && bn >= 0 && an != bn) return an.compareTo(bn);
      return a.studentId.compareTo(b.studentId);
    });
    return list;
  });

  /// Existing session for section+date+subject in [academicYearId], if one was
  /// already saved. Uses the exact same key as the website
  /// (`section`+`date`+`course_subject`+`academic_year`) so an edit made on
  /// either platform resolves to the very same session.
  /// Existing session for section+date+subject, if one was already saved.
  ///
  /// The lookup intentionally omits `academic_year` so it matches the server's
  /// unique key `(section, date, course_subject)`. If a legacy session was
  /// tagged with a different academic year, including it here would miss the
  /// existing row and cause a duplicate-create (400) instead of an edit.
  Future<AttendanceSession?> findSession({
    required int sectionId,
    required DateTime date,
    required int courseSubjectId,
  }) => _guard(() async {
    final res = await _dio.get(
      '/attendance/',
      queryParameters: {
        'section': sectionId,
        'date': Fmt.isoDate(date),
        'course_subject': courseSubjectId,
      },
    );
    final items = Paginated.parse(res.data, AttendanceSession.fromJson).items;
    if (items.isEmpty) return null;
    // Fetch the detail endpoint to get full records (like the web app does)
    final sessionId = items.first.id;
    final detailRes = await _dio.get('/attendance/$sessionId/');
    return AttendanceSession.fromJson(
      Map<String, dynamic>.from(detailRes.data as Map),
    );
  });

  /// Creates a session with records (status draft or submitted).
  Future<AttendanceSession> createSession({
    required int sectionId,
    required DateTime date,
    required int academicYearId,
    required int courseSubjectId,
    required List<AttendanceRecordRow> records,
    String status = 'submitted',
    String remarks = '',
  }) => _guard(() async {
    final res = await _dio.post(
      '/attendance/',
      data: {
        'section': sectionId,
        'date': Fmt.isoDate(date),
        'academic_year': academicYearId,
        'course_subject': courseSubjectId,
        'status': status,
        'remarks': remarks,
        'records': [
          for (final r in records)
            {
              'student': r.studentId,
              'status': r.status,
              'remarks': r.remarks ?? '',
            },
        ],
      },
    );
    return AttendanceSession.fromJson(
      Map<String, dynamic>.from(res.data as Map),
    );
  });

  /// Edits records / resubmits an existing session.
  Future<void> updateSession({
    required int sessionId,
    required List<AttendanceRecordRow> records,
    String remarks = '',
  }) => _guard(() async {
    await _dio.patch(
      '/attendance/$sessionId/',
      data: {
        'remarks': remarks,
        'records': [
          for (final r in records)
            {
              'student': r.studentId,
              'status': r.status,
              'remarks': r.remarks ?? '',
            },
        ],
      },
    );
  });

  /// Faculty self check-in for today: existing record or `not_marked`.
  Future<Map<String, dynamic>> facultyDailyStatus() async {
    final res = await _dio.get('/attendance/faculty/daily-mark/');
    return Map<String, dynamic>.from(res.data as Map);
  }

  /// Marks the faculty's own attendance for today.
  Future<Map<String, dynamic>> markFacultyDaily({
    required String status,
    String? timeIn,
    String? timeOut,
    String remarks = '',
  }) async {
    final res = await _dio.post(
      '/attendance/faculty/daily-mark/',
      data: {
        'status': status,
        'time_in': ?timeIn,
        'time_out': ?timeOut,
        'remarks': remarks,
      },
    );
    return Map<String, dynamic>.from(res.data as Map);
  }

  /// The faculty's own check-in history for a date range
  /// (`/attendance/faculty/daily-attendance/`).
  Future<List<FacultyDailyRecord>> facultyDailyHistory({
    required DateTime from,
    required DateTime to,
  }) => fetchAllPages(
    _dio,
    '/attendance/faculty/daily-attendance/',
    queryParameters: {
      'date_from': Fmt.isoDate(from),
      'date_to': Fmt.isoDate(to),
    },
    fromJson: FacultyDailyRecord.fromJson,
  );

  /// Per-student attendance for one date (`/attendance/daily-summary/`).
  Future<List<DailySummaryRow>> dailySummary({
    required DateTime date,
    int? sectionId,
    int? programId,
    int? academicYearId,
  }) async {
    final res = await _dio.get(
      '/attendance/daily-summary/',
      queryParameters: {
        'date': Fmt.isoDate(date),
        'section_id': ?sectionId,
        'program_id': ?programId,
        'academic_year_id': ?academicYearId,
      },
    );
    return Paginated.parse(res.data, DailySummaryRow.fromJson).items;
  }

  /// Students across the period (`/attendance/all-students-summary/` —
  /// walks every page; the manual envelope has `total_pages` but no
  /// `next`).
  Future<List<StudentSummaryRow>> allStudentsSummary({
    int? sectionId,
    int? programId,
    DateTime? from,
    DateTime? to,
    int? academicYearId,
  }) => fetchAllPages(
    _dio,
    '/attendance/all-students-summary/',
    queryParameters: {
      'section_id': ?sectionId,
      'program_id': ?programId,
      'date_from': ?(from == null ? null : Fmt.isoDate(from)),
      'date_to': ?(to == null ? null : Fmt.isoDate(to)),
      'academic_year_id': ?academicYearId,
    },
    fromJson: StudentSummaryRow.fromJson,
  );

  /// Month grid of every student's per-day status
  /// (`/attendance/monthly-report/`).
  Future<MonthlyReport> monthlyReport({
    required int month,
    required int year,
    int? sectionId,
    int? programId,
    int? academicYearId,
  }) async {
    final res = await _dio.get(
      '/attendance/monthly-report/',
      queryParameters: {
        'month': month,
        'year': year,
        'section_id': ?sectionId,
        'program_id': ?programId,
        'academic_year_id': ?academicYearId,
      },
    );
    return MonthlyReport.fromJson(Map<String, dynamic>.from(res.data as Map));
  }

  /// Faculty month grid (`/attendance/faculty-monthly-report/`).
  Future<List<FacultyMonthlyRow>> facultyMonthlyReport({
    required int month,
    required int year,
  }) async {
    final res = await _dio.get(
      '/attendance/faculty-monthly-report/',
      queryParameters: {'month': month, 'year': year},
    );
    final data = res.data;
    final List<dynamic> rows;
    if (data is Map) {
      rows = (data['results'] as List?) ?? const [];
    } else if (data is List) {
      rows = data;
    } else {
      rows = const [];
    }
    return [
      for (final r in rows.whereType<Map>())
        FacultyMonthlyRow.fromJson(Map<String, dynamic>.from(r)),
    ];
  }
}

final attendanceRepositoryProvider = Provider<AttendanceRepository>((ref) {
  ref.keepAlive();
  return AttendanceRepository(ref.watch(dioProvider));
});

/// Student's attendance summary (dashboard + attendance screens).
final studentAttendanceSummaryProvider =
    FutureProvider<StudentAttendanceSummary>((ref) {
      ref.keepAlive();
      return ref.watch(attendanceRepositoryProvider).studentSummary();
    });
