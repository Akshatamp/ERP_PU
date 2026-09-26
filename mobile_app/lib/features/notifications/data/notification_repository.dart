import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/files/file_service.dart';
import '../../../core/network/dio_client.dart';
import '../../../core/network/paged_notifier.dart';
import '../../../core/network/paginated.dart';

/// One notification in the in-app inbox (list serializer shape).
class NotificationItem {
  const NotificationItem({
    required this.id,
    required this.title,
    required this.message,
    required this.attachment,
    required this.type,
    required this.priority,
    required this.sentByName,
    required this.sentAt,
    required this.isRead,
  });

  final int id;
  final String title;

  /// Full message body (`message` on the API; `message_short` kept as a
  /// legacy fallback).
  final String message;

  /// Relative `/media/...` path of the attached document, if any.
  final String? attachment;
  final String type;
  final String priority;
  final String sentByName;
  final String? sentAt;
  final bool isRead;

  factory NotificationItem.fromJson(Map<String, dynamic> json) =>
      NotificationItem(
        id: _int(json['id']),
        title: json['title'] as String? ?? '',
        message:
            (json['message'] ?? json['message_short']) as String? ?? '',
        attachment: json['attachment']?.toString(),
        type: json['notification_type'] as String? ?? 'general',
        priority: json['priority'] as String? ?? 'medium',
        sentByName: json['sent_by_name'] as String? ?? '',
        sentAt: json['sent_at']?.toString(),
        isRead: json['is_read'] == true,
      );

  static int _int(dynamic v) => v is int ? v : int.tryParse('$v') ?? 0;
}

/// Read access + read-state mutations for the in-app inbox.
class NotificationRepository {
  NotificationRepository(this._dio, this._files);

  final Dio _dio;
  final FileService _files;

  Future<Paginated<NotificationItem>> list({
    bool unreadOnly = false,
    int page = 1,
    int pageSize = 20,
  }) async {
    final res = await _dio.get(
      '/notifications/',
      queryParameters: {
        'page': page,
        'page_size': pageSize,
        if (unreadOnly) 'is_read': 'false',
      },
    );
    return Paginated.parse(res.data, NotificationItem.fromJson);
  }

  Future<int> unreadCount() async {
    final res = await _dio.get('/notifications/unread-count/');
    final v = res.data is Map ? res.data['count'] : null;
    return v is int ? v : int.tryParse('$v') ?? 0;
  }

  Future<void> markRead(int id) => _dio.post('/notifications/$id/mark-read/');

  Future<void> markAllRead() => _dio.post('/notifications/mark-all-read/');

  /// Registers (or refreshes) this device for FCM push.
  Future<void> registerDevice({
    required String token,
    required String platform,
  }) => _dio.post(
    '/notifications/devices/',
    data: {'token': token, 'platform': platform},
  );

  /// Deactivates the device token on logout.
  Future<void> unregisterDevice(String token) =>
      _dio.delete('/notifications/devices/$token/');

  /// Authenticated download URL for a notification's attached document.
  String attachmentDownloadUrl(NotificationItem n) =>
      '/notifications/${n.id}/attachment/';

  /// Downloads and opens a notification's attached document with the platform
  /// viewer, falling back to the share sheet when no handler exists.
  Future<void> openAttachment(NotificationItem n) {
    final raw = n.attachment ?? '';
    final name = raw.split('/').last.split('?').first;
    return _files.downloadAndOpen(
      attachmentDownloadUrl(n),
      fileName: name.isEmpty ? 'attachment' : Uri.decodeComponent(name),
    );
  }
}

final notificationRepositoryProvider = Provider<NotificationRepository>((ref) {
  ref.keepAlive();
  return NotificationRepository(
    ref.watch(dioProvider),
    ref.watch(fileServiceProvider),
  );
});

/// Badge count — invalidate after mark-read/mark-all/refresh.
final unreadCountProvider = FutureProvider<int>((ref) async {
  ref.keepAlive();
  return ref.watch(notificationRepositoryProvider).unreadCount();
});

/// Inbox list with an unread-only filter (`refresh()` after filter flips).
class NotificationListNotifier extends PagedNotifier<NotificationItem> {
  bool unreadOnly = false;

  @override
  int get pageSize => 20;

  @override
  Future<Paginated<NotificationItem>> fetch(int page, int pageSize) => ref
      .read(notificationRepositoryProvider)
      .list(unreadOnly: unreadOnly, page: page, pageSize: pageSize);

  /// Flips the filter and reloads page 1.
  Future<void> setUnreadOnly(bool value) async {
    unreadOnly = value;
    await refresh();
  }

  /// Marks one read and updates the local row + badge.
  Future<void> markRead(int id) async {
    await ref.read(notificationRepositoryProvider).markRead(id);
    ref.invalidate(unreadCountProvider);
    await refresh();
  }

  /// Marks everything read and refreshes list + badge.
  Future<void> markAllRead() async {
    await ref.read(notificationRepositoryProvider).markAllRead();
    ref.invalidate(unreadCountProvider);
    await refresh();
  }
}

final notificationListProvider =
    AsyncNotifierProvider<
      NotificationListNotifier,
      PagedState<NotificationItem>
    >(NotificationListNotifier.new);
