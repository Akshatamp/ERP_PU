import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/dio_client.dart';
import '../../../core/network/paginated.dart';

/// Minimal academic-years model (only the fields the app renders).
class AcademicYear {
  const AcademicYear({
    required this.id,
    required this.year,
    this.isCurrent = false,
  });

  final int id;
  final String year;
  final bool isCurrent;

  factory AcademicYear.fromJson(Map<String, dynamic> json) => AcademicYear(
    id: (json['id'] is int)
        ? json['id'] as int
        : int.tryParse('${json['id']}') ?? 0,
    year: json['year']?.toString() ?? '',
    isCurrent: json['is_current'] == true,
  );
}

/// A section the faculty is allocated to (`academic/faculty-allocated-sections/`).
class AllocatedSection {
  const AllocatedSection({
    required this.id,
    required this.name,
    required this.courseYearName,
    required this.programName,
    this.programShortName = '',
    this.programId,
    this.studentCount = 0,
    this.academicYearId,
  });

  final int id;
  final String name;
  final String courseYearName;
  final String programName;

  /// Backend `program.short_name` (e.g. `PCMB`).
  final String programShortName;
  final int? programId;
  final int studentCount;
  final int? academicYearId;

  /// e.g. "PCMB · Year 1 · A" (short name preferred, full as fallback).
  String get fullName =>
      '${programShortName.isNotEmpty ? programShortName : programName} · '
      '$courseYearName · $name';

  factory AllocatedSection.fromJson(Map<String, dynamic> json) =>
      AllocatedSection(
        id: json['id'] is int
            ? json['id'] as int
            : int.tryParse('${json['id']}') ?? 0,
        name: json['name']?.toString() ?? '',
        courseYearName: json['course_year_name']?.toString() ?? '',
        programName: json['program_name']?.toString() ?? '',
        programShortName: json['program_short_name']?.toString() ??
            json['course_year_program']?.toString() ??
            '',
        programId: json['program_id'] is int
            ? json['program_id'] as int
            : int.tryParse('${json['program_id']}'),
        studentCount: json['current_count'] is int
            ? json['current_count'] as int
            : int.tryParse('${json['current_count']}') ?? 0,
        academicYearId: json['academic_year'] is int
            ? json['academic_year'] as int
            : int.tryParse('${json['academic_year']}'),
      );
}

/// One subject allocated to faculty (from `academic/faculty-subject-allocations/`).
class FacultyAllocation {
  const FacultyAllocation({
    required this.id,
    required this.courseSubjectId,
    required this.subjectCode,
    required this.subjectName,
    required this.sectionId,
    required this.sectionName,
    required this.academicYearId,
    this.courseYearId,
    this.yearName,
    this.yearNumber,
    this.programName,
    this.academicYearYear,
    this.isElective = false,
  });

  final int id;
  final int courseSubjectId;
  final String subjectCode;
  final String subjectName;
  final int sectionId;
  final String sectionName;
  final int academicYearId;

  /// Course year (the `CourseYear`) the subject belongs to.
  final int? courseYearId;
  final String? yearName;
  final int? yearNumber;
  final String? programName;
  final String? academicYearYear;
  final bool isElective;

  /// e.g. "DBMS · Year 2".
  String get yearLabel {
    final parts = <String>[
      if (programName != null && programName!.trim().isNotEmpty)
        programName!.trim(),
      if (yearName != null && yearName!.trim().isNotEmpty)
        yearName!.trim()
      else if (yearNumber != null)
        'Year $yearNumber'
      else if (academicYearYear != null && academicYearYear!.trim().isNotEmpty)
        academicYearYear!.trim(),
    ];
    final joined = parts.join(' · ');
    return joined.trim().isEmpty
        ? (yearNumber != null
              ? 'Year $yearNumber'
              : (academicYearYear ?? courseYearId?.toString() ?? ''))
        : joined;
  }

  factory FacultyAllocation.fromJson(Map<String, dynamic> json) =>
      FacultyAllocation(
        id: _int(json['id']),
        courseSubjectId: _int(json['course_subject']),
        subjectCode: json['course_subject_code']?.toString() ?? '',
        subjectName: json['course_subject_name']?.toString() ?? '',
        sectionId: _int(json['section']),
        sectionName: json['section_name']?.toString() ?? '',
        academicYearId: _int(json['academic_year']),
        courseYearId: _intOrNull(json['course_year']),
        yearName: json['year_name']?.toString(),
        yearNumber: _intOrNull(json['year_number']),
        programName: json['program_name']?.toString(),
        academicYearYear: json['academic_year_year']?.toString(),
        isElective: json['course_subject_is_elective'] == true,
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static int? _intOrNull(dynamic v) =>
      v == null ? null : (v is int ? v : int.tryParse('$v'));
}

/// Read-only data access for academic structure + faculty allocations.
class AcademicRepository {
  AcademicRepository(this._dio);

  final Dio _dio;

  /// All academic years (paginated endpoint, we take page 1 @100).
  Future<List<AcademicYear>> academicYears() async {
    final res = await _dio.get(
      '/academic/academic-years/',
      queryParameters: {'page_size': 100},
    );
    final page = Paginated.parse(res.data, AcademicYear.fromJson);
    return page.items;
  }

  /// The current academic year, or the first listed as a fallback.
  Future<AcademicYear?> currentAcademicYear() async {
    final years = await academicYears();
    for (final y in years) {
      if (y.isCurrent) return y;
    }
    return years.isEmpty ? null : years.first;
  }

