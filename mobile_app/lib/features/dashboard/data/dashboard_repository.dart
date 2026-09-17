import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/dio_client.dart';

/// Student identity block as returned by `/reports/dashboard/student/`.
class StudentDashboardInfo {
  const StudentDashboardInfo({
    this.name = '',
    this.studentId = '',
    this.rollNumber,
    this.program = '',
    this.year = '',
    this.section,
  });

  factory StudentDashboardInfo.fromJson(Map<String, dynamic> json) =>
      StudentDashboardInfo(
        name: json['name']?.toString() ?? '',
        studentId: json['student_id']?.toString() ?? '',
        rollNumber: json['roll_number']?.toString(),
        program: json['program']?.toString() ?? '',
        year: json['year']?.toString() ?? '',
        section: json['section']?.toString(),
      );

  final String name;
  final String studentId;
  final String? rollNumber;
  final String program;
  final String year;
  final String? section;
}

/// One subject's attendance row (web dashboard chart data).
class DashboardSubjectAttendance {
  const DashboardSubjectAttendance({
    this.subjectName = '',
    this.subjectCode = '',
    this.totalClasses = 0,
    this.present = 0,
    this.percentage,
  });

  factory DashboardSubjectAttendance.fromJson(Map<String, dynamic> json) =>
      DashboardSubjectAttendance(
        subjectName: json['subject_name']?.toString() ?? '',
        subjectCode: json['subject_code']?.toString() ?? '',
        totalClasses: _int(json['total_classes']),
        present: _int(json['present']),
        percentage: _dblOrNull(json['percentage']),
      );

  final String subjectName;
  final String subjectCode;
  final int totalClasses;
  final int present;
  final double? percentage;
}

/// Upcoming assignment deadline (web dashboard list).
class DashboardAssignmentDeadline {
  const DashboardAssignmentDeadline({
    this.id = 0,
    this.title = '',
    this.subjectName = '',
    this.dueDate,
    this.status = '',
  });

  factory DashboardAssignmentDeadline.fromJson(Map<String, dynamic> json) =>
      DashboardAssignmentDeadline(
        id: _int(json['id']),
        title: json['title']?.toString() ?? '',
        subjectName: json['subject_name']?.toString() ?? '',
        dueDate: json['due_date']?.toString(),
        status: json['status']?.toString() ?? '',
      );

  final int id;
  final String title;
  final String subjectName;
  final String? dueDate;
  final String status;
}

/// Recent leave application (web dashboard list).
class DashboardRecentLeave {
  const DashboardRecentLeave({
    this.id = 0,
    this.leaveType = '',
    this.fromDate,
    this.toDate,
    this.totalDays = 0,
    this.status = '',
    this.reason = '',
  });

  factory DashboardRecentLeave.fromJson(Map<String, dynamic> json) =>
      DashboardRecentLeave(
        id: _int(json['id']),
        leaveType: json['leave_type']?.toString() ?? '',
        fromDate: json['from_date']?.toString(),
        toDate: json['to_date']?.toString(),
        totalDays: _dbl(json['total_days']),
        status: json['status']?.toString() ?? '',
        reason: json['reason']?.toString() ?? '',
      );

  final int id;
  final String leaveType;
  final String? fromDate;
  final String? toDate;
  final double totalDays;
  final String status;
  final String reason;
}

/// Upcoming exam row for the dashboard list.
class DashboardUpcomingExam {
  const DashboardUpcomingExam({
    this.id = 0,
    this.examType = '',
    this.subjectName = '',
    this.date,
    this.time,
    this.status = '',
  });

  factory DashboardUpcomingExam.fromJson(Map<String, dynamic> json) =>
      DashboardUpcomingExam(
        id: _int(json['id']),
        examType: json['exam_type']?.toString() ?? '',
        subjectName: json['subject_name']?.toString() ?? '',
        date: json['date']?.toString(),
        time: json['time']?.toString(),
        status: json['status']?.toString() ?? '',
      );

  final int id;
  final String examType;
  final String subjectName;
  final String? date;
  final String? time;
  final String status;
}

/// Aggregated student dashboard payload from `/reports/dashboard/student/`.
class StudentDashboardData {
  const StudentDashboardData({
    required this.info,
    this.attendancePercentage = 0,
    this.subjects = const [],
    this.feeDue = 0,
    this.feePaid = 0,
    this.currentYear = '',
    this.pendingAssignments = 0,
    this.deadlines = const [],
    this.pendingLeaveCount = 0,
    this.recentLeaves = const [],
    this.upcomingExams = const [],
  });

  factory StudentDashboardData.fromJson(Map<String, dynamic> json) {
    final info = json['student_info'];
    final fees = json['fee_status'] ?? json['fees'];
    return StudentDashboardData(
      info: info is Map
          ? StudentDashboardInfo.fromJson(Map<String, dynamic>.from(info))
          : const StudentDashboardInfo(),
      attendancePercentage: _dbl(json['attendance_percentage']),
      subjects: _subjectList(json),
      feeDue: _fee(json, 'fee_due', fees, 'total_due'),
      feePaid: _fee(json, 'fee_paid', fees, 'total_paid'),
      currentYear: _currentYear(json),
      pendingAssignments: _int(json['pending_assignments']),
      deadlines: _list(
        json['assignment_deadlines'],
        DashboardAssignmentDeadline.fromJson,
      ),
      pendingLeaveCount: _int(json['pending_leave_count']),
      recentLeaves: _list(json['recent_leaves'], DashboardRecentLeave.fromJson),
      upcomingExams: _list(
        json['upcoming_exams'],
        DashboardUpcomingExam.fromJson,
      ),
    );
  }

