import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'api_exception.dart';
import 'paginated.dart';

/// State for [PagedNotifier] — the loaded page items plus load-more info.
class PagedState<T> {
  const PagedState({
    required this.items,
    this.hasMore = false,
    this.totalCount,
  });

  final List<T> items;
  final bool hasMore;
  final int? totalCount;

  PagedState<T> copyWith({List<T>? items, bool? hasMore, int? totalCount}) =>
      PagedState(
        items: items ?? this.items,
        hasMore: hasMore ?? this.hasMore,
        totalCount: totalCount ?? this.totalCount,
      );
}

/// Base class for list screens: loads page 1 in `build`, exposes
/// `loadMore()` for infinite scroll and `refresh()`.
///
/// Subclasses implement [fetch] (page number in → [Paginated] out) and set
/// [pageSize]. Changing filters: mutate notifier fields, call [refresh()].
abstract class PagedNotifier<T> extends AsyncNotifier<PagedState<T>> {
  int get pageSize => 20;

  int _page = 1;
  bool _loadingMore = false;

  Future<Paginated<T>> fetch(int page, int pageSize);

  @override
  Future<PagedState<T>> build() async {
    _page = 1;
    final page = await fetch(1, pageSize);
    return PagedState(
      items: page.items,
      hasMore: page.hasMore,
      totalCount: page.count,
    );
  }

  /// Appends the next page (no-op while already loading).
  Future<void> loadMore() async {
    final current = state.value;
    if (current == null || !current.hasMore || _loadingMore) return;
    _loadingMore = true;
    try {
      _page += 1;
      final page = await fetch(_page, pageSize);
      state = AsyncData(
        PagedState(
          items: [...current.items, ...page.items],
          hasMore: page.hasMore,
          totalCount: page.count,
        ),
      );
    } on ApiException {
      _page -= 1;
      rethrow;
    } finally {
      _loadingMore = false;
    }
  }

  /// Reloads page 1 (after a filter change or pull-to-refresh). Screens
  /// use `.when(skipLoadingOnRefresh: true)` so the list rows can use
  /// `state.value` fallbacks while refreshing.
  Future<void> refresh() async => ref.invalidateSelf();
}
