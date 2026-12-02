import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/files/file_service.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/network/paginated.dart';

/// Human label for an assignment type (`assignment_type` in the API).
String assignmentTypeLabel(String raw) {
  const labels = {
    'homework': 'Homework',
    'lab': 'Lab',
    'project': 'Project',
    'presentation': 'Presentation',
    'quiz': 'Quiz',
    'other': 'Other',
    'classwork': 'Classwork',
    'research': 'Research',
  };
  return labels[raw] ??
      raw.replaceAll('_', ' ').replaceFirstMapped(
        RegExp('^[a-z]'),
        (m) => m.group(0)!.toUpperCase(),
      );
}

/// An assignment row (list serializer + `my-assignments` union shape).
class AssignmentItem {
  const AssignmentItem({
    required this.id,
    required this.title,
    required this.description,
    required this.subjectCode,
    required this.subjectName,
    required this.sectionName,
    required this.facultyName,
    required this.dueDate,
    required this.status,
    required this.type,
    required this.maxMarks,
    required this.totalSubmissions,
    required this.attachmentUrl,
    required this.courseSubjectId,
    required this.sectionId,
    required this.academicYearId,
    required this.isPublished,
    required this.submissionStatus,
    required this.marksObtained,
    required this.feedback,
  });

  final int id;
  final String title;
  final String description;
  final String subjectCode;
  final String subjectName;
  final String sectionName;
  final String facultyName;
  final String? dueDate;
  final String status;
  final String type;
  final double maxMarks;
  final int totalSubmissions;
  final String? attachmentUrl;
  final int? courseSubjectId;
  final int? sectionId;
  final int? academicYearId;
  final bool isPublished;

  /// From `my-assignments`: `not_submitted` / `submitted` / `late` /
  /// `evaluated`.
  final String submissionStatus;
  final double? marksObtained;
  final String feedback;

