import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/network/paginated.dart';
import '../../assignments/data/assignment_repository.dart';
import '../../auth/presentation/auth_controller.dart';

/// A hall ticket (`/examination/hall-tickets/`, auto-scoped for students).
class HallTicketItem {
  const HallTicketItem({
    required this.id,
    required this.number,
    required this.examTypeName,
    required this.subjectName,
    required this.subjectCode,
    required this.sectionName,
    required this.date,
    required this.start,
    required this.end,
    required this.room,
    required this.seatNumber,
    required this.studentName,
    required this.studentId,
  });

  final int id;
  final String number;
  final String examTypeName;
  final String subjectName;
  final String subjectCode;
  final String sectionName;
  final String? date;
  final String? start;
  final String? end;
  final String? room;
  final String seatNumber;
  final String studentName;
  final String studentId;

  factory HallTicketItem.fromJson(Map<String, dynamic> json) => HallTicketItem(
    id: _int(json['id']),
    number: json['hall_ticket_number']?.toString() ?? '',
    examTypeName:
        json['exam_type_name']?.toString() ??
        (json['exam_schedule'] is Map
            ? json['exam_schedule']['exam_type_name']?.toString() ?? ''
            : ''),
    subjectName:
        json['subject_name']?.toString() ??
        (json['exam_schedule'] is Map
            ? json['exam_schedule']['subject_name']?.toString() ?? ''
            : ''),
    subjectCode: json['subject_code']?.toString() ?? '',
    sectionName: json['section_name']?.toString() ?? '',
    date:
        json['exam_date']?.toString() ??
        (json['exam_schedule'] is Map
            ? json['exam_schedule']['exam_date']?.toString()
            : null),
    // `HallTicketSerializer` emits `start_time`/`end_time`
    // (examination/serializers.py) — `exam_start_time` kept as a legacy
    // fallback.
    start:
        json['start_time']?.toString() ??
        json['exam_start_time']?.toString() ??
        (json['exam_schedule'] is Map
            ? json['exam_schedule']['start_time']?.toString()
            : null),
    end:
        json['end_time']?.toString() ??
        (json['exam_schedule'] is Map
            ? json['exam_schedule']['end_time']?.toString()
            : null),
    room:
        json['classroom_number']?.toString() ??
        (json['classroom'] is Map
            ? json['classroom']['room_number']?.toString()
            : null),
    seatNumber: json['seat_number']?.toString() ?? '',
    studentName:
        json['student_name']?.toString() ??
        (json['student'] is Map
            ? json['student']['student_name']?.toString() ?? ''
            : ''),
    studentId:
        json['student_id_str']?.toString() ??
        json['student_id']?.toString() ??
        '',
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// One marks entry (`/examination/marks-entries/`).
class MarksEntryItem {
  const MarksEntryItem({
    required this.id,
    required this.examScheduleId,
    required this.studentPk,
    required this.studentId,
    required this.studentName,
    required this.rollNumber,
    required this.marks,
    required this.isAbsent,
    required this.status,
    required this.maxMarks,
    required this.passMarks,
    required this.remarks,
    this.subjectName = '',
    this.subjectCode = '',
    this.examTypeLabel = '',
  });

  final int id;
  final int examScheduleId;
  final int studentPk;
  final String studentId;
  final String studentName;
  final String rollNumber;
  final double? marks;
  final bool isAbsent;
  final String status;
  final double maxMarks;
  final double passMarks;
  final String remarks;
  final String subjectName;
  final String subjectCode;
  final String examTypeLabel;

  factory MarksEntryItem.fromJson(Map<String, dynamic> json) => MarksEntryItem(
    id: _int(json['id']),
    examScheduleId: _int(json['exam_schedule']),
    studentPk: _int(json['student']),
    studentId: json['student_id']?.toString() ?? '',
    studentName: json['student_name']?.toString() ?? '',
    rollNumber: json['roll_number']?.toString() ?? '',
    marks: json['marks_obtained'] == null ? null : _dbl(json['marks_obtained']),
    isAbsent: json['is_absent'] == true,
    status: json['status']?.toString() ?? 'entered',
    maxMarks: _dbl(json['max_marks']),
    passMarks: _dbl(json['pass_marks']),
    remarks: json['remarks']?.toString() ?? '',
    subjectName: json['subject_name']?.toString() ?? '',
    subjectCode: json['subject_code']?.toString() ?? '',
    examTypeLabel: json['exam_type_name']?.toString() ?? '',
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// One exam type (`/examination/exam-types/`). Used to resolve the maximum
/// marks for a schedule independently of whether marks entries exist yet.
class ExamTypeItem {
  const ExamTypeItem({
    required this.id,
    required this.name,
    required this.code,
    required this.maxMarks,
    required this.passMarks,
  });

  final int id;
  final String name;
  final String code;
  final double maxMarks;
  final double passMarks;

  factory ExamTypeItem.fromJson(Map<String, dynamic> json) => ExamTypeItem(
    id: _int(json['id']),
    name: json['name']?.toString() ?? '',
    code: json['code']?.toString() ?? '',
    maxMarks: _dbl(json['max_marks']),
    passMarks: _dbl(json['pass_marks']),
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// One subject row of the student grade card.
class GradeCardSubject {
  const GradeCardSubject({
    required this.subjectName,
    required this.subjectCode,
    required this.maxMarks,
    required this.marksObtained,
    required this.grade,
    required this.isPass,
  });

  final String subjectName;
  final String subjectCode;
  final double maxMarks;
  final double marksObtained;
  final String grade;
  final bool isPass;

  factory GradeCardSubject.fromJson(Map<String, dynamic> json) =>
      GradeCardSubject(
        subjectName: json['subject_name']?.toString() ?? '',
        subjectCode: json['subject_code']?.toString() ?? '',
        maxMarks: _dbl(json['max_marks'] ?? json['total_max_marks']),
        // `ResultListSerializer` exposes the score as `total_marks`
        // (internal + external combined).
        marksObtained: _dbl(
          json['total_marks'] ??
              json['marks_obtained'] ??
              json['total_marks_obtained'] ??
              json['marks'],
        ),
        grade: json['grade']?.toString() ?? '',
        isPass: json['is_pass'] != false,
      );

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;
}

/// The student's published grade card.
class GradeCard {
  const GradeCard({
    required this.id,
    required this.studentName,
    required this.rollNumber,
    required this.classTitle,
    required this.percentage,
    required this.grade,
    required this.rank,
    required this.result,
    required this.subjects,
  });

  final int id;
  final String studentName;
  final String rollNumber;
  final String classTitle;
  final double? percentage;
  final String grade;
  final String rank;
  final String result;
  final List<GradeCardSubject> subjects;

  factory GradeCard.fromJson(Map<String, dynamic> json) {
    // `StudentGradeCardSerializer` exposes the subject rows as `results`.
    final subjectsRaw =
        json['results'] ??
        json['subjects'] ??
        json['subject_results'] ??
        json['marks_entries'] ??
        const [];
    // Subjects may be a list of maps or a map keyed by subject name.
    final List<dynamic> rows;
    if (subjectsRaw is List) {
      rows = subjectsRaw;
    } else if (subjectsRaw is Map) {
      rows = [
        for (final e in subjectsRaw.entries)
          {...(e.value is Map ? e.value as Map : {}), 'subject_name': e.key},
      ];
    } else {
      rows = const [];
    }
    return GradeCard(
      id: _int(json['id']),
      studentName:
          json['student_name']?.toString() ??
          (json['student_details'] is Map
              ? [
                  json['student_details']['first_name'],
                  json['student_details']['last_name'],
                ].whereType<String>().join(' ')
              : ''),
      rollNumber:
          json['roll_number']?.toString() ??
          (json['student_details'] is Map
              ? json['student_details']['roll_number']?.toString() ?? ''
              : ''),
      classTitle:
          json['year_name']?.toString() ??
          json['program_short_name']?.toString() ??
          json['program_name']?.toString() ??
          json['course_year_name']?.toString() ??
          json['class_name']?.toString() ??
          '',
      percentage: json['percentage'] == null
          ? null
          : (json['percentage'] is num
                ? (json['percentage'] as num).toDouble()
                : double.tryParse('${json['percentage']}')),
      grade:
          json['overall_grade']?.toString() ?? json['grade']?.toString() ?? '',
      rank: json['rank']?.toString() ?? '',
      result:
          json['result']?.toString() ?? json['result_status']?.toString() ?? '',
      subjects: [
        for (final r in rows.whereType<Map<dynamic, dynamic>>())
          GradeCardSubject.fromJson(Map<String, dynamic>.from(r)),
      ],
    );
  }

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// One row in the faculty marks-entry grid.
class MarksGridRow {
  MarksGridRow({
    required this.studentPk,
    required this.studentId,
    required this.rollNumber,
    required this.name,
    this.entryId,
    this.marks,
    this.isAbsent = false,
    this.remarks = '',
    this.status = 'entered',
  });

  final int studentPk;
  final String studentId;
  final String rollNumber;
  final String name;

  /// Existing entry id (null → will bulk-create).
  final int? entryId;
  double? marks;
  bool isAbsent;
  String remarks;
  final String status;
}

/// Exams & results data access (all endpoints role-scoped server-side).
class ExamRepository {
  ExamRepository(this._dio);

  final Dio _dio;

  /// Hall tickets (students see only their own).
  Future<List<HallTicketItem>> hallTickets() => fetchAllPages(
    _dio,
    '/examination/hall-tickets/',
    fromJson: HallTicketItem.fromJson,
  );

  /// Marks entries, optionally scoped to one exam schedule.
  Future<List<MarksEntryItem>> marks({int? examScheduleId}) async {
    try {
      return await fetchAllPages(
        _dio,
        '/examination/marks-entries/',
        queryParameters: {'exam_schedule': ?examScheduleId},
        fromJson: MarksEntryItem.fromJson,
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// Exam types (id → maximum marks). Auth-only on the server, so faculty
  /// can resolve a schedule's max even when no marks entries exist yet.
  Future<List<ExamTypeItem>> examTypes() async {
    try {
      return await fetchAllPages(
        _dio,
        '/examination/exam-types/',
        fromJson: ExamTypeItem.fromJson,
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// Bulk-creates or bulk-updates marks for one schedule.
  ///
  /// Payload shape per `MarksEntryBulkCreateSerializer`:
  /// `{exam_schedule_id, marks_list: [{student_id_val, marks_obtained,
  /// is_absent, remarks}]}` — create via POST, update via PUT on the same
  /// body (`MarksEntryBulkUpdateView.put` reuses the create serializer).
  ///
  /// `marks_obtained` is a required field server-side (null is rejected
  /// with 400) and the model enforces `absent ⇒ marks == 0`, so absent
  /// rows are sent as `'0'`.
  Future<void> saveMarks({
    required int examScheduleId,
    required List<MarksGridRow> rows,
    required bool update,
  }) async {
    final missing = rows.where((r) => !r.isAbsent && r.marks == null).length;
    if (missing > 0) {
      throw ApiException(
        'Enter marks for $missing student${missing == 1 ? '' : 's'} '
        '(or mark absent) before saving.',
        statusCode: 400,
      );
    }
    final marksList = [
      for (final r in rows)
        {
          'student_id_val': r.studentId,
          'marks_obtained': r.isAbsent ? '0' : '${r.marks}',
          'is_absent': r.isAbsent,
          'remarks': r.remarks,
        },
    ];
    try {
      await _dio.request(
        update
            ? '/examination/marks-entries/bulk-update/'
            : '/examination/marks-entries/bulk-create/',
        data: {'exam_schedule_id': examScheduleId, 'marks_list': marksList},
        options: Options(method: update ? 'PUT' : 'POST'),
      );
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// The caller-student's grade card (server accepts the student pk as
  /// `student_result_id` and falls back to the latest card).
  ///
  /// Collision guard: the endpoint first tries `GradeCard.id ==
  /// student_result_id`, so a card whose own id equals this student's pk
  /// would be returned for the wrong student. The response's `student`
  /// pk is verified before returning.
  Future<GradeCard?> gradeCard(int studentPk) async {
    try {
      final res = await _dio.get(
        '/result/grade-cards/student-grade-card/',
        queryParameters: {'student_result_id': studentPk},
      );
      final raw = Map<String, dynamic>.from(res.data as Map);
      final returnedStudent = _intOrNull(raw['student']);
      if (returnedStudent != null && returnedStudent != studentPk) {
        return null;
      }
      return GradeCard.fromJson(raw);
    } on DioException catch (e) {
      if (e.response?.statusCode == 404 || e.response?.statusCode == 400) {
        return null;
      }
      rethrow;
    }
  }

  static int? _intOrNull(dynamic v) =>
      v == null ? null : (v is int ? v : int.tryParse('$v'));
}

final examRepositoryProvider = Provider<ExamRepository>((ref) {
  ref.keepAlive();
  return ExamRepository(ref.watch(dioProvider));
});

/// Exam schedules (shared with the assignments repo endpoint).
final examSchedulesProvider = FutureProvider<List<ExamScheduleItem>>((ref) {
  ref.keepAlive();
  return ref.watch(assignmentRepositoryProvider).examSchedules();
});

/// Exam types, cached for the session — used to know each schedule's max
/// marks on the marks-entry page even when no entries exist yet.
final examTypesProvider = FutureProvider<List<ExamTypeItem>>((ref) {
  ref.keepAlive();
  return ref.watch(examRepositoryProvider).examTypes();
});

/// Hall tickets for the current student.
final hallTicketsProvider = FutureProvider<List<HallTicketItem>>((ref) {
  ref.keepAlive();
  return ref.watch(examRepositoryProvider).hallTickets();
});

/// The current student's approved marks.
final myMarksProvider = FutureProvider<List<MarksEntryItem>>((ref) {
  ref.keepAlive();
  return ref.watch(examRepositoryProvider).marks();
});

/// The current student's grade card.
final gradeCardProvider = FutureProvider<GradeCard?>((ref) {
  final user = ref.watch(authUserProvider);
  final pk = user?.studentProfile?.id;
  if (pk == null) return Future<GradeCard?>.value(null);
  return ref.watch(examRepositoryProvider).gradeCard(pk);
});