  final StudentDashboardInfo info;
  final double attendancePercentage;
  final List<DashboardSubjectAttendance> subjects;
  final double feeDue;
  final double feePaid;
  final String currentYear;
  final int pendingAssignments;
  final List<DashboardAssignmentDeadline> deadlines;
  final int pendingLeaveCount;
  final List<DashboardRecentLeave> recentLeaves;
  final List<DashboardUpcomingExam> upcomingExams;
}

/// Aggregated faculty dashboard payload from `/reports/dashboard/faculty/`.
class FacultyDashboardData {
  const FacultyDashboardData({
    this.pendingAttendance = 0,
    this.pendingAssignmentsToCheck = 0,
    this.pendingMarksEntry = 0,
    this.pendingLeaves = 0,
    this.totalSubjects = 0,
    this.facultyId = 0,
    this.facultyName = '',
    this.department,
    this.todayAttendanceMarked = false,
    this.todayAttendanceStatus,
    this.todayAttendanceTimeIn,
  });

  factory FacultyDashboardData.fromJson(Map<String, dynamic> json) =>
      FacultyDashboardData(
        pendingAttendance: _int(json['pending_attendance']),
        pendingAssignmentsToCheck: _int(json['pending_assignments_to_check']),
        pendingMarksEntry: _int(json['pending_marks_entry']),
        pendingLeaves: _int(json['pending_leaves']),
        totalSubjects: _int(
          json['total_subjects'] ?? json['allocated_subjects'],
        ),
        facultyId: _int(json['faculty_id']),
        facultyName: json['faculty_name']?.toString() ?? '',
        department: json['department']?.toString(),
        todayAttendanceMarked: json['today_attendance_marked'] == true,
        todayAttendanceStatus: json['today_attendance_status']?.toString(),
        todayAttendanceTimeIn: json['today_attendance_time_in']?.toString(),
      );

  final int pendingAttendance;
  final int pendingAssignmentsToCheck;
  final int pendingMarksEntry;
  final int pendingLeaves;
  final int totalSubjects;
  final int facultyId;
  final String facultyName;
  final String? department;
  final bool todayAttendanceMarked;
  final String? todayAttendanceStatus;
  final String? todayAttendanceTimeIn;
}

/// Dashboard content for both roles — mirrors the web `/reports/dashboard/`
/// endpoints used by `dashboard.js`.
class DashboardRepository {
  DashboardRepository(this._dio);

  final Dio _dio;

  Future<StudentDashboardData> studentDashboard() async {
    final res = await _dio.get('/reports/dashboard/student/');
    return StudentDashboardData.fromJson(
      Map<String, dynamic>.from(res.data as Map),
    );
  }

  Future<FacultyDashboardData> facultyDashboard() async {
    final res = await _dio.get('/reports/dashboard/faculty/');
    return FacultyDashboardData.fromJson(
      Map<String, dynamic>.from(res.data as Map),
    );
  }
}

final dashboardRepositoryProvider = Provider<DashboardRepository>((ref) {
  ref.keepAlive();
  return DashboardRepository(ref.watch(dioProvider));
});

final studentDashboardProvider = FutureProvider<StudentDashboardData>((ref) {
  ref.keepAlive();
  return ref.watch(dashboardRepositoryProvider).studentDashboard();
});

final facultyDashboardProvider = FutureProvider<FacultyDashboardData>((ref) {
  ref.keepAlive();
  return ref.watch(dashboardRepositoryProvider).facultyDashboard();
});

// ---- defensive parse helpers ----

int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

double _dbl(dynamic v) => v is num ? v.toDouble() : double.tryParse('$v') ?? 0;

double? _dblOrNull(dynamic v) =>
    v is num ? v.toDouble() : v == null ? null : double.tryParse('$v');

List<T> _list<T>(dynamic raw, T Function(Map<String, dynamic>) fromJson) =>
    ((raw as List?) ?? const [])
        .whereType<Map>()
        .map((e) => fromJson(Map<String, dynamic>.from(e)))
        .toList(growable: false);

List<DashboardSubjectAttendance> _subjectList(Map<String, dynamic> json) {
  final nested = json['attendance'];
  if (nested is Map && nested['subject_wise'] is List) {
    return _list(nested['subject_wise'], DashboardSubjectAttendance.fromJson);
  }
  return _list(
    json['subject_wise_attendance'],
    DashboardSubjectAttendance.fromJson,
  );
}

String _currentYear(Map<String, dynamic> json) {
  final info = json['current_year_info'];
  if (info is Map && info['name'] != null && info['name'].toString().isNotEmpty) {
    return _normalizeYearLabel(info['name'].toString());
  }
  final sem = json['semester'];
  if (sem is Map && sem['name'] != null && sem['name'].toString().isNotEmpty) {
    return _normalizeYearLabel(sem['name'].toString());
  }
  final cy = json['current_year'];
  return cy == null ? '' : 'Year ${_int(cy)}';
}

/// The backend used to label `current_year_info`/`semester` as
/// "Semester N"; it now sends "Year N". Normalize stale/cached payloads
/// so the stat card never shows "Semester" again.
String _normalizeYearLabel(String label) {
  final match = RegExp(r'^Semester\s+(\d+)').firstMatch(label);
  if (match != null) return 'Year ${match.group(1)}';
  return label;
}

double _fee(
  Map<String, dynamic> json,
  String topKey,
  dynamic feesMap,
  String mapKey,
) {
  if (json[topKey] != null) return _dbl(json[topKey]);
  if (feesMap is Map && feesMap[mapKey] != null) return _dbl(feesMap[mapKey]);
  return 0;
}