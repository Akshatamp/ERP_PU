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

/// A source document attached to an Excel timetable import that populated
/// a section — the "Source documents" gallery mirrors the web View
/// Timetable attachments. Files are streamed through the authenticated
/// `timetable-import-batch-file` endpoint (never raw `/media/`).
class TimetableAttachment {
  const TimetableAttachment({
    required this.id,
    required this.sourceFilename,
    required this.academicYearLabel,
    this.createdAt,
    this.hasImage = false,
    this.hasPdf = false,
  });

  final int id;
  final String sourceFilename;
  final String academicYearLabel;
  final String? createdAt;
  final bool hasImage;
  final bool hasPdf;

  factory TimetableAttachment.fromJson(Map<String, dynamic> json) =>
      TimetableAttachment(
        id: _int(json['id']),
        sourceFilename: json['source_filename']?.toString() ?? '',
        academicYearLabel: json['academic_year_label']?.toString() ?? '',
        createdAt: json['created_at']?.toString(),
        hasImage: json['has_image'] == true,
        hasPdf: json['has_pdf'] == true,
      );

  /// Authenticated file URL for [kind] (`image` | `pdf`), resolved against
  /// the dio base URL. [sectionId] satisfies the server's section guard.
  String fileUrl(String kind, int sectionId) =>
      '/timetable/timetable-entries/import/batches/$id/$kind/'
      '?section_id=$sectionId';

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
      // The section view embeds a reserved `attachments` key (source
      // documents) alongside the week — never register it as a day.
      if (code == 'attachments' || raw is! List) return;
      final cells = raw
          .whereType<Map<String, dynamic>>()
          .map(TimetableCell.fromJson)
          .toList(growable: false);
      days.add(TimetableDay(code: code, cells: cells));
    });
    return days;
  }

  /// Source documents for a section's imported timetable
  /// (`timetable-entries/import/batches/`). The endpoint only returns
  /// imports that actually carry an image or PDF file.
  Future<List<TimetableAttachment>> attachmentsForSection({
    required int sectionId,
    required int academicYearId,
  }) async {
    final res = await _dio.get(
      '/timetable/timetable-entries/import/batches/',
      queryParameters: {'section_id': sectionId, 'academic_year_id': academicYearId},
    );
    final list = res.data is List ? res.data as List : const [];
    return list
        .whereType<Map<String, dynamic>>()
        .map(TimetableAttachment.fromJson)
        .toList(growable: false);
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

/// Student's section source documents (timetable import images/PDFs).
final studentTimetableAttachmentsProvider =
    FutureProvider<List<TimetableAttachment>>((ref) async {
      final user = ref.watch(authUserProvider);
      final sectionId = user?.studentProfile?.currentSectionId;
      final ayId = user?.studentProfile?.academicYearId;
      if (sectionId == null || ayId == null) return const [];
      return ref
          .watch(timetableRepositoryProvider)
          .attachmentsForSection(sectionId: sectionId, academicYearId: ayId);
    });

/// An attachment plus one allocated section it covers — the section id is
/// sent to the file endpoint's access guard so faculty can open documents
/// they fetched. (Each attachment already covers every section it was
/// fetched for.)
class SectionTimetableAttachment {
  const SectionTimetableAttachment({
    required this.attachment,
    required this.sectionId,
  });

  final TimetableAttachment attachment;
  final int sectionId;
}

/// Faculty's source documents across every allocated section, deduped by
/// upload (the same import can cover several allocations).
final facultyTimetableAttachmentsProvider =
    FutureProvider<List<SectionTimetableAttachment>>((ref) async {
      final sections = await ref.watch(allocatedSectionsProvider.future);
      final repo = ref.watch(timetableRepositoryProvider);
      final pairs = <(AllocatedSection, Future<List<TimetableAttachment>>)>[
        for (final s in sections)
          if (s.academicYearId != null)
            (
              s,
              repo.attachmentsForSection(
                sectionId: s.id,
                academicYearId: s.academicYearId!,
              ),
            ),
      ];
      final results = await Future.wait([for (final p in pairs) p.$2]);
      final byId = <int, SectionTimetableAttachment>{};
      for (final (i, list) in results.indexed) {
        final sectionId = pairs[i].$1.id;
        for (final a in list) {
          byId.putIfAbsent(
            a.id,
            () => SectionTimetableAttachment(
              attachment: a,
              sectionId: sectionId,
            ),
          );
        }
      }
      return byId.values.toList(growable: false);
    });
