import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/dio_client.dart';
import '../../academic/data/academic_repository.dart';
import '../../auth/presentation/auth_controller.dart';

/// One period cell in the weekly grid.
class TimetableCell {
  const TimetableCell({
    required this.id,
    required this.slot,
    required this.subject,
    this.code,
    this.person,
    this.room,
  });

  final int id;
  final String slot;

  /// Subject name.
  final String subject;

  /// Subject code, e.g. "CS101".
  final String? code;

  /// Faculty name (student view) or section name (faculty view).
  final String? person;

  final String? room;

  factory TimetableCell.fromJson(Map<String, dynamic> json) => TimetableCell(
    id: _int(json['id']),
    slot: json['slot']?.toString() ?? '',
    subject: json['subject']?.toString() ?? '',
    code: json['subject_code']?.toString(),
    person: (json['faculty'] ?? json['section'])?.toString(),
    room: json['room']?.toString(),
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// One day of the week with its period cells, in backend order.
class TimetableDay {
  const TimetableDay({required this.code, required this.cells});

  /// Backend day code — `monday`, `tuesday`, ... (custom column codes pass
  /// through unchanged).
  final String code;

  final List<TimetableCell> cells;

  /// Display label (`monday` → `Monday`; custom codes render as-is).
  String get label {
    final s = code.replaceAll('-', ' ').trim();
    if (s.isEmpty) return code;
    return s[0].toUpperCase() + s.substring(1);
  }

  /// `monday` ← `DateTime.monday` — used for "today" highlighting.
  static String codeForWeekday(int weekday) => const [
    'monday', // DateTime.monday == 1
    'tuesday',
    'wednesday',
    'thursday',
    'friday',
    'saturday',
    'sunday',
  ][weekday - 1];
}

/// Student + faculty weekly timetable.
class TimetableRepository {
  TimetableRepository(this._dio);

  final Dio _dio;

  /// Student's section timetable (server filters electives to the
  /// student's own registrations).
  Future<List<TimetableDay>> forStudent({
    required int sectionId,
    required int academicYearId,
  }) => _fetch({'section_id': sectionId, 'academic_year_id': academicYearId});

  /// Faculty's timetable via `/timetable/timetable/by-faculty/` — one call
  /// per academic year their allocations span (the endpoint requires an
  /// explicit year), merged and deduped by entry id.
  Future<List<TimetableDay>> forFaculty({
    required int facultyUserId,
    required List<int> academicYearIds,
  }) async {
    if (academicYearIds.isEmpty) return const [];
    final weeks = await Future.wait([
      for (final ay in academicYearIds)
        _fetch(
          {'faculty_id': '$facultyUserId', 'academic_year_id': '$ay'},
          byFaculty: true,
        ),
    ]);
    final merged = <String, List<TimetableCell>>{};
    final dayOrder = <String>[];
    final seen = <int>{};
    for (final week in weeks) {
      for (final day in week) {
        if (!merged.containsKey(day.code)) {
          dayOrder.add(day.code);
          merged[day.code] = [];
        }
        merged[day.code]!.addAll([
          for (final c in day.cells)
            if (seen.add(c.id)) c,
        ]);
      }
    }
    return [
      for (final code in dayOrder)
        TimetableDay(code: code, cells: merged[code] ?? const []),
    ];
  }

  Future<List<TimetableDay>> _fetch(
    Map<String, dynamic> query, {
    bool byFaculty = false,
  }) async {
    final res = await _dio.get(
      byFaculty
          ? '/timetable/timetable/by-faculty/'
          : '/timetable/timetable/by-section/',
      queryParameters: query,
    );
    final data = res.data;
    if (data is! Map<String, dynamic>) return const [];

    final days = <TimetableDay>[];
    data.forEach((code, raw) {
      final cells = (raw as List? ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(TimetableCell.fromJson)
          .toList(growable: false);
      days.add(TimetableDay(code: code, cells: cells));
    });
    return days;
  }

  /// Today's cells for [query] — dashboards show these on the home tab.
  static List<TimetableCell> cellsForDay(
    List<TimetableDay> days,
    DateTime now,
  ) {
    final code = TimetableDay.codeForWeekday(now.weekday);
    for (final day in days) {
      if (day.code == code) return day.cells;
    }
    return const [];
  }
}

final timetableRepositoryProvider = Provider<TimetableRepository>((ref) {
  ref.keepAlive();
  return TimetableRepository(ref.watch(dioProvider));
});

/// Student's week (their own section + academic year from the profile —
/// NOT the global "current" year, which can differ from where the section's
/// published entries actually live).
final studentTimetableProvider = FutureProvider<List<TimetableDay>>((
  ref,
) async {
  ref.keepAlive();
  final user = ref.watch(authUserProvider);
  final sectionId = user?.studentProfile?.currentSectionId;
  // Await the future — `.value` is null while the provider is still
  // loading, which silently blanked the timetable on a cold start.
  final currentAy = await ref.watch(currentAcademicYearProvider.future);
  final ayId = user?.studentProfile?.academicYearId ?? currentAy?.id;
  if (sectionId == null || ayId == null) return const [];
  return ref
      .watch(timetableRepositoryProvider)
      .forStudent(sectionId: sectionId, academicYearId: ayId);
});

/// Faculty's week across their allocated sections' academic years.
final facultyTimetableProvider = FutureProvider<List<TimetableDay>>((
  ref,
) async {
  ref.keepAlive();
  final user = ref.watch(authUserProvider);
  final facultyId = user?.id;
  if (facultyId == null) return const [];
  final sections = await ref.watch(allocatedSectionsProvider.future);
  final ayIds = sections
      .map((s) => s.academicYearId)
      .whereType<int>()
      .toSet()
      .toList();
  if (ayIds.isEmpty) {
    // Allocations without a resolvable year — fall back to the current one.
    final currentAy = await ref.watch(currentAcademicYearProvider.future);
    final ay = currentAy?.id;
    if (ay == null) return const [];
    return ref
        .watch(timetableRepositoryProvider)
        .forFaculty(facultyUserId: facultyId, academicYearIds: [ay]);
  }
  return ref
      .watch(timetableRepositoryProvider)
      .forFaculty(facultyUserId: facultyId, academicYearIds: ayIds);
});

/// Today's cells for the logged-in user (dashboard card).
final todayClassesProvider = FutureProvider<List<TimetableCell>>((ref) async {
  final user = ref.watch(authUserProvider);
  if (user == null) return const [];
  final days = user.isStudent
      ? await ref.watch(studentTimetableProvider.future)
      : await ref.watch(facultyTimetableProvider.future);
  return TimetableRepository.cellsForDay(days, DateTime.now());
});
