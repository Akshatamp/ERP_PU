/// Tolerant parser for DRF list endpoints.
///
/// Most list endpoints return `{count, next, previous, results, page,
/// total_pages}` (`config/pagination.py`, page size 10, `page_size` param
/// honored up to 100) — but a few hand-rolled APIViews return bare JSON
/// arrays. [Paginated.parse] accepts both.
library;

import 'package:dio/dio.dart';

/// Fetches EVERY page of a paginated list endpoint.
///
/// The backend caps `page_size` at 100, so a single page-1 read silently
/// truncates lists larger than that (rosters, summaries, payslips...).
/// This walks `page` until the response reports no more pages: a bare
/// array, a missing/complete `next`+`count`, a short page, or the
/// reported `total_pages` all end the loop.
///
/// Safety cap of 200 pages (20,000 rows at page_size 100) guards against
/// a server misreporting its totals.
Future<List<T>> fetchAllPages<T>(
  Dio dio,
  String path, {
  Map<String, dynamic>? queryParameters,
  int pageSize = 100,
  required T Function(Map<String, dynamic>) fromJson,
}) async {
  final out = <T>[];
  const maxPages = 200;
  for (var page = 1; page <= maxPages; page++) {
    final res = await dio.get(
      path,
      queryParameters: {
        ...?queryParameters,
        'page_size': pageSize,
        'page': page,
      },
    );
    final data = res.data;
    final parsed = Paginated.parse(data, fromJson);
    out.addAll(parsed.items);
    final totalPages = data is Map && data['total_pages'] is int
        ? data['total_pages'] as int
        : null;
    final done =
        parsed.items.isEmpty ||
        !parsed.hasMore ||
        parsed.items.length < pageSize ||
        (totalPages != null && page >= totalPages);
    if (done) break;
  }
  return out;
}

class Paginated<T> {
  const Paginated({required this.items, this.count, this.next, this.previous});

  final List<T> items;

  /// Null for bare-list responses.
  final int? count;
  final String? next;
  final String? previous;

  bool get hasMore {
    if (next != null) return true;
    final c = count;
    if (c == null) return false; // Bare list — everything arrived at once.
    return items.length < c;
  }

  static Paginated<T> parse<T>(
    dynamic json,
    T Function(Map<String, dynamic>) fromJson,
  ) {
    if (json is List) {
      return Paginated<T>(
        items: json
            .whereType<Map<String, dynamic>>()
            .map(fromJson)
            .toList(growable: false),
      );
    }
    if (json is Map<String, dynamic>) {
      final results = json['results'];
      return Paginated<T>(
        items: results is List
            ? results
                  .whereType<Map<String, dynamic>>()
                  .map(fromJson)
                  .toList(growable: false)
            : const [],
        count: json['count'] is int ? json['count'] as int : null,
        next: json['next'] is String ? json['next'] as String : null,
        previous: json['previous'] is String
            ? json['previous'] as String
            : null,
      );
    }
    return Paginated<T>(items: const []);
  }
}
