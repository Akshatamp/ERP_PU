import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/network/paginated.dart';
import '../../../core/network/paged_notifier.dart';

/// An event gallery image (`EventImageSerializer` — the `image` field is a
/// relative `/media/...` path resolved against [AppConfig.apiOrigin]).
class EventImageItem {
  const EventImageItem({required this.id, required this.image});

  final int id;
  final String image;

  factory EventImageItem.fromJson(Map<String, dynamic> json) =>
      EventImageItem(
        id: _int(json['id']),
        image: json['image']?.toString() ?? '',
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// An event row (`EventListSerializer` — what both list and detail return).
class EventItem {
  const EventItem({
    required this.id,
    required this.title,
    required this.description,
    required this.startAt,
    this.endAt,
    required this.venue,
    required this.status,
    required this.isGlobal,
    required this.targetRoles,
    required this.targetDepartments,
    required this.targetSections,
    required this.targetRoleNames,
    required this.targetDepartmentNames,
    required this.targetSectionNames,
    required this.images,
    required this.createdBy,
    required this.createdByName,
    this.publishedByName,
    this.publishedAt,
  });

  final int id;
  final String title;
  final String description;
  final String? startAt;
  final String? endAt;
  final String venue;
  final String status;
  final bool isGlobal;
  final List<int> targetRoles;
  final List<int> targetDepartments;
  final List<int> targetSections;
  final List<String> targetRoleNames;
  final List<String> targetDepartmentNames;
  final List<String> targetSectionNames;
  final List<EventImageItem> images;
  final int? createdBy;
  final String createdByName;
  final String? publishedByName;
  final String? publishedAt;

  bool get isPublished => status == 'published';

  /// Human audience description for details (e.g. "All institution" for
  /// global events, or "Faculty · Science" when targeted).
  String get audienceLabel {
    if (isGlobal) return 'All institution';
    final parts = <String>[
      ...targetRoleNames,
      ...targetDepartmentNames.map((d) => '$d department'),
      ...targetSectionNames.map((s) => 'Section $s'),
    ];
    return parts.isEmpty ? 'Specific audience' : parts.join(' · ');
  }

  factory EventItem.fromJson(Map<String, dynamic> json) => EventItem(
    id: _int(json['id']),
    title: json['title']?.toString() ?? '',
    description: json['description']?.toString() ?? '',
    startAt: json['start_at']?.toString(),
    endAt: json['end_at']?.toString(),
    venue: json['venue']?.toString() ?? '',
    status: json['status']?.toString() ?? 'draft',
    isGlobal: json['is_global'] == true,
    targetRoles: _intList(json['target_roles']),
    targetDepartments: _intList(json['target_departments']),
    targetSections: _intList(json['target_sections']),
    targetRoleNames: _strList(json['target_role_names']),
    targetDepartmentNames: _strList(json['target_department_names']),
    targetSectionNames: _strList(json['target_section_names']),
    images: _mapList(json['images']).map(EventImageItem.fromJson).toList(),
    createdBy: _intOrNull(json['created_by']),
    createdByName: json['created_by_name']?.toString() ?? '',
    publishedByName: json['published_by_name']?.toString(),
    publishedAt: json['published_at']?.toString(),
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;

  static int? _intOrNull(dynamic v) =>
      v == null ? null : (v is int ? v : int.tryParse('$v'));

  static List<int> _intList(dynamic v) => v is List
      ? [for (final i in v) _int(i)]
      : const [];

  static List<String> _strList(dynamic v) => v is List
      ? [for (final s in v) s?.toString() ?? '']
      : const [];

  static List<Map<String, dynamic>> _mapList(dynamic v) => v is List
      ? v.whereType<Map<String, dynamic>>().toList()
      : const [];
}

/// Audience picker option (role / department / section).
class EventOption {
  const EventOption({required this.id, required this.name, this.count});

  final int id;
  final String name;

  /// Role user count (roles only).
  final int? count;

  factory EventOption.fromJson(Map<String, dynamic> json) => EventOption(
    id: _int(json['id']),
    name: json['name']?.toString() ?? json['display_name']?.toString() ?? '',
    count: json['user_count'] is int ? json['user_count'] as int : null,
  );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// Audience-target options for the event form
/// (`/events/audience-options/` — staff only).
class EventAudienceOptions {
  const EventAudienceOptions({
    required this.institutionId,
    required this.institutionName,
    required this.roles,
    required this.departments,
    required this.sections,
  });

  final int institutionId;
  final String institutionName;
  final List<EventOption> roles;
  final List<EventOption> departments;
  final List<EventOption> sections;

  factory EventAudienceOptions.fromJson(Map<String, dynamic> json) {
    List<EventOption> parse(String key) {
      final raw = json[key];
      return raw is List
          ? raw
                .whereType<Map<String, dynamic>>()
                .map(EventOption.fromJson)
                .toList(growable: false)
          : const [];
    }

    return EventAudienceOptions(
      institutionId: _int(json['institution_id']),
      institutionName: json['institution_name']?.toString() ?? '',
      roles: parse('roles'),
      departments: parse('departments'),
      sections: parse('sections'),
    );
  }

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// Everything the event form collects (client-side payload for create/update).
class EventDraft {
  const EventDraft({
    required this.title,
    required this.description,
    required this.venue,
    required this.startAt,
    required this.endAt,
    this.isGlobal = false,
    this.targetRoles = const [],
    this.targetDepartments = const [],
    this.targetSections = const [],
    this.newImagePaths = const [],
    this.removeImageIds = const [],
  });

  final String title;
  final String description;
  final String venue;
  final DateTime startAt;

  /// Null clears the field server-side (multipart `end_at=` → null).
  final DateTime? endAt;
  final bool isGlobal;
  final List<int> targetRoles;
  final List<int> targetDepartments;
  final List<int> targetSections;

  /// Local files to upload (`images_upload`, repeated).
  final List<String> newImagePaths;

  /// Existing image ids to delete (`remove_images`, JSON-encoded list).
  final List<int> removeImageIds;

  static String _iso(DateTime d) {
    final l = d.toLocal();
    String p2(int v) => v.toString().padLeft(2, '0');
    return '${l.year.toString().padLeft(4, '0')}-${p2(l.month)}-${p2(l.day)}'
        'T${p2(l.hour)}:${p2(l.minute)}:${p2(l.second)}';
  }

  /// Multipart body. Array fields are JSON-encoded in a single field so the
  /// serializer's `to_internal_value` parses them (repeated form values for
  /// those keys would be collapsed and dropped).
  Future<FormData> toFormData() async {
    final form = FormData();
    form.fields.addAll([
      MapEntry('title', title),
      MapEntry('description', description),
      MapEntry('venue', venue),
      MapEntry('start_at', _iso(startAt)),
      MapEntry(
        'end_at',
        endAt == null ? '' : _iso(endAt!),
      ),
      MapEntry('is_global', isGlobal ? 'true' : 'false'),
      MapEntry('target_roles', jsonEncode(targetRoles)),
      MapEntry('target_departments', jsonEncode(targetDepartments)),
      MapEntry('target_sections', jsonEncode(targetSections)),
      if (removeImageIds.isNotEmpty)
        MapEntry('remove_images', jsonEncode(removeImageIds)),
    ]);
    for (final path in newImagePaths) {
      form.files.add(
        MapEntry('images_upload', await MultipartFile.fromFile(path)),
      );
    }
    return form;
  }
}

/// Read/write access to the events API (`/events/` — a plain DRF model
/// endpoint: `{count, next, previous, results}` pagination).
class EventRepository {
  EventRepository(this._dio);

  final Dio _dio;

  Future<Paginated<EventItem>> list({
    int page = 1,
    int pageSize = 20,
    String? status,
    String? query,
  }) async {
    final res = await _dio.get(
      '/events/',
      queryParameters: {
        'page': page,
        'page_size': pageSize,
        if (status != null && status.isNotEmpty) 'status': status,
        if (query != null && query.isNotEmpty) 'search': query,
      },
    );
    return Paginated.parse(res.data, EventItem.fromJson);
  }

  /// One event — needed before PATCH because the server requires every
  /// audience FK on update when it is not global.
  Future<EventItem> fetch(int id) async {
    final res = await _dio.get('/events/$id/');
    return EventItem.fromJson(res.data is Map<String, dynamic>
        ? res.data as Map<String, dynamic>
        : const {});
  }

  Future<EventItem> create(EventDraft draft) =>
      _save('/events/', draft, patch: false);

  Future<EventItem> update(int id, EventDraft draft) =>
      _save('/events/$id/', draft, patch: true);

  Future<EventItem> _save(
    String path,
    EventDraft draft, {
    required bool patch,
  }) async {
    final res = await (patch
        ? _dio.patch(path, data: await draft.toFormData())
        : _dio.post(path, data: await draft.toFormData()));
    return EventItem.fromJson(res.data is Map<String, dynamic>
        ? res.data as Map<String, dynamic>
        : const {});
  }

  /// Soft-deletes (cancels) an event server-side.
  Future<void> delete(int id) async {
    try {
      await _dio.delete('/events/$id/');
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// Publishes an event — creates the in-app notification on first publish.
  Future<PublishedEvent> publish(int id) async {
    final res = await _dio.post('/events/$id/publish/');
    final data = res.data is Map<String, dynamic>
        ? res.data as Map<String, dynamic>
        : const <String, dynamic>{};
    final event = data['event'];
    return PublishedEvent(
      event: EventItem.fromJson(event is Map<String, dynamic>
          ? event
          : const {}),
      notificationId: _intOrNull(data['notification_id']),
      created: data['created'] == true,
      message: data['message']?.toString() ?? 'Event published.',
    );
  }

  /// Audience picker options for the form (staff only).
  Future<EventAudienceOptions> audienceOptions() async {
    final res = await _dio.get('/events/audience-options/');
    return EventAudienceOptions.fromJson(
      res.data is Map<String, dynamic>
          ? res.data as Map<String, dynamic>
          : const {},
    );
  }

  static int? _intOrNull(dynamic v) =>
      v == null ? null : (v is int ? v : int.tryParse('$v'));
}

class PublishedEvent {
  const PublishedEvent({
    required this.event,
    required this.notificationId,
    required this.created,
    required this.message,
  });

  final EventItem event;
  final int? notificationId;
  final bool created;
  final String message;
}

final eventRepositoryProvider = Provider<EventRepository>((ref) {
  ref.keepAlive();
  return EventRepository(ref.watch(dioProvider));
});

/// Audience options for the event form (cached; refetch on pull-to-refresh).
final eventAudienceOptionsProvider = FutureProvider<EventAudienceOptions>((
  ref,
) async {
  ref.keepAlive();
  return ref.watch(eventRepositoryProvider).audienceOptions();
});

/// Paged events list with optional status/search filters — screens call
/// [EventsListNotifier.setStatus]/[setQuery] then [refresh].
class EventsListNotifier extends PagedNotifier<EventItem> {
  String status = '';
  String query = '';

  @override
  int get pageSize => 20;

  @override
  Future<Paginated<EventItem>> fetch(int page, int pageSize) => ref
      .read(eventRepositoryProvider)
      .list(page: page, pageSize: pageSize, status: status, query: query);

  Future<void> setStatus(String value) async {
    status = value;
    await refresh();
  }

  Future<void> setQuery(String value) async {
    query = value;
    await refresh();
  }

  /// Reloads after create/edit/publish/delete.
  Future<void> reload() => refresh();
}

final eventsListProvider =
    AsyncNotifierProvider<EventsListNotifier, PagedState<EventItem>>(
      EventsListNotifier.new,
    );