  factory AssignmentItem.fromJson(Map<String, dynamic> json) => AssignmentItem(
    id: _int(json['id']),
    title: json['title'] as String? ?? '',
    description: json['description'] as String? ?? '',
    subjectCode: json['subject_code']?.toString() ?? '',
    subjectName: json['subject_name']?.toString() ?? '',
    sectionName: json['section_name']?.toString() ?? '',
    facultyName: json['faculty_name']?.toString() ?? '',
    dueDate: json['due_date']?.toString(),
    status: json['status']?.toString() ?? 'published',
    type: json['assignment_type']?.toString() ?? 'homework',
    maxMarks: _dbl(json['max_marks']),
    totalSubmissions: _int(json['total_submissions']),
    attachmentUrl: json['attachment']?.toString(),
    courseSubjectId: _intOrNull(json['course_subject']),
    sectionId: _intOrNull(json['section']),
    academicYearId: _intOrNull(json['academic_year']),
    isPublished:
        json['is_published'] == true ||
        json['status']?.toString() == 'published',
    submissionStatus: json['submission_status']?.toString() ?? 'not_submitted',
    marksObtained: _dblOrNull(json['marks_obtained']),
    feedback: json['feedback']?.toString() ?? '',
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static int? _intOrNull(dynamic v) =>
      v == null ? null : (v is int ? v : int.tryParse('$v'));

  static double _dbl(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v') ?? 0;

  static double? _dblOrNull(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v');
}

/// A student's submission (faculty view + student's own).
class SubmissionItem {
  const SubmissionItem({
    required this.id,
    required this.assignmentId,
    required this.assignmentTitle,
    required this.studentPk,
    required this.studentId,
    required this.studentName,
    required this.status,
    required this.marks,
    required this.submissionText,
    required this.attachmentUrl,
    required this.feedback,
    required this.submittedAt,
  });

  final int id;
  final int assignmentId;
  final String assignmentTitle;
  final int studentPk;
  final String studentId;
  final String studentName;
  final String status;
  final double? marks;
  final String submissionText;
  final String? attachmentUrl;
  final String feedback;
  final String? submittedAt;

  factory SubmissionItem.fromJson(Map<String, dynamic> json) => SubmissionItem(
    id: _int(json['id']),
    assignmentId: _int(json['assignment']),
    assignmentTitle: json['assignment_title']?.toString() ?? '',
    studentPk: _int(json['student']),
    studentId: json['student_id']?.toString() ?? '',
    studentName: json['student_name']?.toString() ?? '',
    status: json['status']?.toString() ?? 'submitted',
    marks: _dblOrNull(json['marks']),
    submissionText: json['submission_text']?.toString() ?? '',
    attachmentUrl: json['attachment']?.toString(),
    feedback: json['feedback']?.toString() ?? '',
    submittedAt: json['submitted_at']?.toString(),
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static double? _dblOrNull(dynamic v) =>
      v is num ? v.toDouble() : double.tryParse('$v');
}

/// Exam schedule row (`/examination/exam-schedules/`).
class ExamScheduleItem {
  const ExamScheduleItem({
    required this.id,
    required this.examTypeName,
    required this.subjectName,
    required this.subjectCode,
    required this.sectionName,
    required this.date,
    required this.start,
    required this.end,
    required this.room,
    required this.status,
    this.sectionId,
    this.examTypeId,
    this.maxMarks,
    this.passMarks,
    this.examDurationMinutes,
  });

  final int id;
  final String examTypeName;
  final String subjectName;
  final String subjectCode;
  final String sectionName;
  final String? date;
  final String? start;
  final String? end;
  final String? room;
  final String status;

  /// Section id — drives the marks-entry roster lookup.
  final int? sectionId;
  final int? examTypeId;
  final double? maxMarks;
  final double? passMarks;
  final int? examDurationMinutes;

  factory ExamScheduleItem.fromJson(Map<String, dynamic> json) =>
      ExamScheduleItem(
        id: _int(json['id']),
        examTypeName: json['exam_type_name']?.toString() ?? '',
        subjectName: json['subject_name']?.toString() ?? '',
        subjectCode: json['subject_code']?.toString() ?? '',
        sectionName: json['section_name']?.toString() ?? '',
        date: json['exam_date']?.toString(),
        start: json['start_time']?.toString(),
        end: json['end_time']?.toString(),
        room: json['classroom_number']?.toString(),
        status: json['status']?.toString() ?? 'scheduled',
        sectionId: _intOrNull(json['section']),
        examTypeId: _intOrNull(json['exam_type']),
        maxMarks: _dblOrNull(json['max_marks']),
        passMarks: _dblOrNull(json['pass_marks']),
        examDurationMinutes: _intOrNull(json['exam_duration_minutes']),
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static int? _intOrNull(dynamic v) =>
      v == null ? null : (v is int ? v : int.tryParse('$v'));

  static double? _dblOrNull(dynamic v) =>
      v == null ? null : (v is num ? v.toDouble() : double.tryParse('$v'));
}

/// Read/write access to assignments, submissions and exam schedules.
class AssignmentRepository {
  AssignmentRepository(this._dio, this._files);

  final Dio _dio;
  final FileService _files;

  /// Student's assignments with submission state (bare JSON array).
  Future<List<AssignmentItem>> myAssignments() async {
    final res = await _dio.get('/assignment/my-assignments/');
    final list = res.data is List ? res.data as List : const [];
    return list
        .whereType<Map<String, dynamic>>()
        .map(AssignmentItem.fromJson)
        .toList(growable: false);
  }

  /// Faculty's assignments (JWT-scoped server-side).
  Future<List<AssignmentItem>> facultyAssignments() => fetchAllPages(
    _dio,
    '/assignment/assignments/',
    fromJson: AssignmentItem.fromJson,
  );

  /// Creates an assignment (multipart — server accepts an attachment).
  Future<void> createAssignment({
    required String title,
    required String description,
    required int courseSubjectId,
    required int sectionId,
    required int academicYearId,
    required String type,
    required double maxMarks,
    required String dueDateIso,
    String? filePath,
    bool publish = true,
  }) async {
    final form = FormData();
    form.fields.addAll([
      MapEntry('title', title),
      MapEntry('description', description),
      MapEntry('course_subject', '$courseSubjectId'),
      MapEntry('section', '$sectionId'),
      MapEntry('academic_year', '$academicYearId'),
      MapEntry('assignment_type', type),
      MapEntry('max_marks', '$maxMarks'),
      MapEntry('due_date', dueDateIso),
      MapEntry('is_published', publish ? 'true' : 'false'),
      MapEntry('status', publish ? 'published' : 'draft'),
    ]);
    if (filePath != null) {
      form.files.add(
        MapEntry('attachment', await MultipartFile.fromFile(filePath)),
      );
    }
    await _dio.post('/assignment/assignments/', data: form);
  }

  /// Publishes a draft assignment.
  Future<void> publish(int id) =>
      _dio.post('/assignment/assignments/$id/publish/');

  /// Updates an assignment (multipart fields as edited; the attachment
  /// is left untouched when no new file is picked).
  ///
  /// PATCH (partial) — a full PUT requires every FK. The server's
  /// `validate()` also reads `attrs['course_subject']` unguarded, so
  /// the subject id MUST be sent on every update; the edit list does
  /// not include FK ids, so the detail is fetched first (mirrors the
  /// web modal which PUTs the full form).
  Future<void> updateAssignment({
    required int id,
    required String title,
    required String description,
    required String type,
    required double maxMarks,
    required String dueDateIso,
    required bool publish,
    String? status,
    String? filePath,
  }) async {
    final det = await _dio.get('/assignment/assignments/$id/');
    final existing =
        det.data is Map<String, dynamic>
            ? det.data as Map<String, dynamic>
            : const <String, dynamic>{};
    final form = FormData();
    form.fields.addAll([
      MapEntry('title', title),
      MapEntry('description', description),
      MapEntry('assignment_type', type),
      MapEntry('max_marks', '$maxMarks'),
      MapEntry('due_date', dueDateIso),
      MapEntry('is_published', publish ? 'true' : 'false'),
      MapEntry('status', status ?? (publish ? 'published' : 'draft')),
      if (existing['course_subject'] != null)
        MapEntry('course_subject', '${existing['course_subject']}'),
      if (existing['section'] != null)
        MapEntry('section', '${existing['section']}'),
      if (existing['academic_year'] != null)
        MapEntry('academic_year', '${existing['academic_year']}'),
    ]);
    if (filePath != null) {
      form.files.add(
        MapEntry('attachment', await MultipartFile.fromFile(filePath)),
      );
    }
    await _dio.patch('/assignment/assignments/$id/', data: form);
  }

  /// Deletes an assignment (cascades its submissions server-side).
  Future<void> deleteAssignment(int id) =>
      _dio.delete('/assignment/assignments/$id/');

  /// Submissions for one assignment (faculty grading view).
  Future<List<SubmissionItem>> submissions(int assignmentId) => fetchAllPages(
    _dio,
    '/assignment/assignment-submissions/',
    queryParameters: {'assignment': assignmentId},
    fromJson: SubmissionItem.fromJson,
  );

  /// Authenticated download URL for a submission's attached document.
  String submissionDownloadUrl(SubmissionItem s) =>
      '/assignment/assignment-submissions/${s.id}/download/';

  /// Downloads and opens the student's submitted document with the platform
  /// viewer, falling back to the share sheet when no handler exists.
  Future<void> openSubmission(SubmissionItem s) {
    // The serializer returns a relative /media/... path — use its tail as a
    // friendly filename; the DRF download endpoint serves the bytes.
    final raw = s.attachmentUrl ?? '';
    final name = raw.split('/').last.split('?').first;
    return _files.downloadAndOpen(
      submissionDownloadUrl(s),
      fileName: name.isEmpty ? 'submission' : Uri.decodeComponent(name),
    );
  }

  /// Submits the student's work (multipart with optional file).
  Future<void> submit({
    required int assignmentId,
    required int studentPk,
    required String text,
    String? filePath,
  }) async {
    final form = FormData();
    form.fields.addAll([
      MapEntry('assignment', '$assignmentId'),
      MapEntry('submission_text', text),
    ]);
    if (filePath != null) {
      form.files.add(
        MapEntry('attachment', await MultipartFile.fromFile(filePath)),
      );
    }
    await _dio.post('/assignment/assignment-submissions/', data: form);
  }

  /// Faculty grades a submission.
  Future<void> evaluate({
    required int submissionId,
    required double marks,
    required String feedback,
  }) => _dio.post(
    '/assignment/assignment-submissions/$submissionId/evaluate/',
    data: {'marks': marks, 'feedback': feedback},
  );

  /// Exam schedules (auto-scoped by role server-side).
  Future<List<ExamScheduleItem>> examSchedules() => fetchAllPages(
    _dio,
    '/examination/exam-schedules/',
    fromJson: ExamScheduleItem.fromJson,
  );
}

final assignmentRepositoryProvider = Provider<AssignmentRepository>((ref) {
  ref.keepAlive();
  return AssignmentRepository(
    ref.watch(dioProvider),
    ref.watch(fileServiceProvider),
  );
});

/// Student's assignments (dashboard + list tab).
final myAssignmentsProvider = FutureProvider<List<AssignmentItem>>((ref) {
  ref.keepAlive();
  return ref.watch(assignmentRepositoryProvider).myAssignments();
});

/// Faculty's assignments.
final facultyAssignmentsProvider = FutureProvider<List<AssignmentItem>>((ref) {
  ref.keepAlive();
  return ref.watch(assignmentRepositoryProvider).facultyAssignments();
});