  /// Sections allocated to the current faculty (or all sections for admins).
  Future<List<AllocatedSection>> allocatedSections() async {
    final res = await _dio.get('/academic/faculty-allocated-sections/');
    final results = res.data is Map && res.data['results'] is List
        ? res.data['results'] as List
        : const [];
    return results
        .whereType<Map<String, dynamic>>()
        .map(AllocatedSection.fromJson)
        .toList(growable: false);
  }

  /// The faculty's subject allocations (auto-scoped by role server-side).
  Future<List<FacultyAllocation>> myAllocations() async {
    final res = await _dio.get(
      '/academic/faculty-subject-allocations/',
      queryParameters: {'page_size': 100},
    );
    final page = Paginated.parse(res.data, FacultyAllocation.fromJson);
    return page.items;
  }

  /// The caller-student's subjects, sourced from the section's published
  /// timetable (`/student/my-subjects/`).
  Future<List<MySubjectRow>> mySubjects() async {
    final res = await _dio.get('/student/my-subjects/');
    return Paginated.parse(res.data, MySubjectRow.fromJson).items;
  }

  /// Optional-language (elective) subjects for a course year
  /// (`/academic/course-subjects/?is_elective=true`).
  Future<List<ElectiveOption>> electiveOptions({
    required int courseYearId,
  }) async {
    final res = await _dio.get(
      '/academic/course-subjects/',
      queryParameters: {
        'course_year': courseYearId,
        'is_elective': 'true',
        'page_size': 100,
      },
    );
    return Paginated.parse(res.data, ElectiveOption.fromJson).items;
  }

  /// The caller-student's elective (language) selection, if any
  /// (`/enrollment/elective-selections/`).
  Future<ElectiveSelection?> electiveSelection() async {
    final res = await _dio.get('/enrollment/elective-selections/');
    final items = Paginated.parse(res.data, ElectiveSelection.fromJson).items;
    return items.isEmpty ? null : items.first;
  }

  /// Submits the elective (language) choice for HOD approval.
  Future<void> submitElectiveChoice({
    required int courseYearId,
    required int subjectId,
  }) async {
    await _dio.post(
      '/enrollment/elective-selections/',
      data: {'course_year': courseYearId, 'chosen_elective_subject': subjectId},
    );
  }
}

/// One row of `/student/my-subjects/`.
class MySubjectRow {
  const MySubjectRow({
    required this.code,
    required this.name,
    required this.status,
  });

  final String code;
  final String name;

  /// Usually `registered`.
  final String status;

  factory MySubjectRow.fromJson(Map<String, dynamic> json) => MySubjectRow(
    code: json['subject_code']?.toString() ?? '',
    name: json['subject_name']?.toString() ?? '',
    status: json['status']?.toString() ?? 'registered',
  );
}

/// An optional-language subject (`/academic/course-subjects/`).
class ElectiveOption {
  const ElectiveOption({
    required this.id,
    required this.code,
    required this.name,
  });

  final int id;
  final String code;
  final String name;

  factory ElectiveOption.fromJson(Map<String, dynamic> json) => ElectiveOption(
    id: (json['id'] is int)
        ? json['id'] as int
        : int.tryParse('${json['id']}') ?? 0,
    code: json['subject_code']?.toString() ?? '',
    name: json['subject_name']?.toString() ?? '',
  );
}

/// The student's elective choice (`/enrollment/elective-selections/`).
class ElectiveSelection {
  const ElectiveSelection({
    required this.id,
    required this.subjectName,
    required this.isApproved,
  });

  final int id;
  final String subjectName;
  final bool isApproved;

  factory ElectiveSelection.fromJson(Map<String, dynamic> json) =>
      ElectiveSelection(
        id: (json['id'] is int)
            ? json['id'] as int
            : int.tryParse('${json['id']}') ?? 0,
        subjectName: json['elective_subject_name']?.toString() ?? '',
        isApproved: json['is_approved'] == true,
      );
}

final academicRepositoryProvider = Provider<AcademicRepository>((ref) {
  ref.keepAlive();
  return AcademicRepository(ref.watch(dioProvider));
});

/// Current academic year — used to scope timetable/attendance/exam queries.
final currentAcademicYearProvider = FutureProvider<AcademicYear?>((ref) async {
  ref.keepAlive();
  return ref.watch(academicRepositoryProvider).currentAcademicYear();
});

/// All academic years, newest first — used to populate year filters.
final academicYearsProvider = FutureProvider<List<AcademicYear>>((ref) {
  ref.keepAlive();
  return ref.watch(academicRepositoryProvider).academicYears();
});

/// Faculty allocations, refreshed on invalidation.
final myAllocationsProvider = FutureProvider<List<FacultyAllocation>>((ref) {
  ref.keepAlive();
  return ref.watch(academicRepositoryProvider).myAllocations();
});

/// Allocated sections, refreshed on invalidation.
final allocatedSectionsProvider = FutureProvider<List<AllocatedSection>>((ref) {
  ref.keepAlive();
  return ref.watch(academicRepositoryProvider).allocatedSections();
});

/// The caller-student's subjects.
final mySubjectsProvider = FutureProvider<List<MySubjectRow>>((ref) {
  ref.keepAlive();
  return ref.watch(academicRepositoryProvider).mySubjects();
});

/// Elective (language) choices for a course year.
final electiveOptionsProvider =
    FutureProvider.family<List<ElectiveOption>, int>((ref, courseYearId) {
      ref.keepAlive();
      return ref
          .watch(academicRepositoryProvider)
          .electiveOptions(courseYearId: courseYearId);
    });

/// The caller-student's elective selection (null when none yet).
final electiveSelectionProvider = FutureProvider<ElectiveSelection?>((ref) {
  ref.keepAlive();
  return ref.watch(academicRepositoryProvider).electiveSelection();
});